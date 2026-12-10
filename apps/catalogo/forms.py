from django import forms
from django.utils.text import slugify

from .models import Actividad, Cultivo, Etapa, Variedad


class CultivoForm(forms.ModelForm):
    class Meta:
        model = Cultivo
        fields = [
            "nombre",
            "nombre_cientifico",
            "tipo_inicio",
            "detalle_inicio",
            "descripcion",
            "imagen",
            "rendimiento_ref_kg_ha",
        ]
        widgets = {"descripcion": forms.Textarea(attrs={"rows": 4})}

    def clean_nombre(self):
        """El nombre define la dirección pública del cultivo (slug), que no puede repetirse.

        "pepino", "Pepino " o "Pépino" darían la misma dirección que "Pepino", así que se
        avisa aquí en lugar de fallar al guardar.
        """
        nombre = " ".join(self.cleaned_data["nombre"].split())
        slug = slugify(nombre)
        if not slug:
            raise forms.ValidationError("Escriba un nombre con letras o números.")
        otros = Cultivo.objects.exclude(pk=self.instance.pk)
        existente = otros.filter(nombre__iexact=nombre).first()
        if existente is None and not self.instance.slug:
            existente = otros.filter(slug=slug).first()
        if existente:
            estado = "" if existente.activo else " (está desactivado)"
            raise forms.ValidationError(
                f"Ya existe el cultivo «{existente.nombre}»{estado}. Ábralo desde la lista para editarlo."
            )
        return nombre


DIAS_ETAPA = {
    "duracion_dias": forms.NumberInput(
        attrs={"min": 1, "max": 730, "step": 1, "inputmode": "numeric", "placeholder": "Ej.: 30"}
    ),
    "margen_dias": forms.NumberInput(
        attrs={"min": 0, "max": 365, "step": 1, "inputmode": "numeric", "placeholder": "Ej.: 10"}
    ),
}


class DiasEtapaMixin:
    """Duración (obligatoria) y días extra si se atrasa (opcional, 0 si se deja vacío)."""

    def configurar_dias(self):
        self.fields["duracion_dias"].required = True
        self.fields["duracion_dias"].error_messages["required"] = "Escriba cuántos días dura la etapa (al menos 1)."
        self.fields["duracion_dias"].min_value = 1
        self.fields["duracion_dias"].max_value = 730
        self.fields["duracion_dias"].widget.attrs.update(min=1, max=730)
        self.fields["margen_dias"].widget.attrs.update(min=0, max=365)
        self.fields["duracion_dias"].help_text = "En condiciones normales."
        instancia = getattr(self, "instance", None)
        if instancia is not None and instancia.pk and instancia.duracion_dias is None:
            # Etapas cargadas antes de exigir la duración: avisar en vez de que parezca que "no guarda".
            self.fields["duracion_dias"].help_text = (
                "Falta la duración de esta etapa: escriba cuántos días dura en condiciones normales."
            )
        self.fields["margen_dias"].max_value = 365
        self.fields["margen_dias"].help_text = "Si la helada, la sequía, plagas u otros factores la retrasan."

    def clean_duracion_dias(self):
        valor = self.cleaned_data["duracion_dias"]
        if not valor or valor < 1:
            raise forms.ValidationError("Escriba cuántos días dura la etapa (al menos 1).")
        if valor > 730:
            raise forms.ValidationError("Una etapa no puede durar más de 730 días (2 años).")
        return valor

    def clean_margen_dias(self):
        valor = self.cleaned_data.get("margen_dias")
        if valor is None:
            return 0
        if valor > 365:
            raise forms.ValidationError("El margen no puede ser mayor a 365 días.")
        return valor


class EtapaForm(DiasEtapaMixin, forms.ModelForm):
    class Meta:
        model = Etapa
        fields = ["orden", "nombre", "descripcion", "duracion_dias", "margen_dias", "imagen"]
        widgets = {"descripcion": forms.Textarea(attrs={"rows": 3}), **DIAS_ETAPA}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.configurar_dias()


class EtapaPasoForm(DiasEtapaMixin, forms.ModelForm):
    """Etapa en el constructor paso a paso: el orden lo pone el sistema (va al final)."""

    class Meta:
        model = Etapa
        fields = ["nombre", "descripcion", "duracion_dias", "margen_dias", "imagen"]
        labels = {
            "nombre": "Nombre de la etapa",
            "descripcion": "Información importante",
            "imagen": "Imagen de la etapa",
            "duracion_dias": "Duración (días)",
            "margen_dias": "Días extra si se atrasa",
        }
        widgets = {
            "nombre": forms.TextInput(attrs={"placeholder": "Ej.: Floración", "autocomplete": "off"}),
            "descripcion": forms.Textarea(
                attrs={"rows": 4, "placeholder": "Cuidados, plagas o enfermedades a vigilar, qué hacer y qué evitar."}
            ),
            **DIAS_ETAPA,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.configurar_dias()


# Etapas que se cargan junto con un cultivo nuevo (una tarjeta por etapa; al menos una).
EtapasNuevasFormSet = forms.modelformset_factory(
    Etapa, form=EtapaPasoForm, extra=0, min_num=1, validate_min=True, max_num=40, can_delete=False
)


class ActividadForm(forms.ModelForm):
    class Meta:
        model = Actividad
        fields = [
            "etapa",
            "nombre",
            "dia_relativo",
            "ventana_dias",
            "descripcion",
            "insumos",
            "dosis",
            "recomendaciones",
            "datos_clave",
            "foto",
            "orden",
        ]
        widgets = {
            "descripcion": forms.Textarea(attrs={"rows": 3}),
            "recomendaciones": forms.Textarea(attrs={"rows": 3}),
            "datos_clave": forms.Textarea(
                attrs={"rows": 4, "placeholder": "Arar de 20 a 30 cm.\npH ideal entre 5,5 y 6,0."}
            ),
        }

    def __init__(self, *args, cultivo=None, **kwargs):
        super().__init__(*args, **kwargs)
        if cultivo is not None:
            self.fields["etapa"].queryset = cultivo.etapas.all()


class VariedadForm(forms.ModelForm):
    class Meta:
        model = Variedad
        fields = ["nombre", "descripcion"]


class RevisionForm(forms.Form):
    comentario = forms.CharField(
        label="Si lo devuelve, ¿qué debe corregir?",
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )
