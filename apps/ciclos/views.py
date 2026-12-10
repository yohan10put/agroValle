import csv
import json
import re
from collections import defaultdict
from datetime import timedelta

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Sum
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.catalogo.models import Cultivo
from apps.consultas.views import n_pendientes
from apps.cuentas.models import Usuario
from apps.cuentas.permisos import puede_ver_productor, rol_requerido, solo_productor

from .forms import ConfirmarActividadForm, CosechaForm, EmpezarCicloForm, GastoForm, ParcelaForm, VentaForm
from .gastos import CLAVES_TIPO, TIPOS as TIPOS_GASTO
from .models import CicloCultivo, GastoActividad, Parcela, RegistroActividad, hoy


def _ciclo_visible(request, pk):
    ciclo = get_object_or_404(
        CicloCultivo.objects.select_related("cultivo", "parcela", "productor", "variedad"), pk=pk
    )
    if not puede_ver_productor(request.user, ciclo.productor):
        raise PermissionDenied
    return ciclo


def _ciclo_propio(request, pk):
    ciclo = get_object_or_404(CicloCultivo.objects.select_related("cultivo", "parcela"), pk=pk, productor=request.user)
    return ciclo


def _agrupar_por_etapa(registros, fecha, ciclo=None):
    etapas = defaultdict(list)
    for r in registros:
        r.estado_hoy = r.estado(fecha)
        etapas[(r.etapa_orden, r.etapa_nombre)].append(r)
    tiempos = ciclo.tiempos_etapas() if ciclo else {}
    lista = []
    for (orden, nombre), regs in sorted(etapas.items()):
        hechas = sum(1 for r in regs if r.confirmada)
        tiempo = tiempos.get(orden)
        if tiempo:
            tiempo = {**tiempo, "estado": CicloCultivo.estado_etapa(tiempo, fecha, terminada=hechas == len(regs))}
        lista.append({"orden": orden, "nombre": nombre, "registros": regs, "hechas": hechas, "tiempo": tiempo})
    return lista


# --- Productor ----------------------------------------------------------------


@solo_productor
def inicio(request):
    fecha = hoy()
    ciclos = list(request.user.ciclos.filter(estado=CicloCultivo.Estado.ACTIVO).select_related("cultivo", "parcela"))
    por_hacer = []
    for c in ciclos:
        c.n_atrasadas = len(c.atrasadas(fecha))
        c.prox = c.proxima()
        c.pct = c.avance()
        for r in c.pendientes().filter(fecha_programada__lte=fecha + timedelta(days=7)):
            r.estado_hoy = r.estado(fecha)
            r.ciclo = c
            por_hacer.append(r)
    por_hacer.sort(key=lambda r: r.fecha_programada)
    sin_parcelas = not request.user.parcelas.filter(activa=True).exists()

    return render(
        request,
        "productor/inicio.html",
        {
            "ciclos": ciclos,
            "por_hacer": por_hacer,
            "sin_parcelas": sin_parcelas,
            "hoy": fecha,
            "n_atrasadas": sum(c.n_atrasadas for c in ciclos),
            "consultas_respondidas": request.user.consultas.filter(estado="respondida").count(),
        },
    )


@solo_productor
def parcelas(request, form_nueva=None):
    lista = request.user.parcelas.filter(activa=True)
    abrir_nueva = form_nueva is not None
    if form_nueva is None:
        form_nueva = ParcelaForm(initial={"comunidad": request.user.comunidad_id})
    return render(
        request,
        "productor/parcelas.html",
        {"parcelas": lista, "form_nueva": form_nueva, "abrir_nueva": abrir_nueva},
    )


@solo_productor
def parcela_form(request, pk=None):
    parcela = get_object_or_404(Parcela, pk=pk, productor=request.user) if pk else None
    inicial = {"comunidad": request.user.comunidad_id} if not parcela else None
    form = ParcelaForm(request.POST or None, instance=parcela, initial=inicial)
    if request.method == "POST" and form.is_valid():
        p = form.save(commit=False)
        p.productor = request.user
        p.save()
        messages.success(request, "Parcela guardada.")
        siguiente = request.GET.get("next")
        if siguiente and siguiente.startswith("/"):
            return redirect(siguiente)
        return redirect("productor:parcelas")
    if request.method == "POST" and not parcela and not request.GET.get("next"):
        # Vino de la ventana flotante de "Mis parcelas": se reabre con los errores.
        return parcelas(request, form_nueva=form)
    titulo = "Editar parcela" if parcela else "Nueva parcela"
    return render(request, "form.html", {"form": form, "titulo": titulo, "volver": "productor:parcelas"})


@solo_productor
def elegir_cultivo(request):
    cultivos = Cultivo.objects.filter(activo=True, version__gt=0)
    return render(request, "productor/elegir_cultivo.html", {"cultivos": cultivos})


@solo_productor
def empezar(request, slug):
    cultivo = get_object_or_404(Cultivo, slug=slug, activo=True, version__gt=0)
    if not request.user.parcelas.filter(activa=True).exists():
        messages.info(request, "Primero registre una parcela.")
        return redirect(f"/mi/parcelas/nueva/?next={request.path}")
    form = EmpezarCicloForm(request.POST or None, productor=request.user, cultivo=cultivo)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            ciclo = form.save(commit=False)
            ciclo.productor = request.user
            ciclo.cultivo = cultivo
            ciclo.plan = cultivo.plan_publicado
            ciclo.version_plan = cultivo.version
            ciclo.save()
            ciclo.generar_calendario()
        messages.success(request, f"¡Listo! Su calendario de {cultivo} está preparado.")
        return redirect("productor:ciclo", pk=ciclo.pk)
    return render(
        request, "productor/empezar.html", {"cultivo": cultivo, "plan": cultivo.plan_publicado, "form": form}
    )


@rol_requerido("productor", "agronomo")
def ciclo(request, pk):
    c = _ciclo_visible(request, pk)
    fecha = hoy()
    etapas = _agrupar_por_etapa(c.registros.all(), fecha, ciclo=c)
    gasto_etapa = dict(
        c.gastos.values("etapa_orden").annotate(t=Sum("monto")).values_list("etapa_orden", "t")
    )
    etapa_activa_orden = None
    pasos_hechos = 0
    pasos_total = 0
    suma_fracciones = 0.0
    for e in etapas:
        tot = len(e["registros"])
        hechas = e["hechas"]
        pasos_hechos += hechas
        pasos_total += tot
        e["total"] = tot
        e["pct"] = round((hechas / tot) * 100) if tot else 0
        e["atrasadas"] = sum(1 for r in e["registros"] if r.estado_hoy == "atrasada")
        e["completada"] = tot > 0 and hechas == tot
        e["gasto"] = gasto_etapa.get(e["orden"], 0)
        if e["completada"]:
            e["estado_nodo"] = "hecha"
        elif e["atrasadas"]:
            e["estado_nodo"] = "atrasada"
        elif hechas > 0:
            e["estado_nodo"] = "curso"
        else:
            e["estado_nodo"] = "pendiente"
        suma_fracciones += (hechas / tot) if tot else 0.0
        if etapa_activa_orden is None and not e["completada"]:
            etapa_activa_orden = e["orden"]
    if etapa_activa_orden is None and etapas:
        etapa_activa_orden = etapas[-1]["orden"]

    # Lo que toca ahora: la primera actividad sin confirmar (por fecha) y la que viene después.
    pendientes = sorted(
        (r for e in etapas for r in e["registros"] if not r.confirmada),
        key=lambda r: (r.fecha_programada, r.pk),
    )
    for r in pendientes[:1]:
        r.n_dias_atraso = r.dias_atraso(fecha) if r.estado_hoy == "atrasada" else 0
    actual = pendientes[0] if pendientes else None
    siguiente = pendientes[1] if len(pendientes) > 1 else None
    if actual:
        etapa_activa_orden = actual.etapa_orden

    # La actividad que toca se abre ahí mismo: su ficha, el formulario para confirmarla
    # y las demás tareas de su etapa.
    es_dueno = c.productor_id == request.user.pk
    act_plan = dict(c.actividad_plan(actual.actividad_id) or {}) if actual else {}
    if actual:
        # Si el plan guardado no trae la ficha, se toma la del catálogo actual.
        from apps.catalogo.models import Actividad

        cat = Actividad.objects.filter(pk=actual.actividad_id).first()
        for campo in ("descripcion", "insumos", "dosis", "recomendaciones", "datos_clave"):
            if not act_plan.get(campo) and cat is not None:
                act_plan[campo] = getattr(cat, campo)
    act_pasos = _pasos(act_plan.get("descripcion", ""))
    datos = _lineas(act_plan.get("datos_clave", ""))
    form_actual = (
        ConfirmarActividadForm(instance=actual)
        if actual and es_dueno and c.estado == CicloCultivo.Estado.ACTIVO
        else None
    )
    etapa_actual = next((e for e in etapas if actual and e["orden"] == actual.etapa_orden), None)
    actual_n = 0
    if actual and etapa_actual:
        ids = [r.pk for r in etapa_actual["registros"]]
        actual_n = ids.index(actual.pk) + 1 if actual.pk in ids else 0

    from apps.catalogo.templatetags.agro import _foto_estatica, imagenes_etapas

    fotos_etapa = imagenes_etapas(c.cultivo)
    foto_cultivo = c.cultivo.imagen.url if c.cultivo.imagen else _foto_estatica(c.cultivo.slug)
    for e in etapas:
        e["imagen"] = fotos_etapa.get(e["orden"], "")
    etapa_vista = next((e for e in etapas if e["orden"] == etapa_activa_orden), None)
    foto_portada = (etapa_vista or {}).get("imagen", "")

    pct = c.avance()
    if len(etapas) <= 1:
        linea_avance_pct = pct
    else:
        linea_avance_pct = round(max(0.0, min(100.0, ((suma_fracciones - 0.5) / (len(etapas) - 1)) * 100.0)))

    # Ventana "Gastos del cultivo": lo gastado en cada etapa, con el detalle.
    lista_gastos = list(c.gastos.select_related("registro"))
    gasto_total = sum((g.monto for g in lista_gastos), 0)
    gastos_etapas = []
    for orden, nombre in c.etapas_plan():
        items = [g for g in lista_gastos if g.etapa_orden == orden]
        gastos_etapas.append({"orden": orden, "nombre": nombre, "gastos": items, "monto": sum((g.monto for g in items), 0)})
    mayor = max((e["monto"] for e in gastos_etapas), default=0)
    for e in gastos_etapas:
        e["pct"] = round(100 * e["monto"] / mayor) if mayor else 0
    puede_anotar_gasto = es_dueno and c.estado != CicloCultivo.Estado.CANCELADO
    form_gasto = GastoForm(ciclo=c, etapa_inicial=etapa_activa_orden) if puede_anotar_gasto else None

    return render(
        request,
        "productor/ciclo.html",
        {
            "ciclo": c,
            "etapas": etapas,
            "etapa_activa_orden": etapa_activa_orden,
            "linea_avance_pct": linea_avance_pct,
            "pasos_hechos": pasos_hechos,
            "pasos_total": pasos_total,
            "es_dueno": es_dueno,
            "pct": pct,
            "n_atrasadas": len(c.atrasadas(fecha)),
            "gasto": gasto_total,
            "gastos_etapas": gastos_etapas,
            "form_gasto": form_gasto,
            "claves_tipo": json.dumps(CLAVES_TIPO),
            "cosecha_estimada": c.fecha_cosecha_estimada() if c.estado == CicloCultivo.Estado.ACTIVO else None,
            "consultas": c.consultas.all()[:5],
            "actual": actual,
            "siguiente": siguiente,
            "n_pendientes": len(pendientes),
            "act_plan": act_plan,
            "act_pasos": act_pasos,
            "datos_clave": datos,
            "form_actual": form_actual,
            "etapa_actual": etapa_actual,
            "etapa_vista": etapa_vista,
            "actual_n": actual_n,
            "foto_portada": foto_portada,
            "foto_cultivo": foto_cultivo,
        },
    )


def _datos_clave_de(ciclo, actividad_id):
    """Datos clave de la copia del plan o, si no los trae, de la actividad del catálogo."""
    texto = (ciclo.actividad_plan(actividad_id) or {}).get("datos_clave", "")
    if not texto:
        from apps.catalogo.models import Actividad

        texto = Actividad.objects.filter(pk=actividad_id).values_list("datos_clave", flat=True).first() or ""
    return texto


def _lineas(texto):
    """Una entrada por línea, sin viñetas ni líneas vacías (datos clave del agrónomo)."""
    return [ln.strip().lstrip("-•*·").strip() for ln in (texto or "").splitlines() if ln.strip().lstrip("-•*·").strip()]


def _pasos(texto):
    """Convierte la descripción de una actividad en pasos numerados."""
    lineas = [x.strip(" -•\t") for x in (texto or "").splitlines() if x.strip(" -•\t")]
    if len(lineas) == 1:
        lineas = [x.strip() for x in re.split(r"(?<=[.;])\s+", lineas[0]) if x.strip()]
    return lineas


@rol_requerido("productor", "agronomo")
def actividad(request, pk, rid):
    c = _ciclo_visible(request, pk)
    reg = get_object_or_404(RegistroActividad, pk=rid, ciclo=c)
    es_dueno = c.productor_id == request.user.pk
    form = None
    if es_dueno and c.estado == CicloCultivo.Estado.ACTIVO:
        # Guardar el estado ANTES de validar: is_valid() ya copia los datos nuevos al objeto.
        era_nueva = reg.fecha_real is None
        fecha_programada = reg.fecha_programada
        form = ConfirmarActividadForm(request.POST or None, request.FILES or None, instance=reg)
        if request.method == "POST" and form.is_valid():
            tarde = form.cleaned_data["fecha_real"] > fecha_programada
            with transaction.atomic():
                reg = form.save(commit=False)
                reg.confirmado_en = timezone.now()
                reg.save()
                form.guardar_gastos(reg)
                movidas = c.recalcular_fechas()
            texto = "Actividad confirmada." if era_nueva else "Registro corregido."
            if tarde and movidas:
                texto += f" Se movieron las fechas de {movidas} actividades siguientes."
            messages.success(request, texto)
            return redirect("productor:ciclo", pk=c.pk)
    reg.estado_hoy = reg.estado()
    reg.n_dias_atraso = reg.dias_atraso(hoy()) if reg.estado_hoy == "atrasada" else 0
    act = dict(c.actividad_plan(reg.actividad_id) or {})
    from apps.catalogo.models import Actividad

    cat = Actividad.objects.filter(pk=reg.actividad_id).first()
    for campo in ("descripcion", "insumos", "dosis", "recomendaciones"):
        if not act.get(campo) and cat is not None:
            act[campo] = getattr(cat, campo)
    return render(
        request,
        "productor/actividad.html",
        {
            "ciclo": c,
            "reg": reg,
            "act": act,
            "act_pasos": _pasos(act.get("descripcion", "")),
            "form": form,
            "datos_clave": _lineas(_datos_clave_de(c, reg.actividad_id)),
        },
    )


@solo_productor
@require_POST
def actualizar_plan(request, pk):
    c = _ciclo_propio(request, pk)
    if c.hay_plan_nuevo:
        c.actualizar_plan()
        messages.success(request, f"Plan actualizado a la versión {c.version_plan}. Lo que ya hizo se conserva.")
    return redirect("productor:ciclo", pk=pk)


@solo_productor
def cosecha(request, pk):
    c = _ciclo_propio(request, pk)
    if c.estado != CicloCultivo.Estado.ACTIVO:
        return redirect("productor:ciclo", pk=pk)
    form = CosechaForm(request.POST or None, instance=c)
    if request.method == "POST" and form.is_valid():
        ciclo = form.save(commit=False)
        ciclo.estado = CicloCultivo.Estado.COSECHADO
        ciclo.save()
        messages.success(request, "¡Felicidades por su cosecha! Mire cuánto gastó y a cuánto le conviene vender.")
        return redirect("productor:gastos", pk=pk)
    return render(request, "productor/cosecha.html", {"ciclo": c, "form": form})


@rol_requerido("productor", "agronomo")
def gastos(request, pk):
    """Gastos del cultivo por etapa y por tipo; al final, cosecha, precio sugerido y venta."""
    c = _ciclo_visible(request, pk)
    es_dueno = c.productor_id == request.user.pk
    puede_anotar = es_dueno and c.estado != CicloCultivo.Estado.CANCELADO
    proxima = c.proxima() if c.estado == CicloCultivo.Estado.ACTIVO else None
    etapas_plan = c.etapas_plan()
    etapa_inicial = proxima.etapa_orden if proxima else (etapas_plan[-1][0] if etapas_plan else None)

    accion = request.POST.get("accion") if request.method == "POST" else None
    if accion and not es_dueno:
        raise PermissionDenied
    form = GastoForm(request.POST if accion == "gasto" else None, ciclo=c, etapa_inicial=etapa_inicial)
    puede_vender = es_dueno and c.estado == CicloCultivo.Estado.COSECHADO
    venta_form = VentaForm(request.POST if accion == "venta" else None, instance=c) if puede_vender else None
    if accion == "gasto" and puede_anotar and form.is_valid():
        g = form.save()
        messages.success(request, f"Gasto anotado: {g.concepto}, {g.monto:.2f} Bs.")
        if request.POST.get("volver") == "ciclo":
            return redirect("productor:ciclo", pk=pk)
        return redirect("productor:gastos", pk=pk)
    if accion == "venta" and venta_form is not None and venta_form.is_valid():
        venta_form.save()
        messages.success(request, "Venta registrada. Abajo está su ganancia.")
        return redirect(reverse("productor:gastos", args=[pk]) + "#cierre")

    lista = list(c.gastos.select_related("registro"))
    total = sum((g.monto for g in lista), 0)
    por_etapa = []
    for orden, nombre in etapas_plan:
        items = [g for g in lista if g.etapa_orden == orden]
        por_etapa.append({"orden": orden, "nombre": nombre, "gastos": items, "monto": sum((g.monto for g in items), 0)})
    mayor = max((e["monto"] for e in por_etapa), default=0)
    for e in por_etapa:
        e["pct"] = round(100 * e["monto"] / mayor) if mayor else 0
    por_tipo = []
    for codigo, nombre in TIPOS_GASTO:
        monto = sum((g.monto for g in lista if g.tipo == codigo), 0)
        if monto:
            por_tipo.append({"codigo": codigo, "nombre": nombre, "monto": monto, "pct": round(100 * monto / total)})
    cara = max(por_etapa, key=lambda e: e["monto"]) if total else None
    return render(
        request,
        "productor/gastos.html",
        {
            "ciclo": c,
            "es_dueno": es_dueno,
            "puede_anotar": puede_anotar,
            "form": form,
            "venta_form": venta_form,
            "abrir": accion if (form.errors or (venta_form is not None and venta_form.errors)) else "",
            "lista": lista,
            "total": total,
            "por_ha": total / c.superficie_ha if c.superficie_ha else None,
            "por_etapa": por_etapa,
            "por_tipo": por_tipo,
            "etapa_cara": cara,
            "cuentas": c.cuentas(),
            "claves_tipo": json.dumps(CLAVES_TIPO),
            "volver": request.POST.get("volver", "") if accion == "gasto" else "",
        },
    )


@solo_productor
@require_POST
def gasto_borrar(request, pk, gid):
    c = _ciclo_propio(request, pk)
    g = get_object_or_404(GastoActividad, pk=gid, ciclo=c, registro__isnull=True)
    g.delete()
    messages.info(request, f"Gasto borrado: {g.concepto}.")
    return redirect("productor:gastos", pk=pk)


@solo_productor
@require_POST
def cancelar(request, pk):
    c = _ciclo_propio(request, pk)
    if c.estado == CicloCultivo.Estado.ACTIVO:
        c.estado = CicloCultivo.Estado.CANCELADO
        c.save(update_fields=["estado"])
        messages.info(request, "Ciclo cancelado.")
    return redirect("productor:historial")


@solo_productor
def paginas_sin_conexion(request):
    """Páginas que el teléfono guarda para poder usarlas sin señal."""
    urls = [
        reverse("productor:inicio"),
        reverse("productor:parcelas"),
        reverse("productor:historial"),
        reverse("consultas:lista"),
        reverse("consultas:nueva"),
        reverse("alertas:lista"),
    ]
    activos = request.user.ciclos.filter(estado=CicloCultivo.Estado.ACTIVO).prefetch_related("registros")
    for c in activos:
        urls.append(reverse("productor:ciclo", args=[c.pk]))
        urls.extend(reverse("productor:actividad", args=[c.pk, r.pk]) for r in c.registros.all())
    return JsonResponse({"urls": urls[:400]})


@solo_productor
def historial(request):
    ciclos = request.user.ciclos.select_related("cultivo", "parcela")
    return render(request, "productor/historial.html", {"ciclos": ciclos})


def _gastos_por_etapa(ciclo, gastos):
    """Las etapas del plan en orden, cada una con sus gastos y su total (también las que no tienen)."""
    etapas = [{"orden": o, "nombre": n, "gastos": [], "total": 0} for o, n in ciclo.etapas_plan()]
    por_orden = {e["orden"]: e for e in etapas}
    for g in gastos:
        e = por_orden.get(g.etapa_orden)
        if e is None:  # etapa que ya no está en el plan
            e = por_orden[g.etapa_orden] = {"orden": g.etapa_orden, "nombre": g.etapa_nombre or "Otra", "gastos": [], "total": 0}
            etapas.append(e)
        e["gastos"].append(g)
        e["total"] += g.monto
    mayor = max((e["total"] for e in etapas), default=0)
    for e in etapas:
        e["pct"] = round(100 * e["total"] / mayor) if mayor else 0
    return etapas


def _gastos_por_parcela(usuario):
    """Todos los gastos del productor: parcela → siembra (ciclo) → gastos, con sus totales."""
    ciclos = (
        usuario.ciclos.select_related("cultivo", "variedad", "parcela")
        .prefetch_related("gastos__registro")
        .order_by("parcela__nombre", "parcela_id", "-fecha_inicio", "-id")
    )
    parcelas = []
    for c in ciclos:
        gastos = sorted(c.gastos.all(), key=lambda g: (g.fecha or c.fecha_inicio, g.id))
        if not gastos and c.estado != CicloCultivo.Estado.ACTIVO:
            continue  # ciclos cerrados sin gastos no aportan nada
        if not parcelas or parcelas[-1]["parcela"].pk != c.parcela_id:
            parcelas.append({"parcela": c.parcela, "siembras": [], "total": 0, "n_gastos": 0})
        grupo = parcelas[-1]
        total = sum((g.monto for g in gastos), 0)
        grupo["siembras"].append({"ciclo": c, "gastos": gastos, "total": total, "etapas": _gastos_por_etapa(c, gastos)})
        grupo["total"] += total
        grupo["n_gastos"] += len(gastos)
    return parcelas


@solo_productor
def mis_gastos(request):
    """Página «Gastos» del menú: todo lo gastado, por parcela y por siembra, con descarga."""
    parcelas = _gastos_por_parcela(request.user)
    abierto = request.GET.get("ciclo", "")
    return render(
        request,
        "productor/mis_gastos.html",
        {
            "parcelas": parcelas,
            "total": sum((p["total"] for p in parcelas), 0),
            "n_gastos": sum(p["n_gastos"] for p in parcelas),
            "n_siembras": sum(len(p["siembras"]) for p in parcelas),
            "abierto": int(abierto) if abierto.isdigit() else None,
        },
    )


def _bs_csv(valor):
    return f"{valor:.2f}".replace(".", ",")


@solo_productor
def mis_gastos_csv(request):
    """Los mismos gastos en una planilla (CSV con «;», se abre en Excel), con subtotales."""
    respuesta = HttpResponse(content_type="text/csv; charset=utf-8")
    respuesta["Content-Disposition"] = f'attachment; filename="mis_gastos_{timezone.localdate():%Y%m%d}.csv"'
    respuesta.write("\ufeff")  # BOM para que Excel reconozca los acentos
    w = csv.writer(respuesta, delimiter=";")
    w.writerow([
        "parcela", "cultivo", "fecha_siembra", "estado", "fecha_gasto", "etapa", "tipo", "en_que_gasto",
        "cantidad", "costo_unidad_bs", "total_bs",
    ])
    parcelas = _gastos_por_parcela(request.user)
    for p in parcelas:
        for s in p["siembras"]:
            c = s["ciclo"]
            cultivo = f"{c.cultivo.nombre} ({c.variedad.nombre})" if c.variedad else c.cultivo.nombre
            base = [p["parcela"].nombre, cultivo, c.fecha_inicio.isoformat(), c.get_estado_display()]
            for g in s["gastos"]:
                w.writerow(base + [
                    g.fecha.isoformat() if g.fecha else "", g.etapa_nombre, g.get_tipo_display(), g.concepto,
                    _bs_csv(g.cantidad), _bs_csv(g.costo_unitario), _bs_csv(g.monto),
                ])
            w.writerow(base + ["", "", "", f"Total de la siembra ({len(s['gastos'])} gasto{'' if len(s['gastos']) == 1 else 's'})", "", "", _bs_csv(s["total"])])
        w.writerow([p["parcela"].nombre, "", "", "", "", "", "", "TOTAL DE LA PARCELA", "", "", _bs_csv(p["total"])])
    w.writerow(["", "", "", "", "", "", "", "TOTAL GENERAL", "", "", _bs_csv(sum((p["total"] for p in parcelas), 0))])
    return respuesta


# --- Agrónomo: seguimiento ------------------------------------------------------


def _resumen_productores(productores, fecha):
    """Arma la lista de productores con sus ciclos activos y atrasos."""
    ciclos = (
        CicloCultivo.objects.filter(productor__in=productores, estado=CicloCultivo.Estado.ACTIVO)
        .select_related("cultivo", "parcela")
        .prefetch_related("registros")
    )
    por_productor = defaultdict(list)
    for c in ciclos:
        regs = list(c.registros.all())
        c.n_atrasadas = sum(1 for r in regs if r.esta_atrasada(fecha))
        pendientes = sorted((r for r in regs if not r.confirmada), key=lambda r: r.fecha_programada)
        c.prox = pendientes[0] if pendientes else None
        por_productor[c.productor_id].append(c)
    resultado = []
    for p in productores:
        p.ciclos_activos = por_productor.get(p.pk, [])
        p.n_atrasadas = sum(c.n_atrasadas for c in p.ciclos_activos)
        resultado.append(p)
    resultado.sort(key=lambda p: (-p.n_atrasadas, p.first_name))
    return resultado


@rol_requerido("agronomo", permiso="productores")
def agronomo_inicio(request):
    productores = Usuario.objects.filter(rol=Usuario.Rol.PRODUCTOR, is_active=True).select_related("comunidad")
    if not request.user.es_admin:
        productores = productores.filter(agronomo=request.user)
    lista = _resumen_productores(list(productores), hoy())
    return render(
        request,
        "agronomo/inicio.html",
        {
            "productores": lista,
            "n_atrasados": sum(1 for p in lista if p.n_atrasadas),
            "n_consultas": n_pendientes(request.user),
        },
    )


@rol_requerido("agronomo", permiso="productores")
def agronomo_productor(request, pk):
    p = get_object_or_404(Usuario.objects.select_related("comunidad__zona"), pk=pk, rol=Usuario.Rol.PRODUCTOR)
    if not puede_ver_productor(request.user, p):
        raise PermissionDenied
    [p] = _resumen_productores([p], hoy())
    # La ficha muestra solo un resumen: datos de contacto y cifras.
    parcelas = list(p.parcelas.filter(activa=True).select_related("comunidad"))
    resumen = {
        "hectareas": sum(x.superficie_ha for x in parcelas),
        "ofertas": sum(1 for o in p.ofertas.all() if o.activa),
    }
    return render(
        request,
        "agronomo/productor.html",
        {"p": p, "parcelas": parcelas, "resumen": resumen},
    )
