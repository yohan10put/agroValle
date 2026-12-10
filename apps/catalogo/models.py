from django.conf import settings
from django.db import models, transaction
from django.utils import timezone
from django.utils.text import slugify


class Departamento(models.Model):
    """Primer nivel del territorio (p. ej. Santa Cruz)."""

    nombre = models.CharField(max_length=80, unique=True)

    class Meta:
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class Provincia(models.Model):
    """Provincia de un departamento (p. ej. Vallegrande). Agrupa municipios."""

    nombre = models.CharField(max_length=80)
    departamento = models.ForeignKey(Departamento, on_delete=models.PROTECT, related_name="provincias")

    class Meta:
        ordering = ["departamento__nombre", "nombre"]
        constraints = [
            models.UniqueConstraint(fields=["departamento", "nombre"], name="provincia_unica_por_departamento")
        ]

    def __str__(self):
        return self.nombre


class Zona(models.Model):
    """Municipio: agrupa comunidades y tiene un agrónomo responsable.

    En el código se sigue llamando «zona»; en pantalla se muestra como municipio.
    """

    nombre = models.CharField(max_length=80, unique=True)
    provincia = models.ForeignKey(
        Provincia, on_delete=models.PROTECT, null=True, blank=True, related_name="municipios", verbose_name="provincia"
    )
    agronomo = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="zonas",
        limit_choices_to={"rol": "agronomo"},
        verbose_name="agrónomo responsable",
        help_text="Los productores nuevos de esta zona se asignan a este agrónomo.",
    )
    activa = models.BooleanField(
        db_default=True,
        help_text="Una zona inactiva y sus comunidades no se ofrecen en registros, parcelas ni avisos.",
    )

    class Meta:
        ordering = ["nombre"]
        verbose_name = "municipio"

    def __str__(self):
        return self.nombre


class Comunidad(models.Model):
    nombre = models.CharField(max_length=80)
    zona = models.ForeignKey(Zona, on_delete=models.PROTECT, related_name="comunidades")
    activa = models.BooleanField(
        db_default=True, help_text="Una comunidad inactiva no se ofrece en registros ni parcelas."
    )

    class Meta:
        ordering = ["zona__nombre", "nombre"]
        verbose_name_plural = "comunidades"
        constraints = [models.UniqueConstraint(fields=["zona", "nombre"], name="comunidad_unica_por_zona")]

    def __str__(self):
        return f"{self.nombre} ({self.zona})"

    @classmethod
    def disponibles(cls):
        """Comunidades que se pueden elegir: activas y de una zona activa."""
        return cls.objects.filter(activa=True, zona__activa=True).select_related("zona")


class Cultivo(models.Model):
    """Cultivo con su plan técnico (etapas y actividades).

    Los agrónomos editan el borrador; el administrador lo publica. Al publicar se
    guarda una copia (``plan_publicado``) que es lo que ve el público y lo que se
    copia en cada ciclo que inicia un productor. Así las correcciones posteriores
    no cambian lo que el productor ya está siguiendo sin avisarle.
    """

    class Inicio(models.TextChoices):
        DIRECTA = "directa", "Siembra directa"
        TRASPLANTE = "trasplante", "Trasplante"

    class Estado(models.TextChoices):
        BORRADOR = "borrador", "Borrador"
        REVISION = "revision", "En revisión"
        PUBLICADO = "publicado", "Publicado"

    nombre = models.CharField(max_length=60, unique=True)
    # db_default: la base pone "" aunque quien inserte no conozca el campo (copias con código anterior).
    nombre_cientifico = models.CharField("nombre científico", max_length=120, blank=True, default="", db_default="")
    slug = models.SlugField(max_length=60, unique=True, blank=True)
    tipo_inicio = models.CharField("forma de inicio", max_length=12, choices=Inicio.choices)
    detalle_inicio = models.CharField(
        max_length=120, blank=True, help_text="Ej.: tubérculo-semilla; plantín comprado o almácigo propio."
    )
    descripcion = models.TextField("descripción", blank=True)
    imagen = models.ImageField(upload_to="cultivos/", blank=True)
    rendimiento_ref_kg_ha = models.PositiveIntegerField(
        "rendimiento de referencia (kg/ha)",
        null=True,
        blank=True,
        help_text="Promedio esperado en la zona. Se usa para estimar las cosechas en los reportes.",
    )
    activo = models.BooleanField(default=True)

    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.BORRADOR)
    comentario_revision = models.TextField("comentario del administrador", blank=True)
    enviado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    enviado_en = models.DateTimeField(null=True, blank=True)

    version = models.PositiveIntegerField(default=0, help_text="Número de la última versión publicada.")
    plan_publicado = models.JSONField(default=dict, blank=True, editable=False)
    publicado_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.nombre)
        super().save(*args, **kwargs)

    @property
    def esta_publicado(self):
        return self.version > 0

    @property
    def tiene_cambios_sin_publicar(self):
        return self.estado != self.Estado.PUBLICADO

    def marcar_editado(self):
        """Cualquier cambio en el contenido vuelve el cultivo a borrador."""
        if self.estado != self.Estado.BORRADOR:
            self.estado = self.Estado.BORRADOR
            self.save(update_fields=["estado"])

    def generar_plan(self):
        """Copia serializable del contenido actual (lo que se publica)."""
        etapas = []
        for etapa in self.etapas.prefetch_related("actividades").order_by("orden", "id"):
            etapas.append(
                {
                    "id": etapa.id,
                    "orden": etapa.orden,
                    "nombre": etapa.nombre,
                    "descripcion": etapa.descripcion,
                    "imagen": etapa.imagen.url if etapa.imagen else "",
                    "duracion": etapa.duracion_dias,
                    "margen": etapa.margen_dias or 0,
                    "actividades": [
                        {
                            "id": a.id,
                            "nombre": a.nombre,
                            "descripcion": a.descripcion,
                            "dia": a.dia_relativo,
                            "ventana": a.ventana_dias,
                            "insumos": a.insumos,
                            "dosis": a.dosis,
                            "recomendaciones": a.recomendaciones,
                            "datos_clave": a.datos_clave,
                            "foto": a.foto.url if a.foto else "",
                        }
                        for a in etapa.actividades.order_by("dia_relativo", "orden", "id")
                    ],
                }
            )
        return {
            "cultivo": self.nombre,
            "tipo_inicio": self.tipo_inicio,
            "detalle_inicio": self.detalle_inicio,
            "descripcion": self.descripcion,
            "etapas": etapas,
        }

    @transaction.atomic
    def publicar(self):
        self.version += 1
        plan = self.generar_plan()
        plan["version"] = self.version
        self.plan_publicado = plan
        self.estado = self.Estado.PUBLICADO
        self.comentario_revision = ""
        self.publicado_en = timezone.now()
        self.save()

    def duracion_dias(self):
        dias = [a["dia"] for e in self.plan_publicado.get("etapas", []) for a in e["actividades"]]
        return max(dias) if dias else 0


class Variedad(models.Model):
    cultivo = models.ForeignKey(Cultivo, on_delete=models.CASCADE, related_name="variedades")
    nombre = models.CharField(max_length=80)
    descripcion = models.CharField("descripción", max_length=200, blank=True)

    class Meta:
        ordering = ["cultivo__nombre", "nombre"]
        verbose_name_plural = "variedades"
        constraints = [models.UniqueConstraint(fields=["cultivo", "nombre"], name="variedad_unica_por_cultivo")]

    def __str__(self):
        return self.nombre


class Etapa(models.Model):
    cultivo = models.ForeignKey(Cultivo, on_delete=models.CASCADE, related_name="etapas")
    orden = models.PositiveSmallIntegerField(default=1)
    nombre = models.CharField(max_length=80)
    descripcion = models.TextField("descripción", blank=True)
    imagen = models.ImageField(upload_to="etapas/", blank=True)
    # Vacíos en etapas anteriores a este dato; el formulario los pide al crear o editar.
    duracion_dias = models.PositiveSmallIntegerField(
        "duración (días)", null=True, blank=True, help_text="Cuántos días dura la etapa en condiciones normales."
    )
    margen_dias = models.PositiveSmallIntegerField(
        "días extra si se atrasa",
        null=True,
        blank=True,
        help_text="Cuántos días más puede durar si la helada, la sequía, plagas u otros factores retrasan el "
                  "desarrollo.",
    )

    class Meta:
        ordering = ["cultivo", "orden", "id"]

    def __str__(self):
        return f"{self.orden}. {self.nombre}"


class Actividad(models.Model):
    etapa = models.ForeignKey(Etapa, on_delete=models.CASCADE, related_name="actividades")
    orden = models.PositiveSmallIntegerField(default=1)
    nombre = models.CharField(max_length=120)
    descripcion = models.TextField("descripción", blank=True)
    dia_relativo = models.IntegerField(
        "día", help_text="Días contados desde la siembra o trasplante (día 0). Puede ser negativo (preparación)."
    )
    ventana_dias = models.PositiveSmallIntegerField(
        "tolerancia (días)", default=3, help_text="Días de margen antes de marcarla como atrasada."
    )
    insumos = models.CharField(max_length=200, blank=True)
    dosis = models.CharField(max_length=200, blank=True)
    recomendaciones = models.TextField(blank=True)
    datos_clave = models.TextField(
        "datos clave",
        blank=True,
        help_text="Lo importante de saber para esta tarea, un dato por línea. Lo ve el productor al hacerla.",
    )
    foto = models.ImageField(upload_to="actividades/", blank=True)

    class Meta:
        ordering = ["etapa", "dia_relativo", "orden", "id"]
        verbose_name_plural = "actividades"

    def __str__(self):
        return f"Día {self.dia_relativo}: {self.nombre}"
