from django.contrib import admin

from .models import Consulta, Mensaje


class MensajeInline(admin.TabularInline):
    model = Mensaje
    extra = 0


@admin.register(Consulta)
class ConsultaAdmin(admin.ModelAdmin):
    list_display = ["asunto", "productor", "agronomo", "estado", "actualizada"]
    list_filter = ["estado"]
    inlines = [MensajeInline]
