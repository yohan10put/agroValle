from django.http import JsonResponse

from .errores import MOTIVOS, motivo_de_excepcion, respuesta_error


class PaginaErrorSimpleMiddleware:
    """Muestra siempre una página de error simple: "Error <código>" y el motivo.

    Con DEBUG activo Django mostraría sus páginas técnicas (lista de URLs,
    traza del error); aquí se reemplazan por templates/error.html también en
    desarrollo. El detalle técnico de los errores 500 sigue saliendo en la consola.

    Solo se reemplazan páginas que el navegador abre (piden HTML); las respuestas
    a fetch/HTMX y las JSON quedan igual.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        respuesta = self.get_response(request)
        if respuesta.status_code not in MOTIVOS or getattr(respuesta, "_pagina_error_simple", False):
            return respuesta
        if not respuesta.get("Content-Type", "").startswith("text/html"):
            return respuesta
        if "text/html" not in request.headers.get("Accept", "") or request.headers.get("HX-Request"):
            return respuesta
        return respuesta_error(respuesta.status_code, getattr(request, "_motivo_error", ""))

    def process_exception(self, request, exception):
        request._motivo_error = motivo_de_excepcion(exception)
        return None


class RedireccionSinConexionMiddleware:
    """Para envíos hechos por app.js (cabecera X-Sin-Conexion).

    En vez de una redirección 302 (que fetch seguiría, consumiendo el mensaje de
    "Actividad confirmada"), responde {"redirigir": url} y el navegador abre esa
    página normalmente, donde sí se ve el mensaje.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        respuesta = self.get_response(request)
        if request.headers.get("X-Sin-Conexion") == "1" and respuesta.status_code in (301, 302, 303):
            return JsonResponse({"redirigir": respuesta["Location"]})
        return respuesta
