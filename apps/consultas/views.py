from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Case, IntegerField, Q, Value, When
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.alertas.servicios import notificar
from apps.ciclos.models import RegistroActividad
from apps.cuentas.models import Usuario
from apps.cuentas.permisos import solo_productor

from .forms import MensajeForm, NuevaConsultaForm
from .models import Consulta, Mensaje, RespuestaRapida


def consultas_de(usuario):
    qs = Consulta.objects.select_related("productor", "agronomo", "ciclo__cultivo")
    if usuario.es_admin:
        return qs if usuario.tiene_permiso("consultas") else qs.none()
    if usuario.es_agronomo:
        return qs.filter(Q(agronomo=usuario) | Q(agronomo__isnull=True))
    return qs.filter(productor=usuario)


def n_pendientes(usuario):
    """Número para el distintivo del menú."""
    if usuario.es_productor:
        return 0
    return consultas_de(usuario).filter(estado=Consulta.Estado.ABIERTA).count()


@login_required
def lista(request):
    if request.user.es_admin and not request.user.tiene_permiso("consultas"):
        raise PermissionDenied
    qs = consultas_de(request.user)
    if not request.user.es_productor:
        qs = qs.annotate(
            prioridad=Case(
                When(estado="abierta", then=Value(0)),
                When(estado="respondida", then=Value(1)),
                default=Value(2),
                output_field=IntegerField(),
            )
        ).order_by("prioridad", "-actualizada")
    return render(request, "consultas/lista.html", {"consultas": qs[:100]})


@solo_productor
def nueva(request):
    form = NuevaConsultaForm(request.POST or None, request.FILES or None, productor=request.user)
    registro = None
    if request.GET.get("registro"):
        registro = RegistroActividad.objects.filter(pk=request.GET["registro"], ciclo__productor=request.user).first()
        if registro and not form.is_bound:
            form.initial.update({"ciclo": registro.ciclo_id, "asunto": f"Sobre: {registro.nombre}"[:120]})
    elif request.GET.get("ciclo") and not form.is_bound:
        form.initial["ciclo"] = request.GET["ciclo"]
    elif request.GET.get("asunto") and not form.is_bound:
        form.initial["asunto"] = request.GET["asunto"][:120]
        if request.GET.get("texto"):
            form.initial["texto"] = request.GET["texto"][:800]

    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        if request.POST.get("registro"):
            registro = RegistroActividad.objects.filter(
                pk=request.POST["registro"], ciclo__productor=request.user
            ).first()
        with transaction.atomic():
            c = Consulta.objects.create(
                productor=request.user,
                agronomo=request.user.agronomo,
                ciclo=d["ciclo"],
                registro=registro,
                asunto=d["asunto"],
            )
            Mensaje.objects.create(consulta=c, autor=request.user, texto=d["texto"], foto=d.get("foto") or "")
            if c.agronomo:
                destinatarios = [c.agronomo]
            else:
                destinatarios = Usuario.objects.filter(rol=Usuario.Rol.AGRONOMO, is_active=True)
            notificar(
                destinatarios, f"Consulta de {request.user}: {c.asunto}", d["texto"][:200], f"/consultas/{c.pk}/"
            )
        messages.success(request, "Consulta enviada. Le avisaremos cuando el agrónomo responda.")
        return redirect("consultas:detalle", pk=c.pk)
    return render(request, "consultas/nueva.html", {"form": form, "registro": registro})


@login_required
def detalle(request, pk):
    c = get_object_or_404(
        Consulta.objects.select_related("productor__comunidad", "agronomo", "ciclo__cultivo", "registro"), pk=pk
    )
    if not c.puede_ver(request.user):
        raise PermissionDenied
    es_productor = request.user.pk == c.productor_id
    form = MensajeForm(request.POST or None, request.FILES or None)
    if not es_productor:
        form.fields["texto"].label = "Respuesta al productor"
    else:
        form.fields["texto"].label = "Agregar un mensaje"

    if request.method == "POST" and c.estado != Consulta.Estado.CERRADA and form.is_valid():
        with transaction.atomic():
            Mensaje.objects.create(
                consulta=c,
                autor=request.user,
                texto=form.cleaned_data["texto"],
                foto=form.cleaned_data.get("foto") or "",
            )
            if es_productor:
                c.estado = Consulta.Estado.ABIERTA
                destinatarios = [c.agronomo] if c.agronomo else []
                notificar(
                    destinatarios,
                    f"{c.productor} agregó un mensaje: {c.asunto}",
                    form.cleaned_data["texto"][:200],
                    f"/consultas/{c.pk}/",
                )
            else:
                c.estado = Consulta.Estado.RESPONDIDA
                if c.agronomo_id is None and request.user.es_agronomo:
                    c.agronomo = request.user  # quien responde primero la toma
                notificar(
                    [c.productor],
                    f"El agrónomo respondió: {c.asunto}",
                    form.cleaned_data["texto"][:200],
                    f"/consultas/{c.pk}/",
                )
            c.save()
        messages.success(request, "Mensaje enviado.")
        return redirect("consultas:detalle", pk=pk)

    mensajes = list(c.mensajes.select_related("autor"))
    for m in mensajes:
        # A la derecha van los mensajes "de mi lado": los propios del productor o los del equipo técnico.
        m.de_mi_lado = (m.autor_id == c.productor_id) == es_productor
    hoy = timezone.localdate()
    contexto = {
        "c": c,
        "mensajes": mensajes,
        "fotos": [m for m in mensajes if m.foto],
        "form": form,
        "es_productor": es_productor,
        "es_tecnico": c.es_del_agronomo(request.user) and not es_productor,
        "puede_cerrar": es_productor or c.es_del_agronomo(request.user),
        "respuestas": [] if es_productor else RespuestaRapida.objects.filter(activa=True),
        "hoy": hoy,
        "ayer": hoy - timedelta(days=1),
    }
    return render(request, "consultas/detalle.html", contexto)


@login_required
@require_POST
def cerrar(request, pk):
    c = get_object_or_404(Consulta, pk=pk)
    if not (request.user.pk == c.productor_id or c.es_del_agronomo(request.user)):
        raise PermissionDenied
    c.estado = Consulta.Estado.ABIERTA if c.estado == Consulta.Estado.CERRADA else Consulta.Estado.CERRADA
    c.save(update_fields=["estado", "actualizada"])
    messages.success(request, "Consulta cerrada." if c.estado == Consulta.Estado.CERRADA else "Consulta reabierta.")
    return redirect("consultas:detalle", pk=pk)
