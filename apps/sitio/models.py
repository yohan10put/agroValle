from django.conf import settings
from django.db import models


class TextoEditable(models.Model):
    """Texto de la portada cambiado por el administrador desde la web.

    Los textos por defecto están en config/contenido_sitio.py. Si existe una fila
    aquí, reemplaza al de ese archivo; "Restaurar" borra las filas.
    """

    class Clave(models.TextChoices):
        TITULO = "portada.titulo", "Título de la portada"
        SUBTITULO = "portada.subtitulo", "Subtítulo de la portada"
        MISION = "mision", "Misión"
        VISION = "vision", "Visión"

    clave = models.CharField(max_length=40, choices=Clave.choices, unique=True)
    valor = models.TextField()
    actualizado_en = models.DateTimeField(auto_now=True)
    actualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "texto editable"
        verbose_name_plural = "textos editables"

    def __str__(self):
        return self.get_clave_display()
