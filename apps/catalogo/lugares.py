"""Lugar en el territorio: departamento → provincia → municipio (zona) → comunidad.

- ``LugarSelect`` es una lista normal que además lleva, en cada opción, su departamento,
  provincia y municipio. app.js la convierte en listas en cascada; sin JS funciona igual.
- ``partes_lugar`` arma el texto que se muestra en las tarjetas del mercado.
"""

import unicodedata

from django import forms


def _norm(texto):
    texto = unicodedata.normalize("NFD", texto or "").encode("ascii", "ignore").decode()
    return texto.lower().strip()


def _datos_municipio(zona):
    provincia = zona.provincia
    return {
        "data-dep": provincia.departamento.nombre if provincia else "Sin departamento",
        "data-prov": provincia.nombre if provincia else "Sin provincia",
        "data-mun": zona.nombre,
    }


class LugarSelect(forms.Select):
    """Select con los datos de ubicación de cada opción (para las listas en cascada)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.datos = {}
        self.attrs["data-lugar"] = ""

    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        opcion = super().create_option(name, value, label, selected, index, subindex, attrs)
        opcion["attrs"].update(self.datos.get(str(value), {}))
        return opcion


def campo_comunidad(campo, queryset=None):
    """Prepara un ModelChoiceField de comunidades para elegirlas en cascada."""
    if queryset is not None:
        campo.queryset = queryset
    campo.queryset = campo.queryset.select_related("zona__provincia__departamento")
    campo.widget = LugarSelect()
    campo.widget.choices = campo.choices
    campo.widget.datos = {
        str(c.pk): {**_datos_municipio(c.zona), "data-com": c.nombre} for c in campo.queryset
    }
    campo.label_from_instance = lambda c: c.nombre
    return campo


def opciones_pedido():
    """Opciones para «¿Dónde quiere el producto?»: cada municipio (cualquier comunidad)
    y cada una de sus comunidades. Valores: ``m-<id>`` o ``c-<id>``."""
    from .models import Comunidad, Zona

    choices, datos = [("", "Elija el lugar")], {}
    zonas = Zona.objects.filter(activa=True).select_related("provincia__departamento").order_by("nombre")
    comunidades = {}
    for c in Comunidad.disponibles().order_by("nombre"):
        comunidades.setdefault(c.zona_id, []).append(c)
    for z in zonas:
        base = _datos_municipio(z)
        choices.append((f"m-{z.pk}", f"{z.nombre} (cualquier comunidad)"))
        datos[f"m-{z.pk}"] = {**base, "data-com": "Cualquier comunidad"}
        for c in comunidades.get(z.pk, []):
            choices.append((f"c-{c.pk}", f"{c.nombre} ({z.nombre})"))
            datos[f"c-{c.pk}"] = {**base, "data-com": c.nombre}
    return choices, datos


def partes_lugar(comunidad=None, municipio=None):
    """(principal, secundario) para mostrar: «Guadalupe» / «Vallegrande · Santa Cruz»."""
    if comunidad is not None:
        municipio = comunidad.zona
    if municipio is None:
        return ("", "")
    principal = comunidad.nombre if comunidad is not None else municipio.nombre
    resto = []
    if comunidad is not None and _norm(municipio.nombre) != _norm(comunidad.nombre):
        resto.append(municipio.nombre)
    provincia = municipio.provincia
    if provincia:
        if _norm(provincia.nombre) not in {_norm(municipio.nombre), _norm(principal)}:
            resto.append(f"Prov. {provincia.nombre}")
        elif not resto:
            resto.append(f"Prov. {provincia.nombre}")
        resto.append(provincia.departamento.nombre)
    return (principal, " · ".join(resto))
