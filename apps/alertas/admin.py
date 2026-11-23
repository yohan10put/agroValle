from django.contrib import admin

from .models import Alerta, Notificacion, SuscripcionPush


@admin.register(Alerta)
class AlertaAdmin(admin.ModelAdmin):
    list_display = ["titulo", "tipo", "autor", "creada", "vigente_hasta", "n_destinatarios"]
    list_filter = ["tipo", "zonas"]


@admin.register(Notificacion)
class NotificacionAdmin(admin.ModelAdmin):
    list_display = ["titulo", "usuario", "creada", "leida", "push"]
    list_filter = ["leida", "push"]
    search_fields = ["titulo", "usuario__username"]


@admin.register(SuscripcionPush)
class SuscripcionAdmin(admin.ModelAdmin):
    list_display = ["usuario", "navegador", "creada"]
