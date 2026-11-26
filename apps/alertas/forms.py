from django import forms
from django.core.validators import MaxLengthValidator
from django.utils import timezone

from apps.catalogo.models import Cultivo, Zona

from .models import Alerta

FECHA = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")


class AlertaForm(forms.ModelForm):
    TITULO_MAX = 70
    MENSAJE_MAX = 320

    class Meta:
        model = Alerta
        fields = ["tipo", "urgencia", "titulo", "mensaje", "foto", "zonas", "cultivos", "vigente_hasta"]
        labels = {"zonas": "Zonas afectadas", "cultivos": "Cultivos afectados", "tipo": "Tipo de alerta"}
        widgets = {
            "tipo": forms.RadioSelect,
            "mensaje": forms.Textarea(attrs={"rows": 4, "placeholder": "Qué pasa, qué hacer y hasta cuándo."}),
            "zonas": forms.CheckboxSelectMultiple,
            "cultivos": forms.CheckboxSelectMultiple,
            "vigente_hasta": FECHA,
            "foto": forms.ClearableFileInput(attrs={"accept": "image/*"}),
        }

    def __init__(self, *args, usuario, **kwargs):
        super().__init__(*args, **kwargs)
        self.usuario = usuario
        self.fields["titulo"].max_length = self.TITULO_MAX
        self.fields["titulo"].widget.attrs.update(maxlength=self.TITULO_MAX, placeholder="Ej.: Helada fuerte esta madrugada")
        self.fields["titulo"].validators.append(MaxLengthValidator(self.TITULO_MAX))
        self.fields["mensaje"].widget.attrs["maxlength"] = self.MENSAJE_MAX
        self.fields["mensaje"].validators.append(MaxLengthValidator(self.MENSAJE_MAX))
        # Sin urgencia (envíos antiguos o sin JS) se guarda como preventiva.
        self.fields["urgencia"].required = False
        self.fields["urgencia"].choices = Alerta.Urgencia.choices
        self.fields["cultivos"].queryset = Cultivo.objects.filter(activo=True)
        self.fields["zonas"].queryset = Zona.objects.filter(activa=True)
        if not usuario.es_admin:
            # El agrónomo emite alertas técnicas para zonas concretas.
            self.fields["tipo"].choices = [c for c in Alerta.Tipo.choices if c[0] != Alerta.Tipo.FERIA]
            self.fields["zonas"].required = True
            self.fields["zonas"].help_text = "Marque las zonas afectadas."
            self.initial.setdefault("zonas", list(usuario.zonas.values_list("pk", flat=True)))

    def clean_urgencia(self):
        return self.cleaned_data.get("urgencia") or Alerta.Urgencia.PREVENTIVA

    def clean_vigente_hasta(self):
        fecha = self.cleaned_data["vigente_hasta"]
        if fecha < timezone.localdate():
            raise forms.ValidationError("La fecha ya pasó: elija hoy o un día futuro.")
        return fecha


class SuscripcionForm(forms.Form):
    endpoint = forms.URLField(max_length=600)
    p256dh = forms.CharField(max_length=200)
    auth = forms.CharField(max_length=100)
