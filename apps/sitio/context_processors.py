from .textos import sitio_actual


def contenido(request):
    """Pone los textos del sitio a disposición de todas las plantillas como `sitio`."""
    return {"sitio": sitio_actual()}
