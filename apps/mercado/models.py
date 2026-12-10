from decimal import Decimal

from django.conf import settings
from django.db import models


class OfertaQuerySet(models.QuerySet):
    def visibles(self):
        """Ofertas que ve el público: activas y de productores verificados y activos."""
        return self.filter(activa=True, productor__verificado=True, productor__is_active=True).select_related(
            "cultivo", "productor", "productor__comunidad",
            "comunidad__zona__provincia__departamento", "productor__comunidad__zona__provincia__departamento",
        )


class Oferta(models.Model):
    """Cosecha que un productor verificado ofrece. La universidad solo conecta
    a productor y comprador (WhatsApp); no hay pagos ni entregas."""

    class Unidad(models.TextChoices):
        QUINTAL = "quintal", "quintal"
        ARROBA = "arroba", "arroba"
        KG = "kg", "kg"
        CAJA = "caja", "caja"
        RED = "red", "red"

    PLURALES = {"quintal": "quintales", "arroba": "arrobas", "kg": "kg", "caja": "cajas", "red": "redes"}

    productor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ofertas",
        limit_choices_to={"rol": "productor"},
    )
    cultivo = models.ForeignKey("catalogo.Cultivo", on_delete=models.PROTECT, related_name="ofertas")
    cantidad = models.DecimalField(max_digits=9, decimal_places=1)
    unidad = models.CharField(max_length=10, choices=Unidad.choices, default=Unidad.QUINTAL)
    precio = models.DecimalField(
        "precio referencial (Bs por unidad)",
        max_digits=9,
        decimal_places=2,
        help_text="Se puede conversar con el comprador.",
    )
    comunidad = models.ForeignKey(
        "catalogo.Comunidad", on_delete=models.PROTECT, null=True, blank=True, related_name="ofertas",
        verbose_name="dónde está la cosecha",
    )
    detalle = models.CharField(
        "detalle (opcional)", max_length=140, blank=True, help_text="Variedad, calidad o desde cuándo está disponible."
    )
    activa = models.BooleanField(default=True)
    creada = models.DateTimeField(auto_now_add=True)

    objects = OfertaQuerySet.as_manager()

    class Meta:
        ordering = ["-creada"]
        verbose_name = "oferta"
        verbose_name_plural = "ofertas"

    def __str__(self):
        return f"{self.cultivo} · {self.cantidad_texto} · {self.productor}"

    @staticmethod
    def _numero(valor):
        valor = Decimal(valor)
        return f"{valor:.0f}" if valor == valor.to_integral() else f"{valor:.1f}".replace(".", ",")

    @property
    def cantidad_texto(self):
        unidad = self.unidad if self.cantidad == 1 else self.PLURALES.get(self.unidad, self.unidad)
        return f"{self._numero(self.cantidad)} {unidad}"

    @property
    def precio_texto(self):
        return f"Bs {self._numero(self.precio)}"

    @property
    def celular(self):
        return self.productor.telefono or self.productor.username

    @property
    def lugar(self):
        """Comunidad de la cosecha (o, en ofertas antiguas, la del productor)."""
        return self.comunidad or self.productor.comunidad

    @property
    def lugar_partes(self):
        from apps.catalogo.lugares import partes_lugar

        return partes_lugar(comunidad=self.lugar)

    @property
    def mensaje_whatsapp(self):
        comunidad = getattr(self.lugar, "nombre", "")
        return (
            f"Hola, vi en AgroValle su oferta de {self.cultivo.nombre.lower()} ({self.cantidad_texto}"
            + (f", {comunidad}" if comunidad else "")
            + "). ¿Sigue disponible?"
        )

    @property
    def whatsapp(self):
        """Enlace de WhatsApp al celular del productor con un mensaje listo."""
        from urllib.parse import quote

        return f"https://wa.me/591{self.celular}?text={quote(self.mensaje_whatsapp)}"


class PedidoQuerySet(models.QuerySet):
    def visibles(self):
        return self.filter(activo=True, comprador__is_active=True).select_related(
            "cultivo", "comprador", "municipio__provincia__departamento", "comunidad__zona__provincia__departamento"
        )


class Pedido(models.Model):
    """Pedido de compra: un mayorista, acopiador o comerciante busca un producto.
    Los productores le ofrecen su cosecha por WhatsApp; no hay pagos en el sistema."""

    class TipoComprador(models.TextChoices):
        MAYORISTA = "mayorista", "Mayorista"
        ACOPIADOR = "acopiador", "Acopiador"
        MINORISTA = "minorista", "Comerciante minorista"
        MERCADO = "mercado", "Mercado o restaurante"
        OTRO = "otro", "Otro"

    class Logistica(models.TextChoices):
        FINCA = "finca", "Retira en finca"
        CARRETERA = "carretera", "Retira en carretera"
        VALLEGRANDE = "vallegrande", "Entrega en Vallegrande"
        CONVENIR = "convenir", "A convenir"

    class Plazo(models.TextChoices):
        URGENTE = "urgente", "Urgente"
        SEMANA = "semana", "Esta semana"
        MES = "mes", "Este mes"
        SEMANAL = "semanal", "Compra semanal fija"

    comprador = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="pedidos")
    cultivo = models.ForeignKey("catalogo.Cultivo", on_delete=models.PROTECT, related_name="pedidos")
    titulo = models.CharField("qué busca", max_length=100, help_text="Ej.: Papa Desirée de primera, calibre grande.")
    cantidad = models.DecimalField(max_digits=9, decimal_places=1)
    unidad = models.CharField(max_length=10, choices=Oferta.Unidad.choices, default=Oferta.Unidad.QUINTAL)
    presupuesto = models.DecimalField(
        "presupuesto (Bs por unidad)", max_digits=9, decimal_places=2, null=True, blank=True,
        help_text="Déjelo vacío si es a convenir.",
    )
    nombre = models.CharField("nombre o empresa", max_length=80)
    zona = models.CharField("zona o comunidad", max_length=60)  # texto del lugar (búsquedas y pedidos antiguos)
    municipio = models.ForeignKey(
        "catalogo.Zona", on_delete=models.PROTECT, null=True, blank=True, related_name="pedidos",
        verbose_name="municipio donde lo quiere",
    )
    comunidad = models.ForeignKey(
        "catalogo.Comunidad", on_delete=models.PROTECT, null=True, blank=True, related_name="pedidos",
        verbose_name="comunidad donde lo quiere", help_text="Vacía = cualquier comunidad del municipio.",
    )
    tipo_comprador = models.CharField(
        "tipo de comprador", max_length=12, choices=TipoComprador.choices, default=TipoComprador.MAYORISTA
    )
    logistica = models.CharField(max_length=12, choices=Logistica.choices, default=Logistica.CONVENIR)
    plazo = models.CharField(max_length=10, choices=Plazo.choices, default=Plazo.SEMANA)
    telefono = models.CharField("celular (WhatsApp)", max_length=20)
    activo = models.BooleanField(default=True)
    creado = models.DateTimeField(auto_now_add=True)

    objects = PedidoQuerySet.as_manager()

    class Meta:
        ordering = ["-creado"]
        verbose_name = "pedido de compra"
        verbose_name_plural = "pedidos de compra"

    def __str__(self):
        return f"{self.nombre} busca {self.cultivo} · {self.cantidad_texto}"

    @property
    def cantidad_texto(self):
        unidad = self.unidad if self.cantidad == 1 else Oferta.PLURALES.get(self.unidad, self.unidad)
        return f"{Oferta._numero(self.cantidad)} {unidad}"

    @property
    def lugar_partes(self):
        from apps.catalogo.lugares import partes_lugar

        if self.comunidad_id or self.municipio_id:
            return partes_lugar(comunidad=self.comunidad, municipio=self.municipio)
        return (self.zona, "")

    @property
    def presupuesto_texto(self):
        if self.presupuesto is None:
            return "A convenir"
        return f"Bs {Oferta._numero(self.presupuesto)} / {self.get_unidad_display()}"

    @property
    def mensaje_whatsapp(self):
        return (
            f"Hola {self.nombre}, vi en AgroValle que busca {self.cultivo.nombre.lower()} "
            f"({self.cantidad_texto}, {self.zona}). Tengo cosecha para ofrecerle. ¿Conversamos?"
        )

    @property
    def whatsapp(self):
        """WhatsApp del comprador con un mensaje del productor listo para enviar."""
        from urllib.parse import quote

        return f"https://wa.me/591{self.telefono}?text={quote(self.mensaje_whatsapp)}"
