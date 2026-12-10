from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


def en_una_semana():
    return timezone.localdate() + timedelta(days=7)


# Tipos que trae el sistema: (slug, nombre, emoji). Se cargan en la migración y se pueden ampliar desde el aviso.
TIPOS_BASE = [
    ("helada", "Helada", "❄️"),
    ("granizo", "Granizo", "🌨️"),
    ("tormenta", "Tormenta", "⛈️"),
    ("plaga", "Plaga", "🐛"),
    ("enfermedad", "Enfermedad", "🍂"),
    ("sequia", "Sequía", "☀️"),
    ("riego", "Riego", "💧"),
    ("precios", "Precios", "💲"),
    ("acopio", "Acopio", "📦"),
    ("feria", "Feria", "🧺"),
    ("otro", "Aviso general", "📢"),
]


class TipoAlerta(models.Model):
    """Tipo de alerta con su ícono (emoji). Los de base vienen del sistema; los demás los crea el usuario."""

    nombre = models.CharField(max_length=40, unique=True)
    emoji = models.CharField(max_length=16, default="📌")
    slug = models.SlugField(max_length=40, unique=True)
    orden = models.PositiveSmallIntegerField(default=100)

    class Meta:
        ordering = ["orden", "nombre"]
        verbose_name = "tipo de alerta"
        verbose_name_plural = "tipos de alerta"

    def __str__(self):
        return f"{self.emoji} {self.nombre}"

    @classmethod
    def etiqueta(cls, slug):
        """"emoji nombre" de un tipo (o el texto tal cual si ya no existe)."""
        t = cls.objects.filter(slug=slug).first()
        return str(t) if t else str(slug).replace("-", " ").capitalize()


class Alerta(models.Model):
    """Aviso masivo (admin) o alerta fitosanitaria por zona (agrónomo)."""

    class Tipo:
        """Slugs de los tipos base (los tipos viven en TipoAlerta)."""

        HELADA = "helada"
        GRANIZO = "granizo"
        TORMENTA = "tormenta"
        PLAGA = "plaga"
        ENFERMEDAD = "enfermedad"
        SEQUIA = "sequia"
        RIEGO = "riego"
        PRECIOS = "precios"
        ACOPIO = "acopio"
        FERIA = "feria"
        OTRO = "otro"

    class Urgencia(models.TextChoices):
        ALTA = "alta", "Alta / Urgente"
        PREVENTIVA = "preventiva", "Preventiva"
        INFORMATIVA = "informativa", "Informativa"

    tipo = models.CharField(max_length=40, help_text="Slug de un TipoAlerta.")
    urgencia = models.CharField(
        max_length=12, choices=Urgencia.choices, default=Urgencia.PREVENTIVA, db_default=Urgencia.PREVENTIVA
    )
    titulo = models.CharField("título", max_length=120)
    mensaje = models.TextField()
    foto = models.ImageField(upload_to="alertas/%Y/%m/", blank=True)
    zonas = models.ManyToManyField(
        "catalogo.Zona", blank=True, related_name="alertas", help_text="Si no marca ninguna, va a todas las zonas."
    )
    cultivos = models.ManyToManyField(
        "catalogo.Cultivo",
        blank=True,
        related_name="alertas",
        help_text="Si no marca ninguno, va a todos los cultivos. Si marca varios, llega a quien tenga cualquiera en "
                  "curso.",
    )
    vigente_hasta = models.DateField(default=en_una_semana)
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    creada = models.DateTimeField(auto_now_add=True)
    n_destinatarios = models.PositiveIntegerField(default=0, editable=False)

    class Meta:
        ordering = ["-creada"]

    def __str__(self):
        return self.titulo

    def get_tipo_display(self):
        return TipoAlerta.etiqueta(self.tipo)

    @property
    def tipo_info(self):
        """(emoji, nombre) del tipo, para mostrarlos por separado."""
        if not hasattr(self, "_tipo_info"):
            t = TipoAlerta.objects.filter(slug=self.tipo).first()
            self._tipo_info = (t.emoji, t.nombre) if t else ("📢", str(self.tipo).replace("-", " ").capitalize())
        return self._tipo_info

    @property
    def tipo_emoji(self):
        return self.tipo_info[0]

    @property
    def tipo_nombre(self):
        return self.tipo_info[1]

    @property
    def dias_restantes(self):
        return (self.vigente_hasta - timezone.localdate()).days

    @property
    def dias_vigencia(self):
        """Días totales entre el envío y el vencimiento (mínimo 1)."""
        return max((self.vigente_hasta - timezone.localdate(self.creada)).days, 1)

    @property
    def porcentaje_restante(self):
        """Qué parte de la vigencia queda (0–100), para la barra."""
        return max(0, min(100, round(100 * max(self.dias_restantes, 0) / self.dias_vigencia)))

    @property
    def vigente(self):
        return self.vigente_hasta >= timezone.localdate()

    def texto_zonas(self):
        nombres = [z.nombre for z in self.zonas.all()]
        return ", ".join(nombres) if nombres else "Todas las zonas"

    def texto_cultivos(self):
        nombres = [c.nombre for c in self.cultivos.all()]
        return ", ".join(nombres) if nombres else "Todos los cultivos"

    @property
    def es_urgente(self):
        return self.urgencia == self.Urgencia.ALTA


class PlantillaAlerta(models.Model):
    """Plantilla rápida del aviso masivo: precarga tipo, urgencia, textos, vigencia y destinatarios."""

    nombre = models.CharField(max_length=40)
    emoji = models.CharField(max_length=8, blank=True)
    tipo = models.CharField(max_length=40)
    urgencia = models.CharField(max_length=12, choices=Alerta.Urgencia.choices, default=Alerta.Urgencia.PREVENTIVA)
    titulo = models.CharField("título", max_length=70)
    mensaje = models.TextField(max_length=320)
    dias_vigencia = models.PositiveSmallIntegerField("días de vigencia", default=7)
    zonas = models.ManyToManyField("catalogo.Zona", blank=True, related_name="+", help_text="Vacío: todas las zonas.")
    cultivos = models.ManyToManyField(
        "catalogo.Cultivo", blank=True, related_name="+", help_text="Vacío: todos los cultivos."
    )
    orden = models.PositiveSmallIntegerField(default=0)
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ["orden", "nombre"]
        verbose_name = "plantilla de alerta"
        verbose_name_plural = "plantillas de alerta"

    def __str__(self):
        return self.nombre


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
