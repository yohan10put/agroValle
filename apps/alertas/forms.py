from django import forms
from django.core.validators import MaxLengthValidator
from django.utils import timezone
from django.utils.text import slugify

from apps.catalogo.models import Cultivo, Zona

from .models import Alerta, TipoAlerta

FECHA = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")


NUEVO_TIPO = "__nuevo__"


class AlertaForm(forms.ModelForm):
    TITULO_MAX = 70
    MENSAJE_MAX = 320
    NOMBRE_TIPO_MAX = 40

    tipo = forms.ChoiceField(label="Tipo de alerta", choices=[])
    nuevo_tipo_nombre = forms.CharField(label="Nombre del tipo", max_length=NOMBRE_TIPO_MAX, required=False)
    nuevo_tipo_emoji = forms.CharField(label="Ícono", max_length=16, required=False)

    class Meta:
        model = Alerta
        fields = ["tipo", "urgencia", "titulo", "mensaje", "foto", "zonas", "cultivos", "vigente_hasta"]
        labels = {"zonas": "Zonas afectadas", "cultivos": "Cultivos afectados", "tipo": "Tipo de alerta"}
        widgets = {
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
        self.fields["titulo"].widget.attrs.update(
            maxlength=self.TITULO_MAX, placeholder="Ej.: Helada fuerte esta madrugada"
        )
        self.fields["titulo"].validators.append(MaxLengthValidator(self.TITULO_MAX))
        self.fields["mensaje"].widget.attrs["maxlength"] = self.MENSAJE_MAX
        self.fields["mensaje"].validators.append(MaxLengthValidator(self.MENSAJE_MAX))
        # Sin urgencia (envíos antiguos o sin JS) se guarda como preventiva.
        self.fields["urgencia"].required = False
        self.fields["urgencia"].choices = Alerta.Urgencia.choices
        tipos = TipoAlerta.objects.all()
        if not usuario.es_admin:
            tipos = tipos.exclude(slug=Alerta.Tipo.FERIA)
        self.tipos = list(tipos)
        self.fields["tipo"].choices = (
            [("", "Elija un tipo")]
            + [(t.slug, str(t)) for t in self.tipos]
            + [(NUEVO_TIPO, "➕ Crear un tipo nuevo…")]
        )
        self.tipo_nuevo = None
        self.fields["cultivos"].queryset = Cultivo.objects.filter(activo=True)
        self.fields["zonas"].queryset = Zona.objects.filter(activa=True)
        if not usuario.es_admin:
            # El agrónomo emite alertas técnicas para zonas concretas.
            self.fields["zonas"].required = True
            self.fields["zonas"].help_text = "Marque las zonas afectadas."
            self.initial.setdefault("zonas", list(usuario.zonas.values_list("pk", flat=True)))

    def clean(self):
        datos = super().clean()
        if datos.get("tipo") != NUEVO_TIPO:
            return datos
        nombre = " ".join((datos.get("nuevo_tipo_nombre") or "").split())
        emoji = (datos.get("nuevo_tipo_emoji") or "").strip() or "📌"
        if not nombre:
            self.add_error("nuevo_tipo_nombre", "Escriba el nombre del tipo de alerta.")
        elif not slugify(nombre):
            self.add_error("nuevo_tipo_nombre", "Use letras o números en el nombre.")
        elif any(c.isalnum() for c in emoji):
            self.add_error("nuevo_tipo_emoji", "Elija un ícono (emoji), no letras ni números.")
        else:
            base = slugify(nombre)[:40]
            igual = (
                TipoAlerta.objects.filter(slug=base).first()
                or TipoAlerta.objects.filter(nombre__iexact=nombre).first()
            )
            if igual and igual.slug == Alerta.Tipo.FERIA and not self.usuario.es_admin:
                self.add_error("nuevo_tipo_nombre", "Ese tipo no está disponible para su perfil.")
            elif igual:  # ya existe: se usa ese en vez de repetirlo
                datos["tipo"] = igual.slug
            else:
                slug, n = base, 2
                while TipoAlerta.objects.filter(slug=slug).exists():
                    slug = f"{base[:36]}-{n}"
                    n += 1
                self.tipo_nuevo = TipoAlerta(nombre=nombre, emoji=emoji, slug=slug)
                datos["tipo"] = slug
        return datos

    def save(self, commit=True):
        if self.tipo_nuevo and not TipoAlerta.objects.filter(slug=self.tipo_nuevo.slug).exists():
            self.tipo_nuevo.save()
        return super().save(commit)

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
