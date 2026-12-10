"""Avisos (bandeja interna + push) del mercado.

- Productor verificado → se le avisa que ya puede publicar.
- Nueva oferta → a los compradores con un pedido activo del mismo cultivo y al
  agrónomo del productor.
- Nuevo pedido → a los productores verificados que cultivan o cultivaron ese cultivo.
"""

from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.alertas.servicios import notificar


def productor_verificado(productor):
    return notificar(
        [productor],
        "Su cuenta fue verificada",
        "Ya puede publicar su cosecha en el mercado de AgroValle y recibir mensajes de compradores.",
        url=reverse("productor:ofertas"),
    )


def oferta_publicada(oferta):
    from .models import Pedido

    cultivo = oferta.cultivo
    comunidad = getattr(oferta.productor.comunidad, "nombre", "Vallegrande")
    modelo_usuario = get_user_model()
    compradores = modelo_usuario.objects.filter(
        is_active=True,
        pk__in=Pedido.objects.visibles().filter(cultivo=cultivo).values("comprador_id"),
    ).exclude(pk=oferta.productor_id)
    url = f'{reverse("publico:ofertas")}?tipo=productores&cultivo={cultivo.slug}'
    n = notificar(
        compradores,
        f"Hay {cultivo.nombre.lower()} disponible: {oferta.cantidad_texto}",
        f"{oferta.productor} ({comunidad}) ofrece {oferta.cantidad_texto} a {oferta.precio_texto} por "
        f"{oferta.get_unidad_display()}.",
        url=url,
    )
    agronomo = oferta.productor.agronomo
    if agronomo and agronomo.is_active:
        n += notificar(
            [agronomo],
            f"{oferta.productor} publicó su cosecha de {cultivo.nombre.lower()}",
            f"{oferta.cantidad_texto} a {oferta.precio_texto} por {oferta.get_unidad_display()}.",
            url=reverse("agronomo:productor", args=[oferta.productor_id]),
        )
    return n


def pedido_publicado(pedido):
    cultivo = pedido.cultivo
    modelo_usuario = get_user_model()
    productores = (
        modelo_usuario.objects.filter(rol="productor", verificado=True, is_active=True, ciclos__cultivo=cultivo)
        .exclude(pk=pedido.comprador_id)
        .distinct()
    )
    return notificar(
        productores,
        f"Buscan {cultivo.nombre.lower()}: {pedido.cantidad_texto}",
        f"{pedido.nombre} ({pedido.zona}) · {pedido.get_plazo_display()} · presupuesto {pedido.presupuesto_texto}.",
        url=f'{reverse("publico:ofertas")}?tipo=compradores&cultivo={cultivo.slug}',
    )
