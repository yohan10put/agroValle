from django.http import JsonResponse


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
