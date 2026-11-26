from django import forms
from django.utils.text import slugify

from .models import Actividad, Cultivo, Etapa, Variedad


class CultivoForm(forms.ModelForm):
    class Meta:
        model = Cultivo
        fields = ["nombre", "tipo_inicio", "detalle_inicio", "descripcion", "imagen", "rendimiento_ref_kg_ha"]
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
            raise forms.ValidationError(f"Ya existe el cultivo «{existente.nombre}»{estado}. Ábralo desde la lista para editarlo.")
        return nombre


class EtapaForm(forms.ModelForm):
    class Meta:
        model = Etapa
        fields = ["orden", "nombre", "descripcion", "imagen"]
        widgets = {"descripcion": forms.Textarea(attrs={"rows": 3})}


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
            "foto",
            "orden",
        ]
        widgets = {
            "descripcion": forms.Textarea(attrs={"rows": 3}),
            "recomendaciones": forms.Textarea(attrs={"rows": 3}),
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
        label="Comentario para el agrónomo (si devuelve el contenido)",
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )
