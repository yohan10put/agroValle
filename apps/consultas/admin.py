from django.contrib import admin

from .models import Consulta, Mensaje, RespuestaRapida


class MensajeInline(admin.TabularInline):
    model = Mensaje
    extra = 0


@admin.register(Consulta)
class ConsultaAdmin(admin.ModelAdmin):
    list_display = ["asunto", "productor", "agronomo", "estado", "actualizada"]
    list_filter = ["estado"]
    inlines = [MensajeInline]


@admin.register(RespuestaRapida)
class RespuestaRapidaAdmin(admin.ModelAdmin):
    list_display = ["etiqueta", "emoji", "orden", "activa"]
    list_editable = ["orden", "activa"]
