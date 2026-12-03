from django import forms

from apps.catalogo.models import Cultivo

from .models import Oferta, Pedido


class OfertaForm(forms.ModelForm):
    class Meta:
        model = Oferta
        fields = ["cultivo", "cantidad", "unidad", "precio", "detalle"]
        labels = {"cultivo": "Producto", "cantidad": "Cantidad disponible", "unidad": "Unidad", "detalle": "Detalle"}
        widgets = {
            "cantidad": forms.NumberInput(attrs={"inputmode": "decimal", "min": "0.1", "step": "0.1"}),
            "precio": forms.NumberInput(attrs={"inputmode": "decimal", "min": "0", "step": "0.5"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Solo cultivos publicados: los mismos que tienen ficha, calendario y filtro en el mercado
        self.fields["cultivo"].queryset = Cultivo.objects.filter(activo=True, version__gt=0)
        self.fields["cultivo"].empty_label = None

    def clean_cantidad(self):
        valor = self.cleaned_data["cantidad"]
        if valor <= 0:
            raise forms.ValidationError("Escriba una cantidad mayor a cero.")
        return valor

    def clean_precio(self):
        valor = self.cleaned_data["precio"]
        if valor < 0:
            raise forms.ValidationError("El precio no puede ser negativo.")
        return valor


class PedidoForm(forms.ModelForm):
    """Pedido de compra (compradores)."""

    class Meta:
        model = Pedido
        fields = ["cultivo", "titulo", "cantidad", "unidad", "presupuesto", "nombre", "zona",
                  "tipo_comprador", "logistica", "plazo", "telefono"]
        labels = {"cultivo": "Producto que busca", "cantidad": "Cantidad que necesita", "unidad": "Unidad"}
        widgets = {
            "cantidad": forms.NumberInput(attrs={"inputmode": "decimal", "min": "0.1", "step": "0.1"}),
            "presupuesto": forms.NumberInput(attrs={"inputmode": "decimal", "min": "0", "step": "0.5"}),
            "telefono": forms.TextInput(attrs={"inputmode": "tel"}),
        }

    def __init__(self, *args, usuario=None, **kwargs):
        from config.contenido_sitio import SITIO

        super().__init__(*args, **kwargs)
        # Solo cultivos publicados: los mismos que tienen ficha, calendario y filtro en el mercado
        self.fields["cultivo"].queryset = Cultivo.objects.filter(activo=True, version__gt=0)
        self.fields["cultivo"].empty_label = None
        zonas = [(z, z) for z in SITIO["mercado"]["zonas"]]
        self.fields["zona"] = forms.ChoiceField(label="Zona o comunidad", choices=zonas)
        if usuario is not None and not self.is_bound:
            self.initial.setdefault("telefono", usuario.telefono or usuario.username)
            self.initial.setdefault("nombre", usuario.get_full_name())

    def clean_cantidad(self):
        valor = self.cleaned_data["cantidad"]
        if valor <= 0:
            raise forms.ValidationError("Escriba una cantidad mayor a cero.")
        return valor

    def clean_telefono(self):
        from apps.cuentas.forms import normalizar_celular

        return normalizar_celular(self.cleaned_data["telefono"])
