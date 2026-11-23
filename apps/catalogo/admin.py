from django.contrib import admin

from .models import Actividad, Comunidad, Cultivo, Etapa, Variedad, Zona


class ComunidadInline(admin.TabularInline):
    model = Comunidad
    extra = 1


@admin.register(Zona)
class ZonaAdmin(admin.ModelAdmin):
    list_display = ["nombre", "agronomo"]
    inlines = [ComunidadInline]


@admin.register(Comunidad)
class ComunidadAdmin(admin.ModelAdmin):
    list_display = ["nombre", "zona"]
    list_filter = ["zona"]
    search_fields = ["nombre"]


class VariedadInline(admin.TabularInline):
    model = Variedad
    extra = 1


@admin.register(Cultivo)
class CultivoAdmin(admin.ModelAdmin):
    list_display = ["nombre", "tipo_inicio", "estado", "version", "activo"]
    list_filter = ["estado", "activo"]
    readonly_fields = ["version", "publicado_en", "enviado_por", "enviado_en"]
    inlines = [VariedadInline]


class ActividadInline(admin.StackedInline):
    model = Actividad
    extra = 0


@admin.register(Etapa)
class EtapaAdmin(admin.ModelAdmin):
    list_display = ["cultivo", "orden", "nombre"]
    list_filter = ["cultivo"]
    inlines = [ActividadInline]
