from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Prefetch, Q, Sum
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from apps.catalogo.models import Comunidad, Cultivo, Zona
from apps.ciclos.models import CicloCultivo

from .context_processors import ROLES_RAPIDOS

from .forms import (
    AgronomoForm,
    AsignarAgronomoForm,
    ComunidadForm,
    EntrarForm,
    RegistroCompradorForm,
    RegistroProductorForm,
    ZonaAgronomoForm,
)
from .models import Usuario
from .permisos import solo_admin, solo_agronomo


class EntrarView(auth_views.LoginView):
    template_name = "cuentas/entrar.html"
    authentication_form = EntrarForm
    redirect_authenticated_user = True


@require_POST
def entrar_rapido(request):
    """Acceso rápido en 1 clic por rol (solo en desarrollo, cuando DEBUG=True)."""
    if not settings.DEBUG:
        raise Http404()
    rol = request.POST.get("rol", "")
    preferidos = {r: u for r, _, u, _ in ROLES_RAPIDOS}
    usuario = None
    if rol in preferidos:
        usuario = (
            Usuario.objects.filter(username=preferidos[rol], is_active=True).first()
            or Usuario.objects.filter(rol=rol, is_active=True).order_by("id").first()
        )
    if not usuario:
        messages.error(request, "No hay un usuario activo disponible para ese rol.")
        return redirect("cuentas:login")
    login(request, usuario)
    siguiente = request.POST.get("next") or ""
    if siguiente and url_has_allowed_host_and_scheme(siguiente, allowed_hosts={request.get_host()}):
        return redirect(siguiente)
    return redirect("cuentas:inicio")


def registro(request):
    if request.user.is_authenticated:
        return redirect("cuentas:inicio")
    form = RegistroProductorForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        usuario = form.guardar()
        login(request, usuario)
        messages.success(request, "¡Bienvenido! Su cuenta fue creada. Ya puede registrar sus cultivos.")
        return redirect("productor:inicio")
    return render(request, "cuentas/registro.html", {"form": form})


def registro_comprador(request):
    """Registro simple para compradores: con la cuenta ven el contacto de los productores."""
    siguiente = request.POST.get("next") or request.GET.get("next") or ""
    if not url_has_allowed_host_and_scheme(siguiente, allowed_hosts={request.get_host()}):
        siguiente = ""
    if request.user.is_authenticated:
        return redirect(siguiente or "cuentas:inicio")
    form = RegistroCompradorForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        usuario = form.guardar()
        login(request, usuario)
        messages.success(request, "Cuenta creada. Ya puede contactar a los productores por WhatsApp.")
        return redirect(siguiente or "publico:ofertas")
    return render(request, "cuentas/registro_comprador.html", {"form": form, "next": siguiente})


@login_required
def inicio(request):
    """Redirige a la pantalla principal de cada rol."""
    u = request.user
    if u.es_admin:
        return redirect("panel:inicio")
    if u.es_agronomo:
        return redirect("agronomo:inicio")
    if u.es_productor:
        return redirect("productor:inicio")
    return redirect("publico:ofertas")


# --- Agrónomo: registro de productores en campo -------------------------------


@solo_agronomo
def registrar_productor(request):
    form = RegistroProductorForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        p = form.guardar(registrado_por=request.user)
        messages.success(
            request,
            f"Productor {p} registrado. Puede entrar con su celular {p.username} y la contraseña que anotó.",
        )
        return redirect("agronomo:productor", pk=p.pk)
    return render(request, "cuentas/registrar_productor.html", {"form": form})


# --- Panel del administrador --------------------------------------------------


@solo_admin
def panel(request):
    import calendar
    from datetime import datetime, time
    from apps.alertas.models import Alerta
    from apps.consultas.models import Consulta
    from apps.enfermedades.models import AnalisisImagen, Enfermedad
    from apps.mercado.models import Oferta, Pedido

    hoy = timezone.localdate()
    productores = Usuario.objects.filter(rol=Usuario.Rol.PRODUCTOR)
    activos = CicloCultivo.objects.filter(estado=CicloCultivo.Estado.ACTIVO)
    por_cultivo = list(
        activos.values("cultivo_id", "cultivo__nombre")
        .annotate(n=Count("id"), sup=Sum("superficie_ha"))
        .order_by("-sup")
    )
    por_zona = list(
        activos.values("parcela__comunidad__zona__nombre")
        .annotate(n=Count("id"), sup=Sum("superficie_ha"))
        .order_by("parcela__comunidad__zona__nombre")
    )

    # Datos para el gráfico multicolor agrupado (hasta 5 cultivos)
    ofertas_por_cultivo = dict(
        Oferta.objects.visibles().values_list("cultivo_id").annotate(n=Count("id"))
    )
    analisis_por_cultivo = dict(
        AnalisisImagen.objects.exclude(cultivo__isnull=True).values_list("cultivo_id").annotate(n=Count("id"))
    )
    grupos_brutos = []
    vistos_cultivos = set()
    for f in por_cultivo[:5]:
        cid = f["cultivo_id"]
        vistos_cultivos.add(cid)
        grupos_brutos.append({
            "nombre": f["cultivo__nombre"],
            "ciclos": int(f["n"] or 0),
            "sup": round(float(f["sup"] or 0), 1),
            "ofertas": int(ofertas_por_cultivo.get(cid, 0)),
            "analisis": int(analisis_por_cultivo.get(cid, 0)),
        })
    if len(grupos_brutos) < 4:
        for c in Cultivo.objects.filter(activo=True).exclude(pk__in=vistos_cultivos)[: 4 - len(grupos_brutos)]:
            grupos_brutos.append({
                "nombre": c.nombre,
                "ciclos": 0,
                "sup": 0.0,
                "ofertas": int(ofertas_por_cultivo.get(c.pk, 0)),
                "analisis": int(analisis_por_cultivo.get(c.pk, 0)),
            })

    max_c = max((g["ciclos"] for g in grupos_brutos), default=1) or 1
    max_s = max((g["sup"] for g in grupos_brutos), default=1.0) or 1.0
    max_o = max((g["ofertas"] for g in grupos_brutos), default=1) or 1
    max_a = max((g["analisis"] for g in grupos_brutos), default=1) or 1

    def _altura_pct(val, maximo):
        if not val:
            return 4
        return max(10, min(100, round((float(val) / float(maximo)) * 100)))

    grafico_grupos = [
        {
            **g,
            "h_ciclos": _altura_pct(g["ciclos"], max_c),
            "h_sup": _altura_pct(g["sup"], max_s),
            "h_ofertas": _altura_pct(g["ofertas"], max_o),
            "h_analisis": _altura_pct(g["analisis"], max_a),
        }
        for g in grupos_brutos
    ]

    # Calendario real del mes + eventos en los próximos/últimos meses
    eventos_cal = {}

    def _add_ev(fecha_obj, titulo, color):
        if not fecha_obj:
            return
        k = fecha_obj.isoformat()
        eventos_cal.setdefault(k, []).append({"titulo": titulo, "color": color})

    _add_ev(hoy, "Hoy", "azul")
    for c in CicloCultivo.objects.select_related("cultivo").order_by("-fecha_inicio")[:25]:
        _add_ev(c.fecha_inicio, f"Siembra: {c.cultivo.nombre}", "verde")
    for al in Alerta.objects.order_by("-creada")[:15]:
        _add_ev(timezone.localdate(al.creada), f"Alerta: {al.titulo}", "rosa")
        _add_ev(al.vigente_hasta, f"Fin alerta: {al.titulo}", "ambar")
    for an in AnalisisImagen.objects.select_related("enfermedad_principal").order_by("-creado")[:15]:
        etq = an.enfermedad_principal.nombre if an.enfermedad_principal else "Escaneo IA"
        _add_ev(timezone.localdate(an.creado), f"IA: {etq}", "ambar" if an.estado_salud == "no_planta" else "rosa")

    meses_es = [
        "", "ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO",
        "JULIO", "AGOSTO", "SEPTIEMBRE", "OCTUBRE", "NOVIEMBRE", "DICIEMBRE",
    ]
    cal = calendar.Calendar(firstweekday=0)
    cal_semanas = []
    for semana in cal.monthdatescalendar(hoy.year, hoy.month):
        fila = []
        for d in semana:
            evs = eventos_cal.get(d.isoformat(), [])
            color = "azul" if d == hoy else (evs[0]["color"] if evs else "")
            fila.append({
                "dia": d.day,
                "en_mes": d.month == hoy.month,
                "es_hoy": d == hoy,
                "color": color,
                "tooltip": " · ".join(e["titulo"] for e in evs[:2]),
            })
        cal_semanas.append(fila)

    # Registros y diagnósticos recientes (tabla principal)
    registros_mix = []
    for c in CicloCultivo.objects.select_related("productor", "cultivo").order_by("-creado")[:4]:
        color_c = "verde" if c.estado == CicloCultivo.Estado.ACTIVO else ("azul" if c.estado == CicloCultivo.Estado.COSECHADO else "rosa")
        registros_mix.append({
            "ts": c.creado,
            "nombre": str(c.productor),
            "detalle": f"{c.cultivo.nombre} · {c.superficie_ha} ha",
            "fecha": c.fecha_inicio,
            "estado": c.get_estado_display(),
            "color": color_c,
            "url": reverse("panel:productor", args=[c.productor_id]),
        })
    for an in AnalisisImagen.objects.select_related("usuario", "cultivo", "enfermedad_principal").order_by("-creado")[:4]:
        if an.estado_salud == "no_planta":
            est, col = "No planta", "ambar"
        elif an.estado_salud == "sana":
            est, col = "Hoja sana", "verde"
        elif an.estado_salud == "enferma":
            est, col = f"IA {an.confianza_pct}%", "rosa"
        else:
            est, col = "Vigilar", "ambar"
        nombre_u = str(an.usuario) if an.usuario else "Visitante web"
        det = an.enfermedad_principal.nombre if an.enfermedad_principal else (an.cultivo.nombre if an.cultivo else "Diagnóstico visual")
        registros_mix.append({
            "ts": an.creado,
            "nombre": nombre_u,
            "detalle": det,
            "fecha": timezone.localdate(an.creado),
            "estado": est,
            "color": col,
            "url": reverse("enfermedades:resultado", args=[an.pk]),
        })
    for of in Oferta.objects.select_related("productor", "cultivo").order_by("-creada")[:3]:
        registros_mix.append({
            "ts": of.creada,
            "nombre": str(of.productor),
            "detalle": f"Oferta: {of.cultivo.nombre}",
            "fecha": timezone.localdate(of.creada),
            "estado": "En mercado" if of.activa else "Pausada",
            "color": "azul" if of.activa else "ambar",
            "url": reverse("panel:mercado"),
        })
    # Equipo y productores (tarjetas de contactos)
    colores_avatar = ["rosa", "morado", "ambar", "azul"]
    contactos_panel = []
    usuarios_contacto = list(
        Usuario.objects.filter(rol__in=[Usuario.Rol.AGRONOMO, Usuario.Rol.PRODUCTOR], is_active=True)
        .select_related("comunidad")
        .order_by("rol", "-id")[:6]
    )
    for idx, usr in enumerate(usuarios_contacto):
        nom = usr.get_full_name() or usr.username
        partes = [p[0].upper() for p in nom.split()[:2] if p]
        iniciales = "".join(partes) or usr.username[:2].upper()
        sub = "Agrónomo" if usr.es_agronomo else (str(usr.comunidad) if usr.comunidad else "Productor")
        contactos_panel.append({
            "nombre": nom,
            "subtexto": f"{sub} · {usr.username}",
            "iniciales": iniciales,
            "color": colores_avatar[idx % len(colores_avatar)],
            "url": reverse("panel:agronomos") if usr.es_agronomo else reverse("panel:productor", args=[usr.pk]),
        })

    # Actividad reciente (consultas y alertas)
    feed_mix = []
    for q in Consulta.objects.select_related("productor").prefetch_related("mensajes").order_by("-actualizada")[:4]:
        ultimo_msg = q.mensajes.last()
        if q.estado == Consulta.Estado.ABIERTA:
            etq, col = "Responder", "rosa"
        elif q.estado == Consulta.Estado.RESPONDIDA:
            etq, col = "Respondida", "verde"
        else:
            etq, col = "Cerrada", "azul"
        feed_mix.append({
            "ts": q.actualizada,
            "autor": str(q.productor),
            "accion": "consultó sobre",
            "titulo": q.asunto,
            "texto": ultimo_msg.texto if ultimo_msg else "Sin mensajes adicionales.",
            "etiqueta": etq,
            "color": col,
            "url": reverse("consultas:detalle", args=[q.pk]),
        })
    for al in Alerta.objects.select_related("autor").order_by("-creada")[:3]:
        feed_mix.append({
            "ts": al.creada,
            "autor": str(al.autor) if al.autor else "Administración",
            "accion": "emitió aviso",
            "titulo": al.titulo,
            "texto": al.mensaje,
            "etiqueta": "Vigente" if al.vigente else "Finalizada",
            "color": "ambar" if al.es_urgente else "verde",
            "url": reverse("alertas:detalle", args=[al.pk]),
        })

    def _norm_dt(val):
        if isinstance(val, datetime):
            return val
        return timezone.make_aware(datetime.combine(val, time.min))

    actividad_feed = sorted(feed_mix, key=lambda x: _norm_dt(x["ts"]), reverse=True)[:4]
    ultimos_registros = sorted(registros_mix, key=lambda x: _norm_dt(x["ts"]), reverse=True)[:6]

    contexto = {
        "n_productores": productores.count(),
        "n_sin_verificar": productores.filter(verificado=False, is_active=True).count(),
        "n_sin_agronomo": productores.filter(agronomo__isnull=True).count(),
        "n_agronomos": Usuario.objects.filter(rol=Usuario.Rol.AGRONOMO, is_active=True).count(),
        "n_revision": Cultivo.objects.filter(estado=Cultivo.Estado.REVISION).count(),
        "n_ciclos": activos.count(),
        "n_enfermedades": Enfermedad.objects.filter(activa=True).count(),
        "n_analisis": AnalisisImagen.objects.count(),
        "n_ofertas": Oferta.objects.visibles().count(),
        "n_pedidos": Pedido.objects.visibles().count(),
        "n_consultas_abiertas": Consulta.objects.filter(estado=Consulta.Estado.ABIERTA).count(),
        "n_alertas_vigentes": Alerta.objects.filter(vigente_hasta__gte=hoy).count(),
        "superficie": activos.aggregate(s=Sum("superficie_ha"))["s"] or 0,
        "por_cultivo": por_cultivo,
        "por_zona": por_zona,
        "grafico_grupos": grafico_grupos,
        "cal_mes_titulo": f"{meses_es[hoy.month]} {hoy.year}",
        "cal_anio": hoy.year,
        "cal_mes": hoy.month,
        "cal_hoy": hoy.isoformat(),
        "cal_semanas": cal_semanas,
        "cal_eventos": eventos_cal,
        "ultimos_registros": ultimos_registros,
        "contactos_panel": contactos_panel,
        "actividad_feed": actividad_feed,
    }
    return render(request, "panel/inicio.html", contexto)


@solo_admin
def agronomos(request):
    lista = Usuario.objects.filter(rol=Usuario.Rol.AGRONOMO).annotate(
        n_productores=Count("productores_asignados", distinct=True)
    ).prefetch_related("zonas").order_by("-is_active", "first_name")
    return render(request, "panel/agronomos.html", {"agronomos": lista})


@solo_admin
def agronomo_nuevo(request):
    form = AgronomoForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        a = form.save()
        messages.success(request, f"Agrónomo {a} creado.")
        return redirect("panel:agronomos")
    return render(request, "form.html", {"form": form, "titulo": "Nuevo agrónomo", "volver": "panel:agronomos"})


@solo_admin
@require_POST
def agronomo_estado(request, pk):
    a = get_object_or_404(Usuario, pk=pk, rol=Usuario.Rol.AGRONOMO)
    a.is_active = not a.is_active
    a.save(update_fields=["is_active"])
    messages.success(request, f"{a} {'activado' if a.is_active else 'desactivado'}.")
    return redirect("panel:agronomos")


@solo_admin
def productores(request):
    qs = Usuario.objects.filter(rol=Usuario.Rol.PRODUCTOR).select_related("comunidad__zona", "agronomo")
    zona = request.GET.get("zona")
    filtro = request.GET.get("filtro")
    buscar = request.GET.get("q", "").strip()
    if zona:
        qs = qs.filter(comunidad__zona_id=zona)
    if filtro == "sin_verificar":
        qs = qs.filter(verificado=False)
    elif filtro == "sin_agronomo":
        qs = qs.filter(agronomo__isnull=True)
    if buscar:
        qs = qs.filter(Q(first_name__icontains=buscar) | Q(last_name__icontains=buscar) | Q(username__icontains=buscar))
    contexto = {
        "productores": qs.order_by("verificado", "first_name")[:200],
        "zonas": Zona.objects.all(),
        "zona": zona,
        "filtro": filtro,
        "q": buscar,
    }
    return render(request, "panel/productores.html", contexto)


@solo_admin
def productor_admin(request, pk):
    p = get_object_or_404(Usuario, pk=pk, rol=Usuario.Rol.PRODUCTOR)
    form = AsignarAgronomoForm(request.POST or None, instance=p)
    if request.method == "POST":
        accion = request.POST.get("accion")
        if accion == "verificar":
            p.verificado = not p.verificado
            p.verificado_en = timezone.now() if p.verificado else None
            p.save(update_fields=["verificado", "verificado_en"])
            if p.verificado:
                from apps.mercado.avisos import productor_verificado

                productor_verificado(p)
            messages.success(request, f"{p} {'verificado' if p.verificado else 'marcado como no verificado'}.")
            return redirect("panel:productor", pk=p.pk)
        if accion == "activo":
            p.is_active = not p.is_active
            p.save(update_fields=["is_active"])
            messages.success(request, f"Cuenta {'activada' if p.is_active else 'desactivada'}.")
            return redirect("panel:productor", pk=p.pk)
        if form.is_valid():
            form.save()
            messages.success(request, "Agrónomo asignado.")
            return redirect("panel:productor", pk=p.pk)
    ciclos = list(p.ciclos.select_related("cultivo", "parcela").order_by("-fecha_inicio"))
    for c in ciclos:
        # Solo lectura, para mostrar en la ficha y en el detalle del ciclo.
        c.pct = c.avance()
        c.n_atrasadas = len(c.atrasadas()) if c.estado == "activo" else 0
        c.prox = c.proxima() if c.estado == "activo" else None
    parcelas = list(p.parcelas.all())
    resumen = {
        "en_curso": sum(1 for c in ciclos if c.estado == "activo"),
        "parcelas": len(parcelas),
        "hectareas": sum(x.superficie_ha for x in parcelas),
        "ofertas": sum(1 for o in p.ofertas.all() if o.activa),
        "atrasadas": sum(c.n_atrasadas for c in ciclos),
    }
    return render(
        request, "panel/productor.html", {"p": p, "form": form, "ciclos": ciclos, "resumen": resumen}
    )


PRODUCTORES = Q(usuarios__rol="productor")


@solo_admin
def zonas(request):
    """Zonas y comunidades: crear, renombrar, desactivar y asignar agrónomo."""
    comunidades = Comunidad.objects.order_by("-activa", "nombre")
    lista = (
        Zona.objects.select_related("agronomo")
        .annotate(n_productores=Count("comunidades__usuarios", filter=Q(comunidades__usuarios__rol="productor")))
        .prefetch_related(Prefetch("comunidades", queryset=comunidades))
        .order_by("-activa", "nombre")
    )
    form = ZonaAgronomoForm(prefix="nueva")
    if request.method == "POST":
        form = ZonaAgronomoForm(request.POST, prefix="nueva")
        if form.is_valid():
            zona = form.save()
            messages.success(request, f"Zona «{zona}» creada. Ahora agregue sus comunidades.")
            return redirect("panel:zona", pk=zona.pk)
    return render(request, "panel/zonas.html", {"zonas": lista, "form": form})


@solo_admin
def zona_editar(request, pk):
    zona = get_object_or_404(Zona.objects.select_related("agronomo"), pk=pk)
    form = ZonaAgronomoForm(instance=zona)
    form_comunidad = ComunidadForm(initial={"zona": zona}, prefix="com")
    if request.method == "POST" and "com-nombre" in request.POST:
        form_comunidad = ComunidadForm(request.POST, prefix="com")
        if form_comunidad.is_valid():
            c = form_comunidad.save()
            messages.success(request, f"Comunidad «{c.nombre}» agregada a {c.zona}.")
            return redirect("panel:zona", pk=c.zona_id)
    elif request.method == "POST":
        form = ZonaAgronomoForm(request.POST, instance=zona)
        if form.is_valid():
            zona = form.save()
            if form.cleaned_data["aplicar_existentes"]:
                n = Usuario.objects.filter(rol=Usuario.Rol.PRODUCTOR, comunidad__zona=zona).update(agronomo=zona.agronomo)
                messages.success(request, f"Zona actualizada y {n} productores asignados a {zona.agronomo or 'nadie'}.")
            else:
                messages.success(request, "Zona actualizada. Los productores nuevos se asignarán automáticamente.")
            return redirect("panel:zona", pk=zona.pk)
    comunidades = zona.comunidades.annotate(
        n_productores=Count("usuarios", filter=PRODUCTORES, distinct=True), n_parcelas=Count("parcelas", distinct=True)
    ).order_by("-activa", "nombre")
    contexto = {"zona": zona, "form": form, "form_comunidad": form_comunidad, "comunidades": comunidades}
    return render(request, "panel/zona.html", contexto)


@solo_admin
@require_POST
def zona_estado(request, pk):
    zona = get_object_or_404(Zona, pk=pk)
    zona.activa = not zona.activa
    zona.save(update_fields=["activa"])
    if zona.activa:
        messages.success(request, f"Zona «{zona}» activada.")
    else:
        messages.success(request, f"Zona «{zona}» desactivada. Sus productores y parcelas siguen igual.")
    return redirect("panel:zona", pk=zona.pk)


@solo_admin
def comunidad_editar(request, pk):
    c = get_object_or_404(Comunidad.objects.select_related("zona"), pk=pk)
    form = ComunidadForm(request.POST or None, instance=c)
    if request.method == "POST" and form.is_valid():
        c = form.save()
        messages.success(request, f"Comunidad «{c.nombre}» guardada.")
        return redirect("panel:zona", pk=c.zona_id)
    volver = reverse("panel:zona", args=[c.zona_id])
    return render(request, "form.html", {"form": form, "titulo": f"Comunidad {c.nombre}", "volver_url": volver})


@solo_admin
@require_POST
def comunidad_estado(request, pk):
    c = get_object_or_404(Comunidad, pk=pk)
    c.activa = not c.activa
    c.save(update_fields=["activa"])
    messages.success(request, f"Comunidad «{c.nombre}» {'activada' if c.activa else 'desactivada'}.")
    return redirect("panel:zona", pk=c.zona_id)
