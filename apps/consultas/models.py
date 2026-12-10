from django.conf import settings
from django.db import models


class Consulta(models.Model):
    class Estado(models.TextChoices):
        ABIERTA = "abierta", "Esperando respuesta"
        RESPONDIDA = "respondida", "Respondida"
        CERRADA = "cerrada", "Cerrada"

    productor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="consultas")
    agronomo = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="consultas_recibidas",
        help_text="Vacío: la puede tomar cualquier agrónomo.",
    )
    ciclo = models.ForeignKey(
        "ciclos.CicloCultivo", on_delete=models.SET_NULL, null=True, blank=True, related_name="consultas"
    )
    registro = models.ForeignKey(
        "ciclos.RegistroActividad", on_delete=models.SET_NULL, null=True, blank=True, related_name="consultas"
    )
    asunto = models.CharField(max_length=120)
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.ABIERTA)
    creada = models.DateTimeField(auto_now_add=True)
    actualizada = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-actualizada"]

    def __str__(self):
        return self.asunto

    def puede_ver(self, usuario):
        if (usuario.es_admin and usuario.tiene_permiso("consultas")) or usuario.pk == self.productor_id:
            return True
        return usuario.es_agronomo and self.agronomo_id in (None, usuario.pk)

    def es_del_agronomo(self, usuario):
        return (usuario.es_admin and usuario.tiene_permiso("consultas")) or (
            usuario.es_agronomo and self.agronomo_id in (None, usuario.pk)
        )


class Mensaje(models.Model):
    consulta = models.ForeignKey(Consulta, on_delete=models.CASCADE, related_name="mensajes")
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    texto = models.TextField()
    foto = models.ImageField(upload_to="consultas/%Y/%m/", blank=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["creado", "id"]

    def __str__(self):
        return self.texto[:50]


class RespuestaRapida(models.Model):
    """Texto base que el agrónomo inserta en su respuesta con un toque (luego lo edita)."""

    etiqueta = models.CharField(max_length=40)
    emoji = models.CharField(max_length=8, blank=True)
    texto = models.TextField()
    orden = models.PositiveSmallIntegerField(default=0)
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ["orden", "etiqueta"]
        verbose_name = "respuesta rápida"
        verbose_name_plural = "respuestas rápidas"

    def __str__(self):
        return self.etiqueta
