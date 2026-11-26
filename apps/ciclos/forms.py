from datetime import timedelta

from django import forms

from apps.catalogo.models import Comunidad, Cultivo, Variedad

from .models import CicloCultivo, Parcela, RegistroActividad, hoy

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


class ConfirmarActividadForm(forms.ModelForm):
    class Meta:
        model = RegistroActividad
        fields = ["fecha_real", "observacion", "gasto_bs", "foto"]
        labels = {"fecha_real": "¿Qué día la hizo?"}
        widgets = {
            "fecha_real": FECHA,
            "observacion": forms.Textarea(attrs={"rows": 3, "placeholder": "¿Cómo le fue? ¿Algo raro en el cultivo?"}),
            "gasto_bs": forms.NumberInput(attrs={"step": "0.5", "inputmode": "decimal"}),
            "foto": forms.ClearableFileInput(attrs={"accept": "image/*", "capture": "environment"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["fecha_real"].required = True
        if not self.instance.fecha_real:
            self.initial["fecha_real"] = hoy()

    def clean_fecha_real(self):
        fecha = self.cleaned_data["fecha_real"]
        if fecha > hoy():
            raise forms.ValidationError("No puede confirmar una fecha futura.")
        if fecha < self.instance.ciclo.fecha_inicio - timedelta(days=60):
            raise forms.ValidationError("La fecha es muy anterior al inicio del ciclo.")
        return fecha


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
