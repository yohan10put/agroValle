from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Usuario


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    list_display = ["username", "first_name", "last_name", "rol", "comunidad", "verificado", "is_active"]
    list_filter = ["rol", "verificado", "is_active", "comunidad__zona"]
    fieldsets = UserAdmin.fieldsets + (
        ("AgroValle", {"fields": ["rol", "telefono", "comunidad", "verificado", "agronomo"]}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (("AgroValle", {"fields": ["rol", "first_name", "last_name"]}),)
