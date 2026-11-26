from django.contrib import admin

from .models import TextoEditable
from .textos import limpiar_cache


@admin.register(TextoEditable)
class TextoEditableAdmin(admin.ModelAdmin):
    list_display = ["clave", "actualizado_en", "actualizado_por"]
    readonly_fields = ["actualizado_en", "actualizado_por"]

    def save_model(self, request, obj, form, change):
        obj.actualizado_por = request.user
        super().save_model(request, obj, form, change)
        limpiar_cache()

    def delete_model(self, request, obj):
        super().delete_model(request, obj)
        limpiar_cache()
