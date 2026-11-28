from django.contrib import admin

from .models import Alerta, Notificacion, PlantillaAlerta, SuscripcionPush, TipoAlerta


@admin.register(Alerta)
class AlertaAdmin(admin.ModelAdmin):
    list_display = ["titulo", "tipo", "urgencia", "autor", "creada", "vigente_hasta", "n_destinatarios"]
    list_filter = ["tipo", "urgencia", "zonas", "cultivos"]
    filter_horizontal = ["zonas", "cultivos"]


@admin.register(PlantillaAlerta)
class PlantillaAlertaAdmin(admin.ModelAdmin):
    list_display = ["nombre", "tipo", "urgencia", "dias_vigencia", "orden", "activa"]
    list_editable = ["orden", "activa"]
    filter_horizontal = ["zonas", "cultivos"]


@admin.register(Notificacion)
class NotificacionAdmin(admin.ModelAdmin):
    list_display = ["titulo", "usuario", "creada", "leida", "push"]
    list_filter = ["leida", "push"]
    search_fields = ["titulo", "usuario__username"]


@admin.register(SuscripcionPush)
class SuscripcionAdmin(admin.ModelAdmin):
    list_display = ["usuario", "navegador", "creada"]


@admin.register(TipoAlerta)
class TipoAlertaAdmin(admin.ModelAdmin):
    list_display = ["emoji", "nombre", "slug", "orden"]
    prepopulated_fields = {"slug": ["nombre"]}
