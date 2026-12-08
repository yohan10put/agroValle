from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def rol_requerido(*roles, permiso=None):
    """Permite el acceso solo a los roles indicados.

    Las cuentas del panel pasan siempre, salvo que se indique `permiso`: entonces
    necesitan ese permiso en su rol (ver RolUsuario).
    """

    def decorador(vista):
        @login_required
        @wraps(vista)
        def envoltura(request, *args, **kwargs):
            usuario = request.user
            if usuario.rol in roles and not usuario.is_superuser:
                return vista(request, *args, **kwargs)
            if usuario.es_admin and (permiso is None or usuario.tiene_permiso(permiso)):
                return vista(request, *args, **kwargs)
            raise PermissionDenied

        return envoltura

    return decorador


def requiere_permiso(codigo):
    """Solo cuentas del panel con ese permiso."""
    return rol_requerido(permiso=codigo)


solo_admin = rol_requerido("admin")
solo_agronomo = rol_requerido("agronomo")
solo_productor = rol_requerido("productor")


def puede_ver_productor(usuario, productor):
    if usuario.es_admin or usuario.pk == productor.pk:
        return True
    return usuario.es_agronomo and productor.agronomo_id == usuario.pk
