import json

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.http import HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from apps.cuentas.permisos import rol_requerido

from .forms import AlertaForm, SuscripcionForm
from .models import Alerta, Notificacion, SuscripcionPush
from .servicios import publicar_alerta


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


# --- Alertas -------------------------------------------------------------------


def alertas_visibles(usuario):
    """Alertas vigentes que corresponden al usuario."""
    qs = Alerta.objects.filter(vigente_hasta__gte=timezone.localdate()).prefetch_related("zonas")
    if usuario.es_productor:
        zona = usuario.comunidad.zona_id if usuario.comunidad_id else None
        qs = qs.filter(Q(zonas__isnull=True) | Q(zonas=zona))
        cultivos = usuario.ciclos.filter(estado="activo").values("cultivo_id")
        qs = qs.filter(Q(cultivo__isnull=True) | Q(cultivo__in=cultivos))
    return qs.distinct()


@login_required
def lista(request):
    u = request.user
    alertas = alertas_visibles(u)
    anteriores = None
    if not u.es_productor:
        anteriores = Alerta.objects.filter(vigente_hasta__lt=timezone.localdate()).prefetch_related("zonas")[:30]
    return render(
        request,
        "alertas/lista.html",
        {"alertas": alertas, "anteriores": anteriores, "puede_crear": u.es_admin or u.es_agronomo},
    )


@login_required
def detalle(request, pk):
    alerta = get_object_or_404(Alerta.objects.prefetch_related("zonas"), pk=pk)
    u = request.user
    if u.es_productor:
        zonas = [z.pk for z in alerta.zonas.all()]
        if zonas and (not u.comunidad_id or u.comunidad.zona_id not in zonas):
            raise PermissionDenied
    return render(request, "alertas/detalle.html", {"alerta": alerta})


@rol_requerido("agronomo")
def nueva(request):
    form = AlertaForm(request.POST or None, request.FILES or None, usuario=request.user)
    if request.method == "POST" and form.is_valid():
        alerta = form.save(commit=False)
        alerta.autor = request.user
        alerta.save()
        form.save_m2m()
        n = publicar_alerta(alerta)
        messages.success(request, f"Alerta enviada a {n} productor{'es' if n != 1 else ''}.")
        return redirect("alertas:detalle", pk=alerta.pk)
    titulo = "Aviso masivo" if request.user.es_admin else "Alerta fitosanitaria"
    return render(request, "alertas/nueva.html", {"form": form, "titulo": titulo})
