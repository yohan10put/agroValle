from django import forms

from apps.catalogo.lugares import campo_comunidad, opciones_pedido, LugarSelect
from apps.catalogo.models import Comunidad, Cultivo, Zona

from .models import Oferta, Pedido


class OfertaForm(forms.ModelForm):
    class Meta:
        model = Oferta
        fields = ["cultivo", "cantidad", "unidad", "precio", "comunidad", "detalle"]
        labels = {"cultivo": "Producto", "cantidad": "Cantidad disponible", "unidad": "Unidad", "detalle": "Detalle",
                  "comunidad": "¿Dónde está la cosecha?"}
        widgets = {
            "cantidad": forms.NumberInput(attrs={"inputmode": "decimal", "min": "0.1", "step": "0.1"}),
            "precio": forms.NumberInput(attrs={"inputmode": "decimal", "min": "0", "step": "0.5"}),
        }

    def __init__(self, *args, usuario=None, **kwargs):
        super().__init__(*args, **kwargs)
        # Solo cultivos publicados: los mismos que tienen ficha, calendario y filtro en el mercado
        self.fields["cultivo"].queryset = Cultivo.objects.filter(activo=True, version__gt=0)
        self.fields["cultivo"].empty_label = None
        # Lugar de la cosecha: por defecto, la comunidad del productor
        campo = self.fields["comunidad"]
        campo.required = True
        campo.empty_label = "Elija la comunidad"
        campo.help_text = "Los compradores verán desde dónde sale el producto."
        campo_comunidad(campo, Comunidad.disponibles())
        if usuario is not None and usuario.comunidad_id and not self.is_bound:
            self.initial.setdefault("comunidad", usuario.comunidad_id)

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
        fields = ["cultivo", "titulo", "cantidad", "unidad", "presupuesto", "nombre",
                  "tipo_comprador", "logistica", "plazo", "telefono"]
        labels = {"cultivo": "Producto que busca", "cantidad": "Cantidad que necesita", "unidad": "Unidad"}
        widgets = {
            "cantidad": forms.NumberInput(attrs={"inputmode": "decimal", "min": "0.1", "step": "0.1"}),
            "presupuesto": forms.NumberInput(attrs={"inputmode": "decimal", "min": "0", "step": "0.5"}),
            "telefono": forms.TextInput(attrs={"inputmode": "tel", "pattern": r"[0-9 +\-().]*", "autocomplete": "tel"}),
        }

    def __init__(self, *args, usuario=None, **kwargs):
        super().__init__(*args, **kwargs)
        # Solo cultivos publicados: los mismos que tienen ficha, calendario y filtro en el mercado
        self.fields["cultivo"].queryset = Cultivo.objects.filter(activo=True, version__gt=0)
        self.fields["cultivo"].empty_label = None
        # ¿Dónde quiere el producto? Un municipio (cualquier comunidad) o una comunidad
        choices, datos = opciones_pedido()
        widget = LugarSelect()
        widget.datos = datos
        self.fields["lugar"] = forms.ChoiceField(
            label="¿Dónde quiere el producto?", choices=choices, widget=widget,
            help_text="Los productores verán dónde lo necesita.",
        )
        # Que «¿Dónde lo quiere?» quede junto a cómo lo recibe
        orden = list(self.fields)
        orden.remove("lugar")
        orden.insert(orden.index("logistica"), "lugar")
        self.order_fields(orden)
        if self.instance.pk and not self.is_bound:
            if self.instance.comunidad_id:
                self.initial["lugar"] = f"c-{self.instance.comunidad_id}"
            elif self.instance.municipio_id:
                self.initial["lugar"] = f"m-{self.instance.municipio_id}"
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

    def clean_lugar(self):
        valor = self.cleaned_data["lugar"]
        tipo, _, pk = valor.partition("-")
        try:
            if tipo == "c":
                comunidad = Comunidad.disponibles().get(pk=int(pk))
                return (comunidad.zona, comunidad)
            if tipo == "m":
                return (Zona.objects.get(pk=int(pk), activa=True), None)
        except (ValueError, Comunidad.DoesNotExist, Zona.DoesNotExist):
            pass
        raise forms.ValidationError("Elija un lugar de la lista.")

    def save(self, commit=True):
        pedido = super().save(commit=False)
        pedido.municipio, pedido.comunidad = self.cleaned_data["lugar"]
        pedido.zona = (pedido.comunidad or pedido.municipio).nombre[:60]
        if commit:
            pedido.save()
        return pedido
