"""Textos del sitio: los del archivo config/contenido_sitio.py más los que el
administrador cambió desde la web (modelo TextoEditable)."""

import copy

from django.core.cache import cache

from config.contenido_sitio import SITIO

CLAVE_CACHE = "sitio:textos-editados"


def _editados():
    from .models import TextoEditable

    datos = cache.get(CLAVE_CACHE)
    if datos is None:
        datos = dict(TextoEditable.objects.values_list("clave", "valor"))
        cache.set(CLAVE_CACHE, datos, 600)
    return datos


def limpiar_cache():
    cache.delete(CLAVE_CACHE)


def valor_por_defecto(clave):
    destino = SITIO
    for parte in clave.split("."):
        destino = destino[parte]
    return destino


def sitio_actual():
    """Copia de SITIO con los textos editados aplicados."""
    sitio = copy.deepcopy(SITIO)
    for clave, valor in _editados().items():
        partes = clave.split(".")
        destino = sitio
        for parte in partes[:-1]:
            destino = destino[parte]
        destino[partes[-1]] = valor
    return sitio
