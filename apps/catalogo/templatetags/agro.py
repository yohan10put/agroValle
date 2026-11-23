from django import template
from django.utils.html import format_html
from django.templatetags.static import static
from django.utils.safestring import mark_safe

register = template.Library()

EMOJIS = {"papa": "🥔", "maiz": "🌽", "pepino": "🥒", "zanahoria": "🥕", "pimenton": "🫑", "tomate": "🍅"}

# Íconos de trazo simple (24x24) para el menú.
ICONOS = {
    "casa": '<path d="M3 11l9-7 9 7"/><path d="M5 10v10h14V10"/><path d="M10 20v-6h4v6"/>',
    "canasta": '<path d="M3 9h18l-2 11H5L3 9z"/><path d="M8 9l4-6 4 6"/>',
    "persona": '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/>',
    "personas": '<circle cx="9" cy="8" r="3.5"/><path d="M2 20c0-3.5 3-5.5 7-5.5s7 2 7 5.5"/><path d="M16 4.5a3.5 3.5 0 010 7M18 14.8c2.4.6 4 2.3 4 5.2"/>',
    "check": '<path d="M4 12l5 5L20 6"/>',
    "hoja": '<path d="M5 19C5 9 11 4 20 4c0 9-5 15-15 15z"/><path d="M5 19l8-8"/>',
    "mas": '<circle cx="12" cy="12" r="9"/><path d="M12 8v8M8 12h8"/>',
    "brote": '<path d="M12 21v-9"/><path d="M12 12C12 7 8 5 4 5c0 4 3 7 8 7z"/><path d="M12 14c0-4 3-6 8-6 0 4-3 6-8 6z"/>',
    "mapa": '<path d="M3 6l6-2 6 2 6-2v14l-6 2-6-2-6 2z"/><path d="M9 4v14M15 6v14"/>',
    "campana": '<path d="M6 16V11a6 6 0 0112 0v5l2 2H4z"/><path d="M10 21h4"/>',
    "chat": '<path d="M4 5h16v11H9l-5 4z"/><path d="M8 9h8M8 12h5"/>',
    "grafico": '<path d="M4 20V4"/><path d="M4 20h16"/><path d="M8 16v-5M12 16V8M16 16v-8"/>',
    "menu": '<path d="M4 7h16M4 12h16M4 17h16"/>',
    "cerrar": '<path d="M6 6l12 12M18 6L6 18"/>',
    "flecha": '<path d="M5 12h14M13 6l6 6-6 6"/>',
    "atras": '<path d="M15 6l-6 6 6 6"/>',
    "descarga": '<path d="M12 4v11M7 10l5 5 5-5"/><path d="M5 20h14"/>',
    "lista":'<path d="M8 6h13M8 12h13M8 18h13"/><circle cx="4" cy="6" r="1"/><circle cx="4" cy="12" r="1"/><circle cx="4" cy="18" r="1"/>',
}


@register.filter
def emoji(cultivo):
    slug = getattr(cultivo, "slug", cultivo) or ""
    return EMOJIS.get(str(slug), "🌱")


@register.simple_tag
def icono(nombre):
    trazo = ICONOS.get(nombre, ICONOS["hoja"])
    return mark_safe(
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{trazo}</svg>'
    )


@register.filter
def estado_etq(estado):
    clases = {"hecha": "", "atrasada": "rojo", "toca": "ambar", "pendiente": "gris"}
    textos = {"hecha": "Hecha", "atrasada": "Atrasada", "toca": "Toca ahora", "pendiente": "Pendiente"}
    return format_html('<span class="etq {}">{}</span>', clases.get(estado, "gris"), textos.get(estado, estado))


@register.filter
def dias_texto(dia):
    dia = int(dia)
    if dia == 0:
        return "Día de siembra"
    if dia < 0:
        return f"{-dia} días antes"
    return f"Día {dia}"


# Cultivos con ilustración propia en static/img/cultivos/<slug>.svg
ILUSTRADOS = set(EMOJIS)


@register.simple_tag
def cultivo_figura(cultivo):
    """Figura del cultivo "suspendida en el aire" con su sombra en el suelo.

    - Foto subida en PNG/WebP/SVG (fondo transparente): flota como la ilustración.
    - Foto subida en JPG: se muestra a lo ancho (una foto rectangular no puede flotar).
    - Sin foto: la ilustración del cultivo, o el emoji si no hay ilustración.
    """
    imagen = getattr(cultivo, "imagen", None)
    if imagen:
        if not imagen.name.lower().endswith((".png", ".webp", ".svg")):
            return format_html('<img class="foto-cubre" src="{}" alt="" loading="lazy">', imagen.url)
        src = imagen.url
    elif getattr(cultivo, "slug", "") in ILUSTRADOS:
        src = static(f"img/cultivos/{cultivo.slug}.svg")
    else:
        return format_html(
            '<span class="flotante"><span class="fruto fruto-emoji">{}</span></span>'
            '<span class="sombra-suelo" aria-hidden="true"></span>',
            emoji(cultivo),
        )
    return format_html(
        '<span class="flotante"><img class="fruto" src="{}" alt="" width="200" height="200" loading="lazy"></span>'
        '<span class="sombra-suelo" aria-hidden="true"></span>',
        src,
    )
