"""Creación y envío de notificaciones.

Las notificaciones se guardan en la base de datos (bandeja interna) y quedan con
push="pendiente". El proceso ``procesar_notificaciones`` (servicio *worker*) las
envía como notificación push a los teléfonos suscritos.
"""
import json
import logging
import re
from collections import defaultdict
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from .models import Notificacion, SuscripcionPush, TareaDiaria

log = logging.getLogger(__name__)


def alertas_visibles(usuario):
    """Alertas vigentes que corresponden al usuario."""
    from .models import Alerta

    qs = Alerta.objects.filter(vigente_hasta__gte=timezone.localdate()).prefetch_related("zonas", "cultivos")
    if usuario.es_productor:
        zona = usuario.comunidad.zona_id if usuario.comunidad_id else None
        qs = qs.filter(Q(zonas__isnull=True) | Q(zonas=zona))
        cultivos = usuario.ciclos.filter(estado="activo").values("cultivo_id")
        qs = qs.filter(Q(cultivos__isnull=True) | Q(cultivos__in=cultivos))
    return qs.distinct()


_URL_ALERTA = re.compile(r"^/alertas/(\d+)/$")
_URL_ACTIVIDAD = re.compile(r"^/mi/ciclos/\d+/actividad/(\d+)/$")


def avisos_vigentes(usuario, limite=30):
    """Avisos que todavía importan; los pasados no se muestran.

    - Alerta: solo si sigue vigente y toca a la zona o a los cultivos en curso del usuario.
    - Actividad del calendario: solo mientras siga sin confirmar.
    - Recordatorio diario general ("/mi/"): solo el de hoy.
    - Otros (consultas, mercado): sin leer, o de los últimos 7 días.
    """
    from apps.ciclos.models import RegistroActividad

    hoy = timezone.localdate()
    notis = list(usuario.notificaciones.filter(creada__date__gte=hoy - timedelta(days=60))[:150])
    ids_alerta = {int(m.group(1)) for n in notis if (m := _URL_ALERTA.match(n.url))}
    ids_act = {int(m.group(1)) for n in notis if (m := _URL_ACTIVIDAD.match(n.url))}
    alertas_ok = set(alertas_visibles(usuario).filter(pk__in=ids_alerta).values_list("pk", flat=True)) if ids_alerta else set()
    act_ok = (
        set(
            RegistroActividad.objects.filter(
                pk__in=ids_act, fecha_real__isnull=True, ciclo__estado="activo"
            ).values_list("pk", flat=True)
        )
        if ids_act
        else set()
    )
    vigentes = []
    for n in notis:
        if m := _URL_ALERTA.match(n.url):
            ok = int(m.group(1)) in alertas_ok
        elif m := _URL_ACTIVIDAD.match(n.url):
            ok = int(m.group(1)) in act_ok
        elif n.url == "/mi/":
            ok = timezone.localdate(n.creada) == hoy
        else:
            ok = not n.leida or timezone.localdate(n.creada) >= hoy - timedelta(days=7)
        if ok:
            vigentes.append(n)
            if len(vigentes) >= limite:
                break
    return vigentes


def notificar(usuarios, titulo, texto="", url=""):
    """Crea una notificación para cada usuario. Devuelve cuántas se crearon."""
    objs = [Notificacion(usuario=u, titulo=titulo[:140], texto=texto, url=url) for u in usuarios]
    Notificacion.objects.bulk_create(objs, batch_size=500)
    return len(objs)


def push_configurado():
    return bool(settings.VAPID_PUBLIC_KEY and settings.VAPID_PRIVATE_KEY)


def enviar_push_pendientes(limite=500):
    """Envía las notificaciones pendientes. Seguro de correr en paralelo."""
    if not push_configurado():
        return 0
    from pywebpush import WebPushException, webpush

    ids = list(Notificacion.objects.filter(push=Notificacion.Push.PENDIENTE).values_list("id", flat=True)[:limite])
    enviadas = 0
    for nid in ids:
        # Reclamar la notificación de forma atómica (evita envíos dobles).
        if not Notificacion.objects.filter(pk=nid, push=Notificacion.Push.PENDIENTE).update(
            push=Notificacion.Push.ENVIANDO
        ):
            continue
        n = Notificacion.objects.get(pk=nid)
        subs = list(SuscripcionPush.objects.filter(usuario_id=n.usuario_id))
        if not subs:
            Notificacion.objects.filter(pk=nid).update(push=Notificacion.Push.SIN_SUSCRIPCION)
            continue
        datos = json.dumps({"titulo": n.titulo, "texto": n.texto[:200], "url": f"/avisos/{n.pk}/"})
        ok = False
        for s in subs:
            try:
                webpush(
                    subscription_info={"endpoint": s.endpoint, "keys": {"p256dh": s.p256dh, "auth": s.auth}},
                    data=datos,
                    vapid_private_key=settings.VAPID_PRIVATE_KEY,
                    vapid_claims={"sub": f"mailto:{settings.VAPID_EMAIL}"},
                    ttl=60 * 60 * 24,
                    timeout=10,
                )
                ok = True
            except WebPushException as e:
                codigo = getattr(e.response, "status_code", None)
                if codigo in (404, 410):  # el teléfono canceló la suscripción
                    s.delete()
                else:
                    log.warning("Push falló (%s) para usuario %s: %s", codigo, n.usuario_id, e)
            except Exception as e:  # red caída, etc.
                log.warning("Push falló para usuario %s: %s", n.usuario_id, e)
        estado = Notificacion.Push.ENVIADA if ok else Notificacion.Push.ERROR
        Notificacion.objects.filter(pk=nid).update(push=estado)
        enviadas += ok
    return enviadas


# --- Destinatarios ------------------------------------------------------------


def productores_para(zonas=(), cultivos=()):
    """Productores activos de esas zonas con alguno de esos cultivos en curso (vacío = sin filtro)."""
    from apps.ciclos.models import CicloCultivo
    from apps.cuentas.models import Usuario

    qs = Usuario.objects.filter(rol=Usuario.Rol.PRODUCTOR, is_active=True)
    if zonas:
        qs = qs.filter(comunidad__zona__in=zonas)
    if cultivos:
        con_cultivo = CicloCultivo.objects.filter(
            cultivo__in=cultivos, estado=CicloCultivo.Estado.ACTIVO
        ).values("productor_id")
        qs = qs.filter(pk__in=con_cultivo)
    return qs.distinct()


def destinatarios_alerta(alerta):
    return productores_para(list(alerta.zonas.all()), list(alerta.cultivos.all()))


@transaction.atomic
def publicar_alerta(alerta):
    usuarios = list(destinatarios_alerta(alerta))
    prefijo = "⚠️ URGENTE · " if alerta.es_urgente else ""
    titulo = f"{prefijo}{alerta.get_tipo_display()}: {alerta.titulo}"
    notificar(usuarios, titulo, alerta.mensaje[:300], f"/alertas/{alerta.pk}/")
    alerta.n_destinatarios = len(usuarios)
    alerta.save(update_fields=["n_destinatarios"])
    return len(usuarios)


def notificar_devolucion(cultivo):
    """Avisa al agrónomo que envió el contenido que el administrador se lo devolvió.

    Si no se sabe quién lo envió, avisa a todos los agrónomos activos.
    """
    from django.contrib.auth import get_user_model
    from django.urls import reverse

    if cultivo.enviado_por_id and cultivo.enviado_por.is_active:
        usuarios = [cultivo.enviado_por]
    else:
        usuarios = list(get_user_model().objects.filter(rol="agronomo", is_active=True))
    texto = cultivo.comentario_revision or "Revise el contenido y vuelva a enviarlo."
    return notificar(
        usuarios,
        f"El administrador devolvió el contenido de {cultivo.nombre}",
        texto[:300],
        reverse("agronomo:cultivo", args=[cultivo.pk]),
    )


def notificar_observacion(cultivo, texto):
    """Avisa a los agrónomos que el administrador dejó una observación en el contenido."""
    from django.contrib.auth import get_user_model
    from django.urls import reverse

    if cultivo.enviado_por_id and cultivo.enviado_por.is_active:
        usuarios = [cultivo.enviado_por]
    else:
        usuarios = list(get_user_model().objects.filter(rol="agronomo", is_active=True))
    return notificar(
        usuarios,
        f"Observación del administrador en {cultivo.nombre}",
        texto[:300],
        reverse("agronomo:cultivo", args=[cultivo.pk]),
    )


def notificar_plan_nuevo(cultivo):
    from apps.ciclos.models import CicloCultivo

    ciclos = CicloCultivo.objects.filter(
        cultivo=cultivo, estado=CicloCultivo.Estado.ACTIVO, version_plan__lt=cultivo.version
    ).select_related("productor")
    for c in ciclos:
        notificar(
            [c.productor],
            f"Hay recomendaciones nuevas para su {cultivo.nombre.lower()}",
            "Los agrónomos actualizaron el plan. Entre para ver si quiere aplicarlo.",
            f"/mi/ciclos/{c.pk}/",
        )
    return len(ciclos)


def nombre_corto(nombres, maximo=3):
    if len(nombres) <= maximo:
        return ", ".join(nombres)
    return ", ".join(nombres[:maximo]) + f" y {len(nombres) - maximo} más"


def enviar_recordatorios(fecha=None):
    """Recordatorios del día. Devuelve None si ya se enviaron hoy."""
    from apps.ciclos.models import CicloCultivo, RegistroActividad

    fecha = fecha or timezone.localdate()
    try:
        with transaction.atomic():
            TareaDiaria.objects.create(nombre="recordatorios", fecha=fecha)
    except IntegrityError:
        return None

    pendientes = RegistroActividad.objects.filter(
        fecha_real__isnull=True,
        ciclo__estado=CicloCultivo.Estado.ACTIVO,
        ciclo__productor__is_active=True,
        fecha_programada__lte=fecha,
        fecha_programada__gte=fecha - timedelta(days=60),
    ).select_related("ciclo__productor__agronomo", "ciclo__cultivo")

    toca_hoy = defaultdict(list)          # productor -> actividades que empiezan hoy
    nuevas_atrasadas = defaultdict(list)  # productor -> actividades que hoy pasan a atrasadas
    por_agronomo = defaultdict(set)       # agrónomo -> productores con atrasos nuevos
    for r in pendientes:
        p = r.ciclo.productor
        if r.fecha_programada == fecha:
            toca_hoy[p].append(r)
        elif r.fecha_limite() == fecha - timedelta(days=1):
            nuevas_atrasadas[p].append(r)
            if p.agronomo_id:
                por_agronomo[p.agronomo].add(p)

    n = 0
    for p, regs in toca_hoy.items():
        nombres = [f"{r.nombre} ({r.ciclo.cultivo})" for r in regs]
        url = f"/mi/ciclos/{regs[0].ciclo_id}/actividad/{regs[0].pk}/" if len(regs) == 1 else "/mi/"
        n += notificar([p], "Hoy le toca: " + nombre_corto([r.nombre for r in regs]), "; ".join(nombres), url)
    for p, regs in nuevas_atrasadas.items():
        n += notificar(
            [p],
            "Tiene actividades sin confirmar",
            "¿Ya las hizo? Confírmelas para mantener su calendario al día: " + nombre_corto([r.nombre for r in regs]),
            "/mi/",
        )
    for agro, productores in por_agronomo.items():
        n += notificar(
            [agro],
            f"{len(productores)} productor{'es' if len(productores) > 1 else ''} con actividades atrasadas",
            nombre_corto(sorted(str(p) for p in productores)),
            "/agronomo/",
        )
    return n
