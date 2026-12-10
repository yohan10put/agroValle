"""Páginas de error simples: "Error <código>" y una línea con el motivo.

Se usan siempre, también con DEBUG activo (ver PaginaErrorSimpleMiddleware),
en lugar de las páginas técnicas de Django.
"""
import re

from django.apps import apps
from django.core.exceptions import BadRequest, PermissionDenied, SuspiciousOperation
from django.http import Http404, HttpResponse
from django.template.loader import render_to_string

from config.contenido_sitio import SITIO

MOTIVOS = {
    400: "La solicitud no es válida. Revise la dirección o vuelva a intentarlo.",
    403: "No tiene permiso para ver esta página.",
    404: "La página que busca no existe o fue movida.",
    405: "Esta dirección no acepta esa acción. Vuelva a la página anterior e intente de nuevo.",
    500: "Ocurrió un problema en el sistema. Intente de nuevo en unos minutos.",
}

MOTIVO_CSRF = "El formulario venció o se abrió en otra pestaña. Recargue la página e intente de nuevo."
MOTIVO_CARPETA = "Está intentando abrir una carpeta. Solo se pueden abrir archivos con su nombre completo."
MOTIVO_ARCHIVO = "El archivo que busca no existe o fue borrado."

# Textos naturales para los registros más comunes; el resto usa el nombre del modelo.
NO_EXISTE_MODELO = {
    "usuario": "Esta persona no existe o fue borrada.",
}

_NO_COINCIDE = re.compile(r"^No (\w+) matches the given query\.?$")


def _nombre_modelo(nombre_clase):
    for modelo in apps.get_models():
        if modelo.__name__ == nombre_clase:
            return str(modelo._meta.verbose_name)
    return ""


def motivo_de_excepcion(exc):
    """Explica en palabras simples por qué ocurrió el error, según la excepción."""
    texto = str(exc).strip()
    if isinstance(exc, Http404):
        bajo = texto.lower()
        if "índices de directorio" in bajo or "directory indexes" in bajo:
            return MOTIVO_CARPETA
        if bajo.endswith("no existe") or bajo.endswith("does not exist"):
            return MOTIVO_ARCHIVO
        m = _NO_COINCIDE.match(texto)
        if m:
            nombre = _nombre_modelo(m.group(1))
            if nombre:
                return NO_EXISTE_MODELO.get(nombre.lower(), f"Lo que busca ({nombre}) no existe o fue borrado.")
            return MOTIVOS[404]
        # Mensajes escritos en las vistas, p. ej. Http404("Foto no encontrada.").
        if texto and not texto.startswith("{"):
            return texto
        return MOTIVOS[404]
    if isinstance(exc, PermissionDenied):
        return texto or MOTIVOS[403]
    if isinstance(exc, (BadRequest, SuspiciousOperation)):
        return MOTIVOS[400]
    return ""


def respuesta_error(codigo, motivo=""):
    html = render_to_string(
        "error.html",
        {"codigo": codigo, "motivo": motivo or MOTIVOS.get(codigo, ""), "nombre_sitio": SITIO["nombre"]},
    )
    respuesta = HttpResponse(html, status=codigo)
    respuesta._pagina_error_simple = True
    return respuesta


# Vistas que Django usa en producción (config/urls.py) y para fallos de CSRF.
def error_400(request, exception=None):
    return respuesta_error(400, motivo_de_excepcion(exception) if exception else "")


def error_403(request, exception=None):
    return respuesta_error(403, motivo_de_excepcion(exception) if exception else "")


def error_404(request, exception=None):
    return respuesta_error(404, motivo_de_excepcion(exception) if exception else "")


def error_500(request):
    return respuesta_error(500)


def fallo_csrf(request, reason=""):
    return respuesta_error(403, MOTIVO_CSRF)
