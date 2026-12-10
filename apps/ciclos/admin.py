from django.contrib import admin

from .models import CicloCultivo, GastoActividad, Parcela, RegistroActividad


@admin.register(Parcela)
class ParcelaAdmin(admin.ModelAdmin):
    list_display = ["nombre", "productor", "comunidad", "superficie_ha", "activa"]
    list_filter = ["comunidad__zona"]


class RegistroInline(admin.TabularInline):
    model = RegistroActividad
    extra = 0
    fields = ["nombre", "etapa_nombre", "fecha_programada", "fecha_real", "gasto_bs"]
    readonly_fields = ["nombre", "etapa_nombre"]


@admin.register(CicloCultivo)
class CicloAdmin(admin.ModelAdmin):
    list_display = ["cultivo", "productor", "parcela", "fecha_inicio", "estado", "version_plan"]
    list_filter = ["estado", "cultivo"]
    inlines = [RegistroInline]


@admin.register(GastoActividad)
class GastoActividadAdmin(admin.ModelAdmin):
    list_display = ["concepto", "cantidad", "costo_unitario", "registro"]
    search_fields = ["concepto", "registro__nombre"]
