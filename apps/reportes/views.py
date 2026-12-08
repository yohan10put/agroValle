import csv
from collections import defaultdict
from datetime import date

from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from apps.catalogo.models import Cultivo, Zona
from apps.ciclos.models import CicloCultivo
from apps.cuentas.models import Usuario
from apps.cuentas.permisos import requiere_permiso

MESES = ["", "Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]


def nombre_mes(d):
    return f"{MESES[d.month]} {d.year}"


def _filtrar_zona(qs, zona, campo):
    return qs.filter(**{campo: zona}) if zona else qs


@requiere_permiso("reportes")
def reportes(request):
    hoy = timezone.localdate()
    zona_id = request.GET.get("zona") or None
    zonas = list(Zona.objects.all())

    productores = _filtrar_zona(
        Usuario.objects.filter(rol=Usuario.Rol.PRODUCTOR, is_active=True), zona_id, "comunidad__zona_id"
    )
    activos = _filtrar_zona(
        CicloCultivo.objects.filter(estado=CicloCultivo.Estado.ACTIVO), zona_id, "parcela__comunidad__zona_id"
    ).select_related("cultivo", "parcela__comunidad__zona")

    # 1. Productores por zona
    por_zona = (
        Usuario.objects.filter(rol=Usuario.Rol.PRODUCTOR, is_active=True)
        .values("comunidad__zona__nombre")
        .annotate(
            total=Count("id", distinct=True),
            verificados=Count("id", filter=Q(verificado=True), distinct=True),
            con_cultivo=Count("id", filter=Q(ciclos__estado="activo"), distinct=True),
        )
        .order_by("comunidad__zona__nombre")
    )
    if zona_id:
        por_zona = por_zona.filter(comunidad__zona_id=zona_id)

    # 2. Superficie en curso: cultivo x zona
    cultivos = list(Cultivo.objects.filter(activo=True))
    matriz = defaultdict(lambda: defaultdict(float))
    for fila in activos.values("cultivo__nombre", "parcela__comunidad__zona__nombre").annotate(ha=Sum("superficie_ha")):
        matriz[fila["cultivo__nombre"]][fila["parcela__comunidad__zona__nombre"]] = float(fila["ha"])
    zonas_mostradas = [z for z in zonas if not zona_id or str(z.pk) == str(zona_id)]
    superficie = []
    for c in cultivos:
        valores = [matriz[c.nombre].get(z.nombre, 0) for z in zonas_mostradas]
        if any(valores):
            superficie.append({"cultivo": c.nombre, "valores": valores, "total": sum(valores)})
    totales_zona = [sum(f["valores"][i] for f in superficie) for i in range(len(zonas_mostradas))]

    # 3. Cosechas estimadas por mes y zona (ciclos en curso)
    estimadas = defaultdict(lambda: {"ciclos": 0, "ha": 0.0, "kg": 0.0, "sin_ref": 0})
    for c in activos.prefetch_related("registros"):
        f = c.fecha_cosecha_estimada(c.registros.all())
        if not f:
            continue
        mes = date(f.year, f.month, 1)
        clave = (mes, c.parcela.comunidad.zona.nombre, c.cultivo.nombre)
        e = estimadas[clave]
        e["ciclos"] += 1
        e["ha"] += float(c.superficie_ha)
        kg = c.kg_estimados()
        if kg is None:
            e["sin_ref"] += 1
        else:
            e["kg"] += kg
    cosechas_estimadas = []
    for (mes, zona, cultivo), e in sorted(estimadas.items()):
        cosechas_estimadas.append({"mes": nombre_mes(mes), "atrasada": mes < date(hoy.year, hoy.month, 1), "zona": zona, "cultivo": cultivo, **e})

    # 4. Cosechas registradas (últimos 12 meses)
    desde = date(hoy.year - 1, hoy.month, 1)
    cosechados = _filtrar_zona(
        CicloCultivo.objects.filter(estado=CicloCultivo.Estado.COSECHADO, fecha_cosecha__gte=desde),
        zona_id,
        "parcela__comunidad__zona_id",
    ).select_related("cultivo")
    reales = defaultdict(lambda: {"ciclos": 0, "ha": 0.0, "kg": 0.0})
    for c in cosechados:
        r = reales[(date(c.fecha_cosecha.year, c.fecha_cosecha.month, 1), c.cultivo.nombre)]
        r["ciclos"] += 1
        r["ha"] += float(c.superficie_ha)
        r["kg"] += float(c.rendimiento_kg or 0)
    cosechas_reales = [
        {"mes": nombre_mes(m), "cultivo": cu, **r, "kg_ha": r["kg"] / r["ha"] if r["ha"] else 0}
        for (m, cu), r in sorted(reales.items(), reverse=True)
    ]

    # 5. Gasto registrado por hectárea (ciclos cerrados o en curso con gastos)
    gastos = []
    ciclos_gasto = _filtrar_zona(
        CicloCultivo.objects.exclude(estado=CicloCultivo.Estado.CANCELADO), zona_id, "parcela__comunidad__zona_id"
    ).annotate(gasto=Sum("registros__gasto_bs")).filter(gasto__gt=0).select_related("cultivo")
    acumulado = defaultdict(lambda: {"ciclos": 0, "ha": 0.0, "bs": 0.0})
    for c in ciclos_gasto:
        a = acumulado[c.cultivo.nombre]
        a["ciclos"] += 1
        a["ha"] += float(c.superficie_ha)
        a["bs"] += float(c.gasto)
    for cultivo, a in sorted(acumulado.items()):
        gastos.append({"cultivo": cultivo, **a, "bs_ha": a["bs"] / a["ha"] if a["ha"] else 0})

    contexto = {
        "zonas": zonas,
        "zona_id": zona_id,
        "n_productores": productores.count(),
        "n_verificados": productores.filter(verificado=True).count(),
        "n_ciclos": activos.count(),
        "ha_total": activos.aggregate(s=Sum("superficie_ha"))["s"] or 0,
        "por_zona": por_zona,
        "zonas_mostradas": zonas_mostradas,
        "superficie": superficie,
        "max_sup": max((f["total"] for f in superficie), default=1) or 1,
        "totales_zona": totales_zona,
        "cosechas_estimadas": cosechas_estimadas,
        "kg_estimados_total": sum(e["kg"] for e in cosechas_estimadas),
        "cultivos_sin_ref": [c.nombre for c in cultivos if not c.rendimiento_ref_kg_ha],
        "cosechas_reales": cosechas_reales,
        "gastos": gastos,
        **_mercado(zona_id),
    }
    return render(request, "reportes/reportes.html", contexto)


def _mercado(zona_id):
    """6. Mercado: ofertas y pedidos visibles por cultivo. Las ofertas se filtran por la
    zona del productor; los pedidos no (su zona es texto libre, a veces fuera de Vallegrande)."""
    from apps.mercado.models import Oferta, Pedido

    ofertas = _filtrar_zona(Oferta.objects.visibles(), zona_id, "productor__comunidad__zona_id")
    pedidos = Pedido.objects.visibles()
    n_of = dict(ofertas.values_list("cultivo__nombre").annotate(n=Count("id")))
    n_pe = dict(pedidos.values_list("cultivo__nombre").annotate(n=Count("id")))
    filas = [
        {"cultivo": nombre, "ofertas": n_of.get(nombre, 0), "pedidos": n_pe.get(nombre, 0)}
        for nombre in sorted(set(n_of) | set(n_pe))
    ]
    return {
        "mercado": filas,
        "n_ofertas": ofertas.count(),
        "n_pedidos": pedidos.count(),
        "n_compradores": Usuario.objects.filter(rol=Usuario.Rol.COMPRADOR, is_active=True).count(),
        "n_vendedores": ofertas.values("productor").distinct().count(),
    }


@requiere_permiso("reportes")
def exportar_ciclos(request):
    """Todos los ciclos en CSV (se abre en Excel)."""
    respuesta = HttpResponse(content_type="text/csv; charset=utf-8")
    respuesta["Content-Disposition"] = f'attachment; filename="ciclos_{timezone.localdate():%Y%m%d}.csv"'
    respuesta.write("﻿")  # BOM para que Excel reconozca los acentos
    w = csv.writer(respuesta, delimiter=";")
    w.writerow([
        "id", "productor", "celular", "zona", "comunidad", "cultivo", "variedad", "parcela", "superficie_ha",
        "fecha_inicio", "estado", "avance_%", "actividades_atrasadas", "gasto_bs", "cosecha_estimada",
        "fecha_cosecha", "rendimiento_kg", "version_plan",
    ])
    ciclos = CicloCultivo.objects.select_related(
        "productor", "cultivo", "variedad", "parcela__comunidad__zona"
    ).prefetch_related("registros").order_by("id")
    hoy = timezone.localdate()
    for c in ciclos:
        regs = list(c.registros.all())
        hechas = sum(1 for r in regs if r.confirmada)
        estimada = c.fecha_cosecha_estimada(regs)
        w.writerow([
            c.pk, c.productor.get_full_name(), c.productor.username, c.parcela.comunidad.zona.nombre,
            c.parcela.comunidad.nombre, c.cultivo.nombre, c.variedad.nombre if c.variedad else "", c.parcela.nombre,
            str(c.superficie_ha).replace(".", ","), c.fecha_inicio.isoformat(), c.get_estado_display(),
            round(100 * hechas / len(regs)) if regs else 0,
            sum(1 for r in regs if c.estado == "activo" and r.esta_atrasada(hoy)),
            str(sum((r.gasto_bs or 0) for r in regs)).replace(".", ","),
            estimada.isoformat() if estimada else "",
            c.fecha_cosecha.isoformat() if c.fecha_cosecha else "",
            str(c.rendimiento_kg or "").replace(".", ","), c.version_plan,
        ])
    return respuesta
