from django.contrib import messages
from django.shortcuts import redirect, render

from apps.cuentas.permisos import requiere_permiso

from .forms import TextosForm
from .models import TextoEditable
from .textos import limpiar_cache, sitio_actual, valor_por_defecto


def _valor(sitio, clave):
    destino = sitio
    for parte in clave.split("."):
        destino = destino[parte]
    return destino


@requiere_permiso("portada")
def editar_textos(request):
    """Editar Misión, Visión, título y subtítulo de la portada (solo administrador)."""
    sitio = sitio_actual()
    iniciales = {clave: _valor(sitio, clave) for clave in TextoEditable.Clave.values}

    if request.method == "POST" and request.POST.get("accion") == "restaurar":
        TextoEditable.objects.all().delete()
        limpiar_cache()
        messages.success(request, "Se restauraron los textos originales.")
        return redirect("sitio:textos")

    form = TextosForm(request.POST or None, iniciales=iniciales)
    if request.method == "POST" and form.is_valid():
        for clave in TextoEditable.Clave.values:
            valor = form.cleaned_data[clave].strip()
            if valor == valor_por_defecto(clave).strip():
                TextoEditable.objects.filter(clave=clave).delete()
            else:
                TextoEditable.objects.update_or_create(
                    clave=clave, defaults={"valor": valor, "actualizado_por": request.user}
                )
        limpiar_cache()
        messages.success(request, "Textos guardados. Ya se ven en la página de inicio.")
        return redirect("sitio:textos")

    return render(
        request,
        "panel/textos.html",
        {
            "form": form,
            "hay_cambios": TextoEditable.objects.exists(),
            # Campos por nombre simple (las claves llevan punto y no se pueden usar en la plantilla)
            "f_titulo": form[TextoEditable.Clave.TITULO],
            "f_subtitulo": form[TextoEditable.Clave.SUBTITULO],
            "f_mision": form[TextoEditable.Clave.MISION],
            "f_vision": form[TextoEditable.Clave.VISION],
        },
    )
