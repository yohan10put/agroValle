from django import forms

from .models import TextoEditable

LIMITES = {
    TextoEditable.Clave.TITULO: 60,
    TextoEditable.Clave.SUBTITULO: 220,
    TextoEditable.Clave.MISION: 600,
    TextoEditable.Clave.VISION: 600,
}
AYUDAS = {
    TextoEditable.Clave.SUBTITULO: "Ideal: hasta 25 palabras.",
    TextoEditable.Clave.MISION: "Ideal: 40 a 55 palabras, parecido a la Visión para que las dos tarjetas queden del mismo alto.",
    TextoEditable.Clave.VISION: "Ideal: 40 a 55 palabras, parecido a la Misión.",
}


class TextosForm(forms.Form):
    def __init__(self, *args, iniciales=None, **kwargs):
        super().__init__(*args, **kwargs)
        for clave, etiqueta in TextoEditable.Clave.choices:
            campo_largo = clave in (TextoEditable.Clave.MISION, TextoEditable.Clave.VISION, TextoEditable.Clave.SUBTITULO)
            self.fields[clave] = forms.CharField(
                label=etiqueta,
                max_length=LIMITES[clave],
                initial=(iniciales or {}).get(clave, ""),
                help_text=AYUDAS.get(clave, ""),
                widget=forms.Textarea(attrs={"rows": 4}) if campo_largo else forms.TextInput(),
            )
