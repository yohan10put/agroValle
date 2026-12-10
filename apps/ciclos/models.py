from datetime import timedelta

from django.conf import settings
from django.db import models, transaction
from django.utils import timezone

from .gastos import TIPOS as TIPOS_GASTO


def hoy():
    return timezone.localdate()


class Parcela(models.Model):
    productor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="parcelas")
    nombre = models.CharField(max_length=80, help_text="Un nombre para reconocerla. Ej.: «La de abajo».")
    comunidad = models.ForeignKey("catalogo.Comunidad", on_delete=models.PROTECT, related_name="parcelas")
    superficie_ha = models.DecimalField("superficie (ha)", max_digits=8, decimal_places=2)
    referencia = models.CharField("referencia de ubicación", max_length=200, blank=True)
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]

    def __str__(self):
        return f"{self.nombre} ({self.superficie_ha} ha)"


class CicloCultivo(models.Model):
    class Estado(models.TextChoices):
        ACTIVO = "activo", "En curso"
        COSECHADO = "cosechado", "Cosechado"
        CANCELADO = "cancelado", "Cancelado"

    productor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ciclos")
    cultivo = models.ForeignKey("catalogo.Cultivo", on_delete=models.PROTECT, related_name="ciclos")
    variedad = models.ForeignKey("catalogo.Variedad", on_delete=models.SET_NULL, null=True, blank=True)
    parcela = models.ForeignKey(Parcela, on_delete=models.PROTECT, related_name="ciclos")
    superficie_ha = models.DecimalField("superficie sembrada (ha)", max_digits=8, decimal_places=2)
    fecha_inicio = models.DateField("fecha de siembra / trasplante")
    origen_plantin = models.CharField(
        "origen del plantín",
        max_length=12,
        blank=True,
        choices=[("comprado", "Plantín comprado"), ("almacigo", "Almácigo propio")],
    )

    # Copia del plan publicado al momento de iniciar: no cambia si el agrónomo corrige.
    plan = models.JSONField(default=dict, editable=False)
    version_plan = models.PositiveIntegerField(default=0)

    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.ACTIVO)
    fecha_cosecha = models.DateField(null=True, blank=True)
    rendimiento_kg = models.DecimalField("cosecha total (kg)", max_digits=12, decimal_places=2, null=True, blank=True)
    nota_cierre = models.TextField(blank=True)
    # Venta (opcional, después de cosechar): lo que pesó al vender y a cuánto.
    vendido_kg = models.DecimalField("cantidad vendida (kg)", max_digits=12, decimal_places=2, null=True, blank=True)
    precio_venta_kg = models.DecimalField(
        "precio de venta (Bs por kg)", max_digits=10, decimal_places=2, null=True, blank=True
    )
    fecha_venta = models.DateField("fecha de venta", null=True, blank=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-fecha_inicio", "-id"]
        verbose_name = "ciclo de cultivo"
        verbose_name_plural = "ciclos de cultivo"

    def __str__(self):
        return f"{self.cultivo} – {self.parcela.nombre} ({self.fecha_inicio:%d/%m/%Y})"

    # --- Plan y calendario -------------------------------------------------

    @transaction.atomic
    def generar_calendario(self):
        """Crea un registro por cada actividad del plan copiado."""
        registros = []
        for etapa in self.plan.get("etapas", []):
            for i, act in enumerate(etapa["actividades"]):
                registros.append(
                    RegistroActividad(
                        ciclo=self,
                        actividad_id=act["id"],
                        etapa_orden=etapa["orden"],
                        etapa_nombre=etapa["nombre"],
                        orden=i,
                        nombre=act["nombre"],
                        dia_relativo=act["dia"],
                        ventana_dias=act["ventana"],
                        fecha_programada=self.fecha_inicio + timedelta(days=act["dia"]),
                    )
                )
        RegistroActividad.objects.bulk_create(registros)
        self.recalcular_fechas()

    def recalcular_fechas(self):
        """Recalcula las fechas pendientes a partir de lo confirmado.

        Se recorren las actividades en orden de día. Cada vez que una actividad se
        confirmó *tarde*, la fecha real pasa a ser el nuevo punto de referencia y
        las siguientes se corren desde ahí, respetando los días entre actividades.
        Confirmar antes de tiempo no adelanta el resto del calendario.
        """
        ref_fecha, ref_dia = self.fecha_inicio, 0
        cambiados = []
        for reg in self.registros.order_by("dia_relativo", "etapa_orden", "orden", "id"):
            prevista = ref_fecha + timedelta(days=reg.dia_relativo - ref_dia)
            if reg.fecha_real:
                if reg.fecha_real > prevista:
                    ref_fecha, ref_dia = reg.fecha_real, reg.dia_relativo
            elif reg.fecha_programada != prevista:
                reg.fecha_programada = prevista
                cambiados.append(reg)
        if cambiados:
            RegistroActividad.objects.bulk_update(cambiados, ["fecha_programada"])
        return len(cambiados)

    @property
    def hay_plan_nuevo(self):
        return self.estado == self.Estado.ACTIVO and self.cultivo.version > self.version_plan

    @transaction.atomic
    def actualizar_plan(self):
        """Aplica la última versión publicada solo a las actividades pendientes.

        Lo ya confirmado por el productor se conserva tal cual.
        """
        nuevo = self.cultivo.plan_publicado
        confirmadas = set(self.registros.filter(fecha_real__isnull=False).values_list("actividad_id", flat=True))
        self.registros.filter(fecha_real__isnull=True).delete()
        self.plan = nuevo
        self.version_plan = self.cultivo.version
        self.save(update_fields=["plan", "version_plan"])
        nuevos = []
        for etapa in nuevo.get("etapas", []):
            for i, act in enumerate(etapa["actividades"]):
                if act["id"] in confirmadas:
                    continue
                nuevos.append(
                    RegistroActividad(
                        ciclo=self,
                        actividad_id=act["id"],
                        etapa_orden=etapa["orden"],
                        etapa_nombre=etapa["nombre"],
                        orden=i,
                        nombre=act["nombre"],
                        dia_relativo=act["dia"],
                        ventana_dias=act["ventana"],
                        fecha_programada=self.fecha_inicio + timedelta(days=act["dia"]),
                    )
                )
        RegistroActividad.objects.bulk_create(nuevos)
        self.recalcular_fechas()

    def actividad_plan(self, actividad_id):
        for etapa in self.plan.get("etapas", []):
            for act in etapa["actividades"]:
                if act["id"] == actividad_id:
                    return act
        return None

    # --- Resumen -----------------------------------------------------------

    def pendientes(self):
        return self.registros.filter(fecha_real__isnull=True).order_by("fecha_programada", "id")

    def atrasadas(self, fecha=None):
        fecha = fecha or hoy()
        return [r for r in self.pendientes() if r.esta_atrasada(fecha)]

    def proxima(self):
        return self.pendientes().first()

    def avance(self):
        total = self.registros.count()
        if not total:
            return 0
        hechas = self.registros.filter(fecha_real__isnull=False).count()
        return round(100 * hechas / total)

    def gasto_total(self):
        return self.gastos.aggregate(t=models.Sum("monto"))["t"] or 0

    def etapas_plan(self):
        """[(orden, nombre)] de las etapas del plan copiado."""
        return [(e["orden"], e["nombre"]) for e in self.plan.get("etapas", [])]

    def cuentas(self):
        """Gasto, costo por kilo, precio sugerido y ganancia (ver gastos.cuentas_del_ciclo)."""
        from .gastos import cuentas_del_ciclo

        return cuentas_del_ciclo(self.gasto_total(), self.rendimiento_kg, self.vendido_kg, self.precio_venta_kg)

    def fecha_cosecha_estimada(self, registros=None):
        """Primera actividad de cosecha del calendario (o la última actividad)."""
        regs = list(registros if registros is not None else self.registros.all())
        if not regs:
            return None

        def fecha(r):
            return r.fecha_real or r.fecha_programada

        de_cosecha = [
            r for r in regs
            if "cosecha" in r.etapa_nombre.lower() and not r.etapa_nombre.lower().startswith("pos")
        ]
        con_nombre = [r for r in de_cosecha if "cosecha" in r.nombre.lower()]
        candidatos = con_nombre or de_cosecha
        if candidatos:
            return min(fecha(r) for r in candidatos)
        return max(fecha(r) for r in regs)

    def kg_estimados(self):
        ref = self.cultivo.rendimiento_ref_kg_ha
        return float(self.superficie_ha) * ref if ref else None

    def etapa_actual(self):
        prox = self.proxima()
        return prox.etapa_nombre if prox else "Terminado"

    def tiempos_etapas(self):
        """Fechas de cada etapa según la duración que puso el agrónomo (plan del ciclo).

        Las etapas van una tras otra: la primera empieza en su primera actividad (o el
        día de siembra) y cada siguiente empieza cuando termina la anterior. Devuelve
        {orden: {"inicio", "fin", "limite", "duracion", "margen"}}; las etapas sin
        duración (planes publicados antes de este dato) no aparecen.
        """
        tiempos, cursor = {}, None
        for etapa in sorted(self.plan.get("etapas", []), key=lambda e: e["orden"]):
            dias = [a["dia"] for a in etapa.get("actividades", [])]
            duracion = etapa.get("duracion")
            inicio_rel = cursor if cursor is not None else (min(dias) if dias else (0 if not tiempos else None))
            if not duracion or inicio_rel is None:
                cursor = None
                continue
            margen = etapa.get("margen") or 0
            inicio = self.fecha_inicio + timedelta(days=inicio_rel)
            fin = inicio + timedelta(days=duracion - 1)
            tiempos[etapa["orden"]] = {
                "inicio": inicio, "fin": fin, "limite": fin + timedelta(days=margen),
                "duracion": duracion, "margen": margen,
            }
            cursor = inicio_rel + duracion
        return tiempos

    @staticmethod
    def estado_etapa(tiempo, fecha, terminada):
        """Cómo va una etapa hoy: a tiempo, usando los días extra o pasada del margen."""
        if terminada:
            return {"clave": "terminada", "texto": "Etapa terminada"}
        if fecha < tiempo["inicio"]:
            faltan = (tiempo["inicio"] - fecha).days
            return {"clave": "proxima", "texto": f"Empieza en {faltan} día{'s' if faltan != 1 else ''}"}
        if fecha <= tiempo["fin"]:
            dia = (fecha - tiempo["inicio"]).days + 1
            return {"clave": "en_curso", "texto": f"Día {dia} de {tiempo['duracion']}"}
        if fecha <= tiempo["limite"]:
            extra = (fecha - tiempo["fin"]).days
            return {"clave": "tiempo_extra", "texto": f"Tiempo extra: día {extra} de {tiempo['margen']}"}
        pasado = (fecha - tiempo["limite"]).days
        return {
            "clave": "fuera_margen",
            "texto": f"Pasó {pasado} día{'s' if pasado != 1 else ''} del margen: consulte a su agrónomo",
        }


class RegistroActividad(models.Model):
    """Una actividad del calendario de un ciclo y lo que el productor hizo."""

    ciclo = models.ForeignKey(CicloCultivo, on_delete=models.CASCADE, related_name="registros")
    actividad_id = models.PositiveIntegerField(help_text="Id de la actividad en el plan copiado.")
    etapa_orden = models.PositiveSmallIntegerField()
    etapa_nombre = models.CharField(max_length=80)
    orden = models.PositiveSmallIntegerField(default=0)
    nombre = models.CharField(max_length=120)
    dia_relativo = models.IntegerField()
    ventana_dias = models.PositiveSmallIntegerField(default=3)
    fecha_programada = models.DateField()

    fecha_real = models.DateField(null=True, blank=True)
    observacion = models.TextField("observaciones", blank=True)
    gasto_bs = models.DecimalField("gasto (Bs)", max_digits=10, decimal_places=2, null=True, blank=True)
    foto = models.ImageField(upload_to="registros/%Y/%m/", blank=True)
    confirmado_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["dia_relativo", "etapa_orden", "orden", "id"]
        verbose_name = "registro de actividad"
        verbose_name_plural = "registros de actividades"

    def __str__(self):
        return f"{self.nombre} ({self.fecha_programada:%d/%m/%Y})"

    @property
    def confirmada(self):
        return self.fecha_real is not None

    def fecha_limite(self):
        return self.fecha_programada + timedelta(days=self.ventana_dias)

    def esta_atrasada(self, fecha=None):
        fecha = fecha or hoy()
        return not self.confirmada and fecha > self.fecha_limite()

    def dias_atraso(self, fecha=None):
        fecha = fecha or hoy()
        return max(0, (fecha - self.fecha_programada).days)

    def estado(self, fecha=None):
        fecha = fecha or hoy()
        if self.confirmada:
            return "hecha"
        if self.esta_atrasada(fecha):
            return "atrasada"
        if self.fecha_programada <= fecha:
            return "toca"
        return "pendiente"


class GastoActividad(models.Model):
    """Un gasto del ciclo con su motivo: «Peones · 3 × 80 Bs».

    Va a una etapa; si se anotó al confirmar una tarea, también queda ligado a ella.
    """

    TIPOS = TIPOS_GASTO

    ciclo = models.ForeignKey(CicloCultivo, on_delete=models.CASCADE, related_name="gastos")
    registro = models.ForeignKey(
        RegistroActividad, on_delete=models.CASCADE, related_name="gastos", null=True, blank=True
    )
    etapa_orden = models.PositiveSmallIntegerField(default=0)
    etapa_nombre = models.CharField("etapa", max_length=80, blank=True)
    tipo = models.CharField(max_length=12, choices=TIPOS, default="otro")
    concepto = models.CharField("¿en qué gastó?", max_length=80)
    cantidad = models.DecimalField(max_digits=8, decimal_places=2, default=1)
    costo_unitario = models.DecimalField("costo por unidad (Bs)", max_digits=10, decimal_places=2)
    monto = models.DecimalField("total (Bs)", max_digits=12, decimal_places=2, default=0, editable=False)
    fecha = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["etapa_orden", "fecha", "id"]
        verbose_name = "gasto"
        verbose_name_plural = "gastos"

    def __str__(self):
        return f"{self.concepto}: {self.monto} Bs"

    @property
    def total(self):
        return self.cantidad * self.costo_unitario

    def save(self, *args, **kwargs):
        self.monto = self.total
        super().save(*args, **kwargs)
