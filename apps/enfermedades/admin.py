from django.contrib import admin

from .models import AnalisisImagen, Enfermedad, ImagenEnfermedad


class ImagenEnfermedadInline(admin.TabularInline):
    model = ImagenEnfermedad
    extra = 1
    fields = ("imagen", "descripcion")


@admin.register(Enfermedad)
class EnfermedadAdmin(admin.ModelAdmin):
    list_display = ("nombre", "cultivo", "tipo", "parte_afectada", "gravedad", "activa", "actualizada")
    list_filter = ("cultivo", "tipo", "parte_afectada", "gravedad", "activa")
    search_fields = ("nombre", "nombre_cientifico", "descripcion", "como_afecta", "como_combatir")
    prepopulated_fields = {"slug": ("nombre",)}
    inlines = [ImagenEnfermedadInline]


@admin.register(AnalisisImagen)
class AnalisisImagenAdmin(admin.ModelAdmin):
    list_display = ("id", "usuario", "cultivo", "enfermedad_principal", "confianza_pct", "estado_salud", "creado")
    list_filter = ("cultivo", "estado_salud")
    readonly_fields = ("detalles_imagen", "resultados", "creado")
