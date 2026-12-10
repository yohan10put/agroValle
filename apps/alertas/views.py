import json

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q
from django.http import HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from apps.catalogo.models import Cultivo, Zona
from apps.cuentas.models import Usuario
from apps.cuentas.permisos import rol_requerido

from .forms import AlertaForm, SuscripcionForm
from .models import Alerta, Notificacion, PlantillaAlerta, SuscripcionPush
from .servicios import productores_para, publicar_alerta


# --- Bandeja de avisos (todos los roles) ---------------------------------------


@login_required
def bandeja(request):
    notis = request.user.notificaciones.all()[:100]
    return render(
        request,
        "alertas/bandeja.html",
        {"notificaciones": notis, "vapid_publica": settings.VAPID_PUBLIC_KEY},
    )


@login_required
def abrir(request, pk):
    n = get_object_or_404(Notificacion, pk=pk, usuario=request.user)
    if not n.leida:
        n.leida = True
        n.save(update_fields=["leida"])
    if n.url and url_has_allowed_host_and_scheme(n.url, allowed_hosts={request.get_host()}):
        return redirect(n.url)
    return redirect("alertas:bandeja")


@login_required
@require_POST
def leer_todas(request):
    request.user.notificaciones.filter(leida=False).update(leida=True)
    return redirect("alertas:bandeja")


@login_required
@require_POST
def suscribir(request):
    try:
        datos = json.loads(request.body)
        datos = {"endpoint": datos["endpoint"], **datos.get("keys", {})}
    except (ValueError, KeyError, TypeError):
        return HttpResponseBadRequest("Datos inválidos")
    form = SuscripcionForm(datos)
    if not form.is_valid():
        return HttpResponseBadRequest("Datos inválidos")
    SuscripcionPush.objects.update_or_create(
        endpoint=form.cleaned_data["endpoint"],
        defaults={
            "usuario": request.user,
            "p256dh": form.cleaned_data["p256dh"],
            "auth": form.cleaned_data["auth"],
            "navegador": request.headers.get("User-Agent", "")[:200],
        },
    )
    return JsonResponse({"ok": True})


@login_required
@require_POST
def desuscribir(request):
    try:
        endpoint = json.loads(request.body)["endpoint"]
    except (ValueError, KeyError, TypeError):
        return HttpResponseBadRequest("Datos inválidos")
    SuscripcionPush.objects.filter(usuario=request.user, endpoint=endpoint).delete()
    return JsonResponse({"ok": True})


EMOJIS_TIPO = ["📌", "⚠️", "🌧️", "🌪️", "🔥", "🐛", "🦗", "🌱", "🚜", "🚚", "💧", "📣", "🧺", "🌽", "🥔", "🍅"]


# --- Alertas -------------------------------------------------------------------


def alertas_visibles(usuario):
    """Alertas vigentes que corresponden al usuario."""
    qs = Alerta.objects.filter(vigente_hasta__gte=timezone.localdate()).prefetch_related("zonas", "cultivos")
    if usuario.es_productor:
        zona = usuario.comunidad.zona_id if usuario.comunidad_id else None
        qs = qs.filter(Q(zonas__isnull=True) | Q(zonas=zona))
        cultivos = usuario.ciclos.filter(estado="activo").values("cultivo_id")
        qs = qs.filter(Q(cultivos__isnull=True) | Q(cultivos__in=cultivos))
    return qs.distinct()


@login_required
def lista(request):
    u = request.user
    alertas = alertas_visibles(u)
    anteriores = None
    if not u.es_productor:
        anteriores = Alerta.objects.filter(vigente_hasta__lt=timezone.localdate()).prefetch_related(
            "zonas", "cultivos"
        )[:30]
    return render(
        request,
        "alertas/lista.html",
        {"alertas": alertas, "anteriores": anteriores, "puede_crear": u.tiene_permiso("alertas") or u.es_agronomo},
    )


@login_required
def detalle(request, pk):
    alerta = get_object_or_404(Alerta.objects.prefetch_related("zonas", "cultivos"), pk=pk)
    u = request.user
    if u.es_productor:
        zonas = [z.pk for z in alerta.zonas.all()]
        if zonas and (not u.comunidad_id or u.comunidad.zona_id not in zonas):
            raise PermissionDenied
    return render(request, "alertas/detalle.html", {"alerta": alerta})


def _ids(request, nombre):
    return [int(v) for v in request.GET.getlist(nombre) if v.isdigit()]


def _inicial_desde_consulta(request):
    """Desde una consulta («Crear alerta de este brote») llegan la zona y el cultivo ya marcados."""
    inicial = {}
    if request.method == "GET":
        for campo, clave in (("zonas", "zona"), ("cultivos", "cultivo")):
            ids = [v for v in request.GET.getlist(clave) if v.isdigit()]
            if ids:
                inicial[campo] = ids
    return inicial


def _zonas_con_productores(form):
    activos = Q(comunidades__usuarios__rol=Usuario.Rol.PRODUCTOR, comunidades__usuarios__is_active=True)
    return form.fields["zonas"].queryset.annotate(
        n_productores=Count("comunidades__usuarios", filter=activos)
    ).order_by("nombre")


def _plantillas_permitidas(form, usuario):
    """Plantillas activas que el usuario puede usar y sus datos para llenar el formulario."""
    plantillas = PlantillaAlerta.objects.filter(activa=True).prefetch_related("zonas", "cultivos")
    plantillas_datos = [
        {
            "id": p.pk,
            "tipo": p.tipo,
            "urgencia": p.urgencia,
            "titulo": p.titulo,
            "mensaje": p.mensaje,
            "dias": p.dias_vigencia,
            "zonas": [z.pk for z in p.zonas.all()],
            "cultivos": [c.pk for c in p.cultivos.all()],
        }
        for p in plantillas
        if usuario.es_admin or p.tipo in dict(form.fields["tipo"].choices)
    ]
    ids = {d["id"] for d in plantillas_datos}
    return [p for p in plantillas if p.pk in ids], plantillas_datos


@rol_requerido("agronomo", permiso="alertas")
def nueva(request):
    form = AlertaForm(
        request.POST or None, request.FILES or None, usuario=request.user, initial=_inicial_desde_consulta(request)
    )
    if request.method == "POST" and form.is_valid():
        alerta = form.save(commit=False)
        alerta.autor = request.user
        alerta.save()
        form.save_m2m()
        n = publicar_alerta(alerta)
        messages.success(request, f"Alerta enviada a {n} productor{'es' if n != 1 else ''}.")
        return redirect("alertas:detalle", pk=alerta.pk)
    plantillas, plantillas_datos = _plantillas_permitidas(form, request.user)

    def elegidos(campo):
        return {str(v) for v in (form[campo].value() or [])}

    tipos = [{"valor": t.slug, "emoji": t.emoji, "texto": t.nombre} for t in form.tipos]
    contexto = {
        "form": form,
        "titulo": "Aviso masivo" if request.user.es_admin else "Alerta fitosanitaria",
        "tipos": tipos,
        "tipo_elegido": form["tipo"].value() or Alerta.Tipo.OTRO,
        "emojis_tipo": EMOJIS_TIPO,
        "zonas": _zonas_con_productores(form),
        "zonas_elegidas": elegidos("zonas"),
        "cultivos": form.fields["cultivos"].queryset,
        "cultivos_elegidos": elegidos("cultivos"),
        "plantillas": plantillas,
        "plantillas_datos": plantillas_datos,
        "n_total": productores_para().count(),
        "hoy": timezone.localdate(),
    }
    return render(request, "alertas/nueva.html", contexto)


@rol_requerido("agronomo", permiso="alertas")
def alcance(request):
    """Cuántos productores recibirían la alerta con esas zonas y cultivos (contador en vivo)."""
    zonas = Zona.objects.filter(pk__in=_ids(request, "zonas"))
    cultivos = Cultivo.objects.filter(pk__in=_ids(request, "cultivos"))
    return JsonResponse({"productores": productores_para(list(zonas), list(cultivos)).count()})
