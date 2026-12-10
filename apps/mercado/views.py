from django.contrib import messages
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.catalogo.models import Comunidad, Cultivo
from apps.cuentas.models import Usuario
from apps.cuentas.permisos import requiere_permiso, rol_requerido, solo_productor
from config.contenido_sitio import SITIO

from . import avisos
from .forms import OfertaForm, PedidoForm
from .models import Oferta, Pedido

solo_comprador = rol_requerido("comprador")
TIPOS = ("productores", "compradores")


def _puede_publicar(usuario):
    return usuario.is_authenticated and usuario.es_productor and usuario.verificado


def _es_comprador(usuario):
    return usuario.is_authenticated and usuario.rol == "comprador"


def _filtrar(ofertas, pedidos, cultivo, texto, zona):
    if cultivo:
        ofertas = ofertas.filter(cultivo__slug=cultivo)
        pedidos = pedidos.filter(cultivo__slug=cultivo)
    if texto:
        ofertas = ofertas.filter(
            Q(cultivo__nombre__icontains=texto)
            | Q(detalle__icontains=texto)
            | Q(productor__first_name__icontains=texto)
            | Q(productor__last_name__icontains=texto)
            | Q(productor__comunidad__nombre__icontains=texto)
            | Q(comunidad__nombre__icontains=texto)
            | Q(comunidad__zona__nombre__icontains=texto)
        )
        pedidos = pedidos.filter(
            Q(cultivo__nombre__icontains=texto)
            | Q(titulo__icontains=texto)
            | Q(nombre__icontains=texto)
            | Q(zona__icontains=texto)
            | Q(municipio__nombre__icontains=texto)
        )
    if zona:
        ofertas = ofertas.filter(
            Q(comunidad__nombre__iexact=zona)
            | Q(comunidad__zona__nombre__iexact=zona)
            | Q(comunidad__isnull=True, productor__comunidad__nombre__iexact=zona)
        )
        pedidos = pedidos.filter(
            Q(zona__iexact=zona) | Q(comunidad__nombre__iexact=zona) | Q(municipio__nombre__iexact=zona)
        )
    return ofertas, pedidos


def ofertas(request):
    """Mercado público (sin iniciar sesión): productores venden / compradores buscan."""
    tipo = request.GET.get("tipo", "productores")
    if tipo not in TIPOS:
        tipo = "productores"
    cultivo = request.GET.get("cultivo", "")
    texto = request.GET.get("q", "").strip()[:60]
    zona = request.GET.get("zona", "")

    ofertas_qs, pedidos_qs = _filtrar(Oferta.objects.visibles(), Pedido.objects.visibles(), cultivo, texto, zona)
    usuario = request.user
    zonas = sorted(
        set(SITIO["mercado"]["zonas"])
        | set(Comunidad.disponibles().values_list("nombre", flat=True))
        | set(Comunidad.disponibles().values_list("zona__nombre", flat=True))
    )

    return render(
        request,
        "publico/ofertas.html",
        {
            "tipo": tipo,
            "ofertas": ofertas_qs[:120] if tipo == "productores" else [],
            "pedidos": pedidos_qs[:120] if tipo == "compradores" else [],
            "n_ofertas": ofertas_qs.count(),
            "n_pedidos": pedidos_qs.count(),
            "cultivos": Cultivo.objects.filter(activo=True, version__gt=0),
            "cultivo_elegido": cultivo,
            "texto": texto,
            "zona": zona,
            "zonas": zonas,
            "hay_filtros": bool(cultivo or texto or zona),
            "oferta_form": OfertaForm(usuario=usuario) if _puede_publicar(usuario) else None,
            "pedido_form": PedidoForm(usuario=usuario) if _es_comprador(usuario) else None,
            # «Ver como el público» desde el panel: sin la barra de arriba, se vuelve con «Volver».
            "vista_panel": request.GET.get("vista") == "panel"
            and usuario.is_authenticated
            and usuario.tiene_permiso("mercado"),
        },
    )


# --- Productores: sus ofertas -----------------------------------------------------


@solo_productor
def mis_ofertas(request):
    return render(
        request,
        "mercado/mis_ofertas.html",
        {"ofertas": request.user.ofertas.select_related("cultivo"), "puede_publicar": _puede_publicar(request.user)},
    )


@solo_productor
def nueva(request):
    if not request.user.verificado:
        messages.info(
            request,
            "Su cuenta todavía no está verificada. Cuando la universidad la verifique podrá publicar su cosecha.",
        )
        return redirect("productor:ofertas")
    form = OfertaForm(request.POST or None, usuario=request.user)
    if request.method == "POST" and form.is_valid():
        oferta = form.save(commit=False)
        oferta.productor = request.user
        oferta.save()
        avisos.oferta_publicada(oferta)
        messages.success(request, f"Su oferta de {oferta.cultivo.nombre.lower()} ya está publicada.")
        return redirect("productor:ofertas")
    return render(request, "form.html", {"form": form, "titulo": "Publicar mi cosecha", "volver": "productor:ofertas"})


@solo_productor
@require_POST
def retirar(request, pk):
    oferta = get_object_or_404(Oferta, pk=pk, productor=request.user)
    oferta.activa = not oferta.activa
    oferta.save(update_fields=["activa"])
    messages.success(request, "Oferta publicada de nuevo." if oferta.activa else "Oferta retirada; ya no se muestra.")
    return redirect("productor:ofertas")


# --- Compradores: sus pedidos de compra ---------------------------------------------


@solo_comprador
def mis_pedidos(request):
    return render(request, "mercado/mis_pedidos.html", {"pedidos": request.user.pedidos.select_related("cultivo")})


@solo_comprador
def pedido_nuevo(request):
    form = PedidoForm(request.POST or None, usuario=request.user)
    if request.method == "POST" and form.is_valid():
        pedido = form.save(commit=False)
        pedido.comprador = request.user
        pedido.save()
        avisos.pedido_publicado(pedido)
        messages.success(request, f"Su pedido de {pedido.cultivo.nombre.lower()} ya está publicado.")
        return redirect("mercado:mis_pedidos")
    return render(
        request, "form.html", {"form": form, "titulo": "Publicar pedido de compra", "volver": "mercado:mis_pedidos"}
    )


@solo_comprador
@require_POST
def pedido_retirar(request, pk):
    pedido = get_object_or_404(Pedido, pk=pk, comprador=request.user)
    pedido.activo = not pedido.activo
    pedido.save(update_fields=["activo"])
    messages.success(request, "Pedido publicado de nuevo." if pedido.activo else "Pedido retirado; ya no se muestra.")
    return redirect("mercado:mis_pedidos")


# --- Administrador: moderación del mercado y compradores ------------------------------


@requiere_permiso("mercado")
def panel_mercado(request):
    """Todas las ofertas y pedidos (también los ocultos) para moderarlos."""
    tipo = request.GET.get("tipo", "productores")
    if tipo not in TIPOS:
        tipo = "productores"
    ofertas_qs = Oferta.objects.select_related(
        "cultivo", "productor", "productor__comunidad", "comunidad__zona__provincia__departamento"
    )
    pedidos_qs = Pedido.objects.select_related("cultivo", "comprador")
    return render(
        request,
        "panel/mercado.html",
        {
            "tipo": tipo,
            "ofertas": ofertas_qs[:300] if tipo == "productores" else [],
            "pedidos": pedidos_qs[:300] if tipo == "compradores" else [],
            "n_ofertas": ofertas_qs.count(),
            "n_pedidos": pedidos_qs.count(),
            "n_ofertas_visibles": Oferta.objects.visibles().count(),
            "n_pedidos_visibles": Pedido.objects.visibles().count(),
            "n_compradores": Usuario.objects.filter(rol=Usuario.Rol.COMPRADOR, is_active=True).count(),
        },
    )


@requiere_permiso("mercado")
@require_POST
def panel_mercado_estado(request, tipo, pk):
    """Ocultar o volver a mostrar una oferta o un pedido."""
    if tipo == "oferta":
        obj = get_object_or_404(Oferta, pk=pk)
        obj.activa = not obj.activa
        obj.save(update_fields=["activa"])
        visible = obj.activa
        destino = "productores"
    else:
        obj = get_object_or_404(Pedido, pk=pk)
        obj.activo = not obj.activo
        obj.save(update_fields=["activo"])
        visible = obj.activo
        destino = "compradores"
    messages.success(request, "Publicación visible de nuevo." if visible else "Publicación oculta del mercado.")
    return redirect(f'{reverse("panel:mercado")}?tipo={destino}')


@requiere_permiso("roles")
def panel_compradores(request):
    from django.db.models import Prefetch

    compradores = list(
        Usuario.objects.filter(rol=Usuario.Rol.COMPRADOR)
        .annotate(n_pedidos=Count("pedidos", filter=Q(pedidos__activo=True)))
        .prefetch_related(
            Prefetch(
                "pedidos",
                queryset=Pedido.objects.filter(activo=True).select_related("cultivo").order_by("-pk"),
                to_attr="pedidos_activos",
            )
        )
        .order_by("-is_active", "first_name")[:300]
    )
    return render(
        request,
        "panel/compradores.html",
        {"compradores": compradores, "n_activos": sum(1 for c in compradores if c.is_active)},
    )


@requiere_permiso("roles")
@require_POST
def panel_comprador_estado(request, pk):
    c = get_object_or_404(Usuario, pk=pk, rol=Usuario.Rol.COMPRADOR)
    c.is_active = not c.is_active
    c.save(update_fields=["is_active"])
    messages.success(request, f"Cuenta de {c} {'activada' if c.is_active else 'desactivada'}.")
    return redirect("panel:compradores")
