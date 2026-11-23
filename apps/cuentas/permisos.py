from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def rol_requerido(*roles):
    """Permite el acceso solo a los roles indicados. El administrador siempre pasa."""

    def decorador(vista):
        @login_required
        @wraps(vista)
        def envoltura(request, *args, **kwargs):
            usuario = request.user
            if usuario.es_admin or usuario.rol in roles:
                return vista(request, *args, **kwargs)
            raise PermissionDenied

        return envoltura

    return decorador


solo_admin = rol_requerido("admin")
solo_agronomo = rol_requerido("agronomo")
solo_productor = rol_requerido("productor")


def puede_ver_productor(usuario, productor):
    if usuario.es_admin or usuario.pk == productor.pk:
        return True
    return usuario.es_agronomo and productor.agronomo_id == usuario.pk
