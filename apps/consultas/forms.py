from django import forms

from apps.ciclos.models import CicloCultivo

FOTO = forms.ClearableFileInput(attrs={"accept": "image/*", "capture": "environment"})


class NuevaConsultaForm(forms.Form):
    ciclo = forms.ModelChoiceField(label="¿Sobre qué cultivo y parcela?", queryset=CicloCultivo.objects.none(), required=False)
    asunto = forms.CharField(
        label="Asunto", max_length=120, widget=forms.TextInput(attrs={"placeholder": "Ej.: Manchas en las hojas"})
    )
    texto = forms.CharField(
        label="Cuéntenos qué pasa",
        widget=forms.Textarea(attrs={"rows": 4, "placeholder": "¿Qué ve? ¿Desde cuándo? ¿Cuántas plantas?"}),
    )
    foto = forms.ImageField(
        label="Foto", required=False, widget=FOTO, help_text="Una foto de cerca ayuda mucho al agrónomo."
    )

    def __init__(self, *args, productor, **kwargs):
        super().__init__(*args, **kwargs)
        qs = CicloCultivo.objects.filter(productor=productor, estado=CicloCultivo.Estado.ACTIVO).select_related(
            "cultivo", "parcela"
        )
        self.fields["ciclo"].queryset = qs
        self.fields["ciclo"].empty_label = "Otro tema / general"
        self.fields["ciclo"].label_from_instance = lambda c: f"{c.cultivo} – {c.parcela.nombre}"
        # Sin cultivo indicado y con un solo cultivo en curso, ese es el que se marca.
        if not self.is_bound and "ciclo" not in self.initial and len(qs) == 1:
            self.initial["ciclo"] = qs[0].pk


class MensajeForm(forms.Form):
    texto = forms.CharField(label="Respuesta", widget=forms.Textarea(attrs={"rows": 3}))
    foto = forms.ImageField(label="Foto", required=False, widget=FOTO)
