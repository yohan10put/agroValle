from django import template

from ..forms import NuevaConsultaForm

register = template.Library()


@register.inclusion_tag("consultas/_dialogo_nueva.html", takes_context=True)
def dialogo_nueva_consulta(context, ciclo=None):
    """Ventana flotante para escribir una consulta sin salir de la pantalla.

    Si se pasa `ciclo` (estamos dentro de un cultivo), ese cultivo queda marcado.
    Se abre con un enlace `data-abrir-dialogo="dlg-consulta"`.
    """
    usuario = context["user"]
    inicial = {"ciclo": ciclo.pk} if ciclo else {}
    # auto_id propio: la ventana convive con otros formularios de la página.
    form = NuevaConsultaForm(productor=usuario, initial=inicial, auto_id="cq_%s")
    return {"form": form, "user": usuario, "csrf_token": context.get("csrf_token")}
