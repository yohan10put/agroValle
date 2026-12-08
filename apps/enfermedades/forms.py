from django import forms

from apps.catalogo.models import Cultivo

from .models import AnalisisImagen, Enfermedad


class EnfermedadForm(forms.ModelForm):
    class Meta:
        model = Enfermedad
        fields = [
            "cultivo",
            "nombre",
            "nombre_cientifico",
            "tipo",
            "gravedad",
            "parte_afectada",
            "imagen",
            "descripcion",
            "como_afecta",
            "como_combatir",
            "activa",
        ]
        widgets = {
            "nombre": forms.TextInput(attrs={"placeholder": "Ej.: Tizón tardío"}),
            "nombre_cientifico": forms.TextInput(attrs={"placeholder": "Ej.: Phytophthora infestans"}),
            "descripcion": forms.Textarea(
                attrs={"rows": 3, "placeholder": "Manchas, coloración o síntomas visibles en hojas, tallo o fruto."}
            ),
            "como_afecta": forms.Textarea(
                attrs={"rows": 3, "placeholder": "Qué daños provoca, en qué clima avanza y cuánto rendimiento reduce."}
            ),
            "como_combatir": forms.Textarea(
                attrs={"rows": 4, "placeholder": "Medidas preventivas, labores culturales y tratamiento recomendado."}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        cultivos = Cultivo.objects.filter(activo=True)
        if self.instance.pk and self.instance.cultivo_id:
            cultivos = cultivos | Cultivo.objects.filter(pk=self.instance.cultivo_id)
        self.fields["cultivo"].queryset = cultivos.distinct().order_by("nombre")
        self.fields["cultivo"].empty_label = None

    def clean(self):
        datos = super().clean()
        cultivo = datos.get("cultivo")
        nombre = (datos.get("nombre") or "").strip()
        if cultivo and nombre:
            dup = Enfermedad.objects.filter(cultivo=cultivo, nombre__iexact=nombre)
            if self.instance.pk:
                dup = dup.exclude(pk=self.instance.pk)
            if dup.exists():
                self.add_error("nombre", f"Ya existe una enfermedad llamada “{nombre}” en {cultivo}.")
        return datos


class DiagnosticoForm(forms.ModelForm):
    cultivo = forms.ModelChoiceField(
        label="¿Qué cultivo es? (opcional)",
        queryset=Cultivo.objects.none(),
        required=False,
        empty_label="Todos los cultivos / No estoy seguro",
    )
    parte_afectada = forms.ChoiceField(
        label="¿Qué parte muestra la foto?",
        choices=[("", "Cualquier parte de la planta")] + list(Enfermedad.Parte.choices),
        required=False,
    )
    usar_ia_internet = forms.BooleanField(
        label="Usar análisis avanzado con internet (Gemini IA)",
        required=False,
        initial=False,
        help_text="Si hay internet y clave Gemini configurada, compara tu foto con ayuda de IA generativa. Si no, usa la red neuronal local (0 tokens).",
    )

    class Meta:
        model = AnalisisImagen
        fields = ["cultivo", "parte_afectada", "foto", "nota"]
        labels = {
            "foto": "Foto de la planta (hoja, tallo, fruto o raíz)",
            "nota": "¿Qué notas en la planta? (opcional)",
        }
        widgets = {
            "foto": forms.ClearableFileInput(attrs={"accept": "image/*", "capture": "environment"}),
            "nota": forms.TextInput(
                attrs={"placeholder": "Ej.: manchas café en los bordes después de la lluvia"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["cultivo"].queryset = Cultivo.objects.filter(activo=True, version__gt=0).order_by("nombre")


class FotoReferenciaForm(forms.Form):
    etiqueta = forms.CharField(
        label="Nombre o descripción de la foto",
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "Ej.: Hoja con manchas iniciales"}),
    )
    imagen = forms.ImageField(
        label="Reemplazar por otra imagen (opcional)",
        required=False,
        widget=forms.ClearableFileInput(attrs={"accept": "image/*"}),
    )


class ClaveGeminiForm(forms.Form):
    clave_gemini = forms.CharField(
        label="Clave de API de Gemini (GEMINI_API_KEY)",
        max_length=200,
        required=False,
        widget=forms.PasswordInput(
            render_value=False,
            attrs={"placeholder": "Pega tu clave de Google AI Studio (vacío para desactivar)"},
        ),
    )
