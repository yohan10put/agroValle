from django.contrib import admin

from .models import Oferta, Pedido


@admin.register(Oferta)
class OfertaAdmin(admin.ModelAdmin):
    """Moderación: el administrador puede ocultar (desactivar) cualquier oferta."""

    list_display = ["cultivo", "cantidad", "unidad", "precio", "productor", "activa", "creada"]
    list_filter = ["activa", "cultivo", "productor__comunidad__zona"]
    search_fields = ["productor__first_name", "productor__last_name", "productor__username", "detalle"]
    list_editable = ["activa"]


@admin.register(Pedido)
class PedidoAdmin(admin.ModelAdmin):
    """Moderación de pedidos de compra: el administrador puede ocultarlos."""

    list_display = ["cultivo", "titulo", "cantidad", "unidad", "nombre", "zona", "plazo", "activo", "creado"]
    list_filter = ["activo", "cultivo", "plazo", "tipo_comprador"]
    search_fields = ["titulo", "nombre", "zona", "telefono"]
    list_editable = ["activo"]
