import os
from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles import finders
from django.db import models
from django.templatetags.static import static
from django.utils.text import slugify

EXTENSIONES_IMG = {".webp", ".jpg", ".jpeg", ".png"}


def ruta_imagen_principal(instance, filename):
    slug = instance.slug or slugify(instance.nombre) or "sin-nombre"
    return f"enfermedades/{slug}/{Path(filename).name}"


def ruta_imagen_galeria(instance, filename):
    slug = instance.enfermedad.slug or "sin-nombre"
    return f"enfermedades/{slug}/{Path(filename).name}"


class EnfermedadQuerySet(models.QuerySet):
    def visibles(self):
        return self.filter(activa=True, cultivo__activo=True).select_related("cultivo")


class Enfermedad(models.Model):
    """Guía de enfermedades y problemas fitosanitarios por cultivo."""

    class Tipo(models.TextChoices):
        HONGO = "hongo", "Hongo / Oomiceto"
        BACTERIA = "bacteria", "Bacteria"
        VIRUS = "virus", "Virus"
        PLAGA = "plaga", "Plaga / Nematodo"
        OTRO = "otro", "Trastorno / Otro"

    class Gravedad(models.TextChoices):
        ALTA = "alta", "Alta"
        MEDIA = "media", "Media"
        BAJA = "baja", "Baja"

    class Parte(models.TextChoices):
        HOJA = "hoja", "Hojas / Follaje"
        TALLO = "tallo", "Tallo / Cuello"
        FRUTO = "fruto", "Fruto / Mazorca"
        RAIZ = "raiz", "Raíz / Tubérculo"
        GENERAL = "general", "Toda la planta"

    cultivo = models.ForeignKey("catalogo.Cultivo", on_delete=models.PROTECT, related_name="enfermedades")
    nombre = models.CharField(max_length=100)
    slug = models.SlugField(max_length=120, unique=True, blank=True)
    nombre_cientifico = models.CharField("agente causal / nombre científico", max_length=120, blank=True)
    tipo = models.CharField(max_length=12, choices=Tipo.choices, default=Tipo.HONGO)
    gravedad = models.CharField(max_length=10, choices=Gravedad.choices, default=Gravedad.MEDIA)
    parte_afectada = models.CharField(
        "parte afectada", max_length=12, choices=Parte.choices, default=Parte.HOJA
    )
    imagen = models.ImageField(
        upload_to=ruta_imagen_principal,
        blank=True,
        help_text="Foto de referencia (hoja, tallo, fruto o raíz afectada).",
    )
    descripcion = models.TextField(
        "descripción y síntomas",
        help_text="Qué es y cómo identificarla en campo (hojas, tallos, frutos o raíces).",
    )
    como_afecta = models.TextField(
        "cómo afecta al cultivo",
        help_text="Daños que produce, pérdidas en rendimiento y clima que la favorece.",
    )
    como_combatir = models.TextField(
        "cómo combatirla",
        help_text="Prevención, manejo cultural y control recomendado.",
    )
    perfil_visual = models.JSONField(default=dict, blank=True, editable=False)
    activa = models.BooleanField(default=True)
    creada = models.DateTimeField(auto_now_add=True)
    actualizada = models.DateTimeField(auto_now=True)

    objects = EnfermedadQuerySet.as_manager()

    class Meta:
        ordering = ["cultivo__nombre", "nombre"]
        verbose_name = "enfermedad"
        verbose_name_plural = "enfermedades"
        constraints = [
            models.UniqueConstraint(fields=["cultivo", "nombre"], name="enfermedad_unica_por_cultivo"),
        ]

    def __str__(self):
        return f"{self.nombre} ({self.cultivo})"

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(f"{self.nombre}-{self.cultivo.nombre}")[:110] or "enfermedad"
            candidato = base
            n = 2
            while Enfermedad.objects.exclude(pk=self.pk).filter(slug=candidato).exists():
                sufijo = f"-{n}"
                candidato = f"{base[:120 - len(sufijo)]}{sufijo}"
                n += 1
            self.slug = candidato
        super().save(*args, **kwargs)

    def carpeta_static(self):
        return Path(settings.BASE_DIR) / "static" / "img" / "enfermedades" / (self.slug or "")

    def _fotos_carpeta_static(self):
        """Lista todas las imágenes guardadas en static/img/enfermedades/<slug>/."""
        if not self.slug:
            return []
        carpeta = self.carpeta_static()
        if not carpeta.is_dir():
            return []
        archivos = sorted(
            (p for p in carpeta.iterdir() if p.is_file() and p.suffix.lower() in EXTENSIONES_IMG),
            key=lambda p: p.name.lower(),
        )
        return [
            {
                "origen": "carpeta",
                "ref": p.name,
                "etiqueta": p.stem.replace("-", " ").replace("_", " "),
                "url": static(f"img/enfermedades/{self.slug}/{p.name}"),
                "ruta": str(p),
                "obj": None,
            }
            for p in archivos
        ]

    @property
    def imagen_url(self):
        """Foto principal: subida, galería de BD, primera de su carpeta o archivo base."""
        if self.imagen:
            return self.imagen.url
        extra = self.imagenes.first()
        if extra and extra.imagen:
            return extra.imagen.url
        de_carpeta = self._fotos_carpeta_static()
        if de_carpeta:
            return de_carpeta[0]["url"]
        if self.slug:
            for ext in ("webp", "jpg", "jpeg", "png", "svg"):
                ruta = f"img/enfermedades/{self.slug}.{ext}"
                if finders.find(ruta):
                    return static(ruta)
        return ""

    def referencias_visuales(self):
        """Todas las imágenes de esta enfermedad (subidas + carpeta static/img/enfermedades/<slug>/)."""
        refs = []
        if self.imagen:
            try:
                refs.append({
                    "origen": "principal",
                    "ref": "principal",
                    "etiqueta": "Foto principal",
                    "url": self.imagen.url,
                    "ruta": self.imagen.path,
                    "obj": None,
                })
            except Exception:
                pass
        for img in self.imagenes.all():
            if img.imagen:
                try:
                    refs.append({
                        "origen": "galeria",
                        "ref": str(img.pk),
                        "etiqueta": img.descripcion or "Foto subida",
                        "url": img.imagen.url,
                        "ruta": img.imagen.path,
                        "obj": img,
                    })
                except Exception:
                    pass
        refs.extend(self._fotos_carpeta_static())
        if not self._fotos_carpeta_static() and self.slug:
            for ext in ("webp", "jpg", "jpeg", "png"):
                ruta = f"img/enfermedades/{self.slug}.{ext}"
                abs_ruta = finders.find(ruta)
                if abs_ruta:
                    refs.append({
                        "origen": "base",
                        "ref": f"{self.slug}.{ext}",
                        "etiqueta": "Referencia del catálogo",
                        "url": static(ruta),
                        "ruta": abs_ruta,
                        "obj": None,
                    })
                    break
        return refs

    @property
    def gravedad_clase(self):
        return {"alta": "rojo", "media": "ambar", "baja": "gris"}.get(self.gravedad, "gris")


class ImagenEnfermedad(models.Model):
    """Fotos adicionales de referencia cargadas por agrónomos en la carpeta de la enfermedad."""

    enfermedad = models.ForeignKey(Enfermedad, on_delete=models.CASCADE, related_name="imagenes")
    imagen = models.ImageField(upload_to=ruta_imagen_galeria)
    descripcion = models.CharField("nota de la foto (opcional)", max_length=120, blank=True)
    firma = models.JSONField(default=dict, blank=True, editable=False)
    creada = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        verbose_name = "imagen de enfermedad"
        verbose_name_plural = "imágenes de enfermedades"

    def __str__(self):
        return f"Foto de {self.enfermedad.nombre}"


class AnalisisImagen(models.Model):
    """Diagnóstico por comparación de imagen subida por el productor."""

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="analisis_plantas"
    )
    cultivo = models.ForeignKey(
        "catalogo.Cultivo", on_delete=models.SET_NULL, null=True, blank=True, related_name="analisis_plantas"
    )
    parte_afectada = models.CharField(
        "parte de la planta en la foto", max_length=12, choices=Enfermedad.Parte.choices, blank=True
    )
    nota = models.CharField("qué nota en la planta (opcional)", max_length=200, blank=True)
    foto = models.ImageField(upload_to="diagnosticos/%Y/%m/")
    enfermedad_principal = models.ForeignKey(
        Enfermedad, on_delete=models.SET_NULL, null=True, blank=True, related_name="analisis"
    )
    confianza_pct = models.PositiveSmallIntegerField(default=0)
    estado_salud = models.CharField(max_length=20, default="enferma")
    resumen = models.TextField(blank=True)
    detalles_imagen = models.JSONField(default=dict, blank=True)
    resultados = models.JSONField(default=list, blank=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado"]
        verbose_name = "análisis de imagen"
        verbose_name_plural = "análisis de imágenes"

    def __str__(self):
        destino = self.enfermedad_principal.nombre if self.enfermedad_principal else "Sin coincidencia"
        return f"Análisis #{self.pk}: {destino} ({self.confianza_pct}%)"


class ConfiguracionIA(models.Model):
    """Configuración opcional de Gemini Vision editable por el administrador."""

    clave_gemini = models.CharField("clave Gemini (GEMINI_API_KEY)", max_length=200, blank=True)
    actualizada = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "configuración de IA"
        verbose_name_plural = "configuración de IA"

    @classmethod
    def clave_activa(cls):
        env = os.environ.get("GEMINI_API_KEY", "").strip()
        if env:
            return env
        obj = cls.objects.order_by("id").first()
        return obj.clave_gemini.strip() if obj and obj.clave_gemini else ""
