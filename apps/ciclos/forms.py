import re
from datetime import timedelta
from decimal import Decimal, InvalidOperation
from itertools import zip_longest

from django import forms

from apps.catalogo.models import Comunidad, Cultivo, Variedad

from .models import CicloCultivo, GastoActividad, Parcela, RegistroActividad, hoy

NUMERO = re.compile(r"\d+(\.\d+)?")  # solo cifras y un punto decimal (sin letras, «e» ni signos)

FECHA = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")


class ParcelaForm(forms.ModelForm):
    class Meta:
        model = Parcela
        fields = ["nombre", "comunidad", "superficie_ha", "referencia"]
        widgets = {"superficie_ha": forms.NumberInput(attrs={"step": "0.01", "inputmode": "decimal"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Solo comunidades activas; si la parcela ya está en una desactivada, se conserva como opción.
        qs = Comunidad.disponibles()
        if self.instance.pk and self.instance.comunidad_id:
            qs = qs | Comunidad.objects.filter(pk=self.instance.comunidad_id)
        self.fields["comunidad"].queryset = qs.distinct()


class EmpezarCicloForm(forms.ModelForm):
    class Meta:
        model = CicloCultivo
        fields = ["parcela", "variedad", "superficie_ha", "fecha_inicio", "origen_plantin"]
        widgets = {
            "fecha_inicio": FECHA,
            "superficie_ha": forms.NumberInput(attrs={"step": "0.01", "inputmode": "decimal"}),
        }

    def __init__(self, *args, productor, cultivo: Cultivo, **kwargs):
        super().__init__(*args, **kwargs)
        self.cultivo = cultivo
        self.fields["parcela"].queryset = Parcela.objects.filter(productor=productor, activa=True)
        self.fields["parcela"].empty_label = None
        self.fields["variedad"].queryset = Variedad.objects.filter(cultivo=cultivo)
        self.fields["variedad"].empty_label = "No sé / otra"
        self.fields["fecha_inicio"].initial = hoy()
        # Límites también en el calendario del navegador, para avisar antes de enviar.
        self.fields["fecha_inicio"].widget.attrs.update(
            min=(hoy() - timedelta(days=365)).isoformat(), max=(hoy() + timedelta(days=60)).isoformat()
        )
        if cultivo.tipo_inicio == Cultivo.Inicio.TRASPLANTE:
            self.fields["fecha_inicio"].label = "Fecha de trasplante"
            self.fields["origen_plantin"].required = True
        else:
            self.fields["fecha_inicio"].label = "Fecha de siembra"
            del self.fields["origen_plantin"]

    def clean(self):
        datos = super().clean()
        parcela, sup = datos.get("parcela"), datos.get("superficie_ha")
        if parcela and sup and sup > parcela.superficie_ha:
            self.add_error("superficie_ha", f"La parcela tiene {parcela.superficie_ha} ha.")
        fecha = datos.get("fecha_inicio")
        if fecha and (fecha - hoy()).days > 60:
            self.add_error("fecha_inicio", "La fecha no puede estar a más de 60 días en el futuro.")
        elif fecha and (hoy() - fecha).days > 365:
            self.add_error("fecha_inicio", "La fecha es de hace más de un año. Revise el año que escribió.")
        return datos


def leer_gastos(datos):
    """Lee las filas de gastos enviadas (gasto_concepto[], gasto_cantidad[], gasto_costo[]).

    Devuelve (filas, errores). Cada fila es (concepto, cantidad, costo por unidad).
    Las filas vacías se ignoran.
    """
    filas, errores = [], []
    columnas = zip_longest(
        datos.getlist("gasto_concepto"), datos.getlist("gasto_cantidad"), datos.getlist("gasto_costo"), fillvalue=""
    )
    for n, (concepto, cantidad, costo) in enumerate(columnas, start=1):
        concepto, cantidad, costo = concepto.strip(), cantidad.strip().replace(",", "."), costo.strip().replace(",", ".")
        if not concepto and not costo:
            continue
        if not concepto:
            errores.append(f"Gasto {n}: escriba en qué gastó.")
            continue
        try:
            if not NUMERO.fullmatch(cantidad or "1") or not NUMERO.fullmatch(costo):
                raise InvalidOperation
            cant = Decimal(cantidad or "1")
            cos = Decimal(costo)
        except InvalidOperation:
            errores.append(f"Gasto {n} ({concepto}): la cantidad y el costo deben ser números.")
            continue
        if not (0 < cant < 1_000_000) or not (0 <= cos < 10_000_000):
            errores.append(f"Gasto {n} ({concepto}): revise la cantidad y el costo.")
            continue
        filas.append((concepto[:80], cant.quantize(Decimal("0.01")), cos.quantize(Decimal("0.01"))))
    return filas, errores


class ConfirmarActividadForm(forms.ModelForm):
    """Confirmar una actividad. Los gastos van aparte, fila por fila (ver leer_gastos)."""

    class Meta:
        model = RegistroActividad
        fields = ["fecha_real", "observacion", "foto"]
        labels = {"fecha_real": "¿Qué día la hizo?"}
        widgets = {
            "fecha_real": FECHA,
            "observacion": forms.Textarea(attrs={"rows": 2, "placeholder": "¿Cómo le fue? ¿Algo raro en el cultivo?"}),
            "foto": forms.ClearableFileInput(attrs={"accept": "image/*", "capture": "environment"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["fecha_real"].required = True
        if not self.instance.fecha_real:
            self.initial["fecha_real"] = hoy()
        self.gastos = []

    def filas_gastos(self):
        """Filas para mostrar en el formulario: lo enviado, lo guardado o el gasto antiguo."""
        if self.is_bound:
            return [{"concepto": c, "cantidad": a, "costo": b} for c, a, b in leer_gastos(self.data)[0]]
        if self.instance.pk:
            filas = [
                {"concepto": g.concepto, "cantidad": g.cantidad, "costo": g.costo_unitario}
                for g in self.instance.gastos.all()
            ]
            if not filas and self.instance.gasto_bs:
                filas = [{"concepto": "Gasto", "cantidad": 1, "costo": self.instance.gasto_bs}]
            return filas
        return []

    def clean_fecha_real(self):
        fecha = self.cleaned_data["fecha_real"]
        if fecha > hoy():
            raise forms.ValidationError("No puede confirmar una fecha futura.")
        if fecha < self.instance.ciclo.fecha_inicio - timedelta(days=60):
            raise forms.ValidationError("La fecha es muy anterior al inicio del ciclo.")
        return fecha

    def clean(self):
        datos = super().clean()
        self.gastos, errores = leer_gastos(self.data)
        for e in errores:
            self.add_error(None, e)
        return datos

    def guardar_gastos(self, registro):
        """Reemplaza los gastos de la tarea y deja su total en gasto_bs."""
        from .gastos import tipo_de_concepto

        registro.gastos.all().delete()
        GastoActividad.objects.bulk_create(
            [
                GastoActividad(
                    ciclo_id=registro.ciclo_id, registro=registro, etapa_orden=registro.etapa_orden,
                    etapa_nombre=registro.etapa_nombre, tipo=tipo_de_concepto(c), concepto=c, cantidad=a,
                    costo_unitario=b, monto=a * b, fecha=registro.fecha_real,
                )
                for c, a, b in self.gastos
            ]
        )
        total = sum((a * b for _, a, b in self.gastos), Decimal("0"))
        registro.gasto_bs = total if self.gastos else None
        registro.save(update_fields=["gasto_bs"])


class CosechaForm(forms.ModelForm):
    class Meta:
        model = CicloCultivo
        fields = ["fecha_cosecha", "rendimiento_kg", "nota_cierre"]
        labels = {"nota_cierre": "Comentario (calidad, problemas, precio esperado)"}
        widgets = {
            "fecha_cosecha": FECHA,
            "rendimiento_kg": forms.NumberInput(attrs={"inputmode": "decimal"}),
            "nota_cierre": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["fecha_cosecha"].required = True
        self.fields["rendimiento_kg"].required = True
        # El ciclo trae fecha_cosecha=None: setdefault no la reemplazaría.
        if not self.initial.get("fecha_cosecha"):
            self.initial["fecha_cosecha"] = hoy()
        self.fields["fecha_cosecha"].widget.attrs.update(max=hoy().isoformat())
        if self.instance.fecha_inicio:
            self.fields["fecha_cosecha"].widget.attrs.update(min=self.instance.fecha_inicio.isoformat())

    def clean_fecha_cosecha(self):
        fecha = self.cleaned_data["fecha_cosecha"]
        if fecha > hoy():
            raise forms.ValidationError("No puede registrar una cosecha en una fecha futura.")
        if self.instance.fecha_inicio and fecha < self.instance.fecha_inicio:
            raise forms.ValidationError(
                f"La cosecha no puede ser antes del inicio del ciclo ({self.instance.fecha_inicio:%d/%m/%Y})."
            )
        return fecha


class GastoForm(forms.ModelForm):
    """Un gasto suelto de una etapa (semilla comprada antes, un flete…)."""

    etapa = forms.TypedChoiceField(label="Etapa", coerce=int)

    class Meta:
        model = GastoActividad
        fields = ["tipo", "concepto", "cantidad", "costo_unitario", "fecha"]
        labels = {"tipo": "Tipo de gasto", "concepto": "¿En qué gastó?", "costo_unitario": "Costo por unidad (Bs)", "fecha": "¿Cuándo?"}
        widgets = {
            "fecha": FECHA,
            "concepto": forms.TextInput(attrs={"placeholder": "Ej.: Peones para el surcado", "autocomplete": "off"}),
            "cantidad": forms.NumberInput(attrs={"step": "0.01", "min": "0.01", "inputmode": "decimal"}),
            "costo_unitario": forms.NumberInput(attrs={"step": "0.01", "min": "0", "inputmode": "decimal"}),
        }

    def __init__(self, *args, ciclo, etapa_inicial=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.ciclo = ciclo
        self.etapas = dict(ciclo.etapas_plan())
        self.fields["etapa"].choices = list(self.etapas.items())
        if etapa_inicial in self.etapas:
            self.fields["etapa"].initial = etapa_inicial
        self.fields["fecha"].required = True
        self.initial.setdefault("fecha", hoy())
        self.initial.setdefault("cantidad", 1)
        self.order_fields(["etapa", "tipo", "concepto", "cantidad", "costo_unitario", "fecha"])

    def clean_cantidad(self):
        v = self.cleaned_data["cantidad"]
        if v <= 0:
            raise forms.ValidationError("La cantidad debe ser mayor a cero.")
        return v

    def clean_costo_unitario(self):
        v = self.cleaned_data["costo_unitario"]
        if v < 0:
            raise forms.ValidationError("El costo no puede ser negativo.")
        return v

    def clean_fecha(self):
        fecha = self.cleaned_data["fecha"]
        if fecha > hoy():
            raise forms.ValidationError("No puede anotar un gasto en una fecha futura.")
        return fecha

    def save(self, commit=True):
        g = super().save(commit=False)
        g.ciclo = self.ciclo
        g.etapa_orden = self.cleaned_data["etapa"]
        g.etapa_nombre = self.etapas[g.etapa_orden]
        if commit:
            g.save()
        return g


class VentaForm(forms.ModelForm):
    """Lo que pesó al vender y a cuánto vendió (después de la cosecha)."""

    class Meta:
        model = CicloCultivo
        fields = ["vendido_kg", "precio_venta_kg", "fecha_venta"]
        labels = {
            "vendido_kg": "¿Cuánto pesó lo que vendió? (kg)",
            "precio_venta_kg": "¿A cuánto vendió el kilo? (Bs)",
            "fecha_venta": "¿Cuándo vendió?",
        }
        help_texts = {"vendido_kg": "1 arroba = 11,5 kg · 1 quintal = 46 kg."}
        widgets = {
            "fecha_venta": FECHA,
            "vendido_kg": forms.NumberInput(attrs={"step": "0.01", "min": "0.01", "inputmode": "decimal"}),
            "precio_venta_kg": forms.NumberInput(attrs={"step": "0.01", "min": "0.01", "inputmode": "decimal"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            campo.required = True
        if not self.initial.get("fecha_venta"):
            self.initial["fecha_venta"] = hoy()
        if not self.initial.get("vendido_kg") and self.instance.rendimiento_kg:
            self.initial["vendido_kg"] = self.instance.rendimiento_kg

    def clean_vendido_kg(self):
        v = self.cleaned_data["vendido_kg"]
        if v <= 0:
            raise forms.ValidationError("Escriba cuántos kilos vendió.")
        return v

    def clean_precio_venta_kg(self):
        v = self.cleaned_data["precio_venta_kg"]
        if v <= 0:
            raise forms.ValidationError("Escriba a cuánto vendió el kilo.")
        return v

    def clean_fecha_venta(self):
        fecha = self.cleaned_data["fecha_venta"]
        if fecha > hoy():
            raise forms.ValidationError("No puede registrar una venta en una fecha futura.")
        if self.instance.fecha_cosecha and fecha < self.instance.fecha_cosecha:
            raise forms.ValidationError("La venta no puede ser antes de la cosecha.")
        return fecha
