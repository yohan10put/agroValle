from django import forms

from apps.catalogo.models import Cultivo, Zona

from .models import Alerta

FECHA = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")


class AlertaForm(forms.ModelForm):
    class Meta:
        model = Alerta
        fields = ["tipo", "titulo", "mensaje", "foto", "zonas", "cultivo", "vigente_hasta"]
        widgets = {
            "mensaje": forms.Textarea(attrs={"rows": 4, "placeholder": "Qué pasa, qué hacer y hasta cuándo."}),
            "zonas": forms.CheckboxSelectMultiple,
            "vigente_hasta": FECHA,
            "foto": forms.ClearableFileInput(attrs={"accept": "image/*"}),
        }

    def __init__(self, *args, usuario, **kwargs):
        super().__init__(*args, **kwargs)
        self.usuario = usuario
        self.fields["cultivo"].queryset = Cultivo.objects.filter(activo=True)
        self.fields["cultivo"].empty_label = "Todos los cultivos"
        self.fields["zonas"].queryset = Zona.objects.filter(activa=True)
        if not usuario.es_admin:
            # El agrónomo emite alertas técnicas para zonas concretas.
            self.fields["tipo"].choices = [c for c in Alerta.Tipo.choices if c[0] != Alerta.Tipo.FERIA]
            self.fields["zonas"].required = True
            self.fields["zonas"].help_text = "Marque las zonas afectadas."
            self.initial.setdefault("zonas", list(usuario.zonas.values_list("pk", flat=True)))


class SuscripcionForm(forms.Form):
    endpoint = forms.URLField(max_length=600)
    p256dh = forms.CharField(max_length=200)
    auth = forms.CharField(max_length=100)
