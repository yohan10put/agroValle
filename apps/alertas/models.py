from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


def en_una_semana():
    return timezone.localdate() + timedelta(days=7)


class Alerta(models.Model):
    """Aviso masivo (admin) o alerta fitosanitaria por zona (agrónomo)."""

    class Tipo(models.TextChoices):
        HELADA = "helada", "❄️ Helada"
        GRANIZO = "granizo", "🌨️ Granizo / tormenta"
        PLAGA = "plaga", "🐛 Plaga"
        ENFERMEDAD = "enfermedad", "🍂 Enfermedad"
        FERIA = "feria", "🧺 Feria"
        OTRO = "otro", "📢 Aviso"

    tipo = models.CharField(max_length=12, choices=Tipo.choices)
    titulo = models.CharField("título", max_length=120)
    mensaje = models.TextField()
    foto = models.ImageField(upload_to="alertas/%Y/%m/", blank=True)
    zonas = models.ManyToManyField(
        "catalogo.Zona", blank=True, related_name="alertas", help_text="Si no marca ninguna, va a todas las zonas."
    )
    cultivo = models.ForeignKey(
        "catalogo.Cultivo",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        help_text="Opcional: solo a quienes tienen este cultivo en curso.",
    )
    vigente_hasta = models.DateField(default=en_una_semana)
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    creada = models.DateTimeField(auto_now_add=True)
    n_destinatarios = models.PositiveIntegerField(default=0, editable=False)

    class Meta:
        ordering = ["-creada"]

    def __str__(self):
        return self.titulo

    @property
    def vigente(self):
        return self.vigente_hasta >= timezone.localdate()

    def texto_zonas(self):
        nombres = [z.nombre for z in self.zonas.all()]
        return ", ".join(nombres) if nombres else "Todas las zonas"


class Notificacion(models.Model):
    """Bandeja interna. Cada una se envía además como push si el usuario lo activó."""

    class Push(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente"
        ENVIANDO = "enviando", "Enviando"
        ENVIADA = "enviada", "Enviada"
        SIN_SUSCRIPCION = "sin", "Sin suscripción"
        ERROR = "error", "Error"

    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notificaciones")
    titulo = models.CharField(max_length=140)
    texto = models.TextField(blank=True)
    url = models.CharField(max_length=300, blank=True)
    leida = models.BooleanField(default=False)
    creada = models.DateTimeField(auto_now_add=True)
    push = models.CharField(max_length=10, choices=Push.choices, default=Push.PENDIENTE)

    class Meta:
        ordering = ["-creada"]
        verbose_name_plural = "notificaciones"
        indexes = [models.Index(fields=["usuario", "leida"]), models.Index(fields=["push"])]

    def __str__(self):
        return self.titulo


class SuscripcionPush(models.Model):
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="suscripciones")
    endpoint = models.URLField(max_length=600, unique=True)
    p256dh = models.CharField(max_length=200)
    auth = models.CharField(max_length=100)
    navegador = models.CharField(max_length=200, blank=True)
    creada = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "suscripción push"
        verbose_name_plural = "suscripciones push"


class TareaDiaria(models.Model):
    """Evita repetir los recordatorios del día si el proceso se reinicia."""

    nombre = models.CharField(max_length=40)
    fecha = models.DateField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["nombre", "fecha"], name="tarea_unica_por_dia")]
