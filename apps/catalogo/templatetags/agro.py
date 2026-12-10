from django import template
from django.contrib.staticfiles import finders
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
    "personas": '<circle cx="9" cy="8" r="3.5"/><path d="M2 20c0-3.5 3-5.5 7-5.5s7 2 7 5.5"/><path d="M16 4.5a3.5 3.5 '
                '0 010 7M18 14.8c2.4.6 4 2.3 4 5.2"/>',
    "lapiz": '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="M14 6l4 4"/>',
    "check": '<path d="M4 12l5 5L20 6"/>',
    "hoja": '<path d="M5 19C5 9 11 4 20 4c0 9-5 15-15 15z"/><path d="M5 19l8-8"/>',
    "mas": '<circle cx="12" cy="12" r="9"/><path d="M12 8v8M8 12h8"/>',
    "brote": '<path d="M12 21v-9"/><path d="M12 12C12 7 8 5 4 5c0 4 3 7 8 7z"/><path d="M12 14c0-4 3-6 8-6 0 4-3 6-8 '
             '6z"/>',
    "mapa": '<path d="M3 6l6-2 6 2 6-2v14l-6 2-6-2-6 2z"/><path d="M9 4v14M15 6v14"/>',
    "campana": '<path d="M6 16V11a6 6 0 0112 0v5l2 2H4z"/><path d="M10 21h4"/>',
    "chat": '<path d="M4 5h16v11H9l-5 4z"/><path d="M8 9h8M8 12h5"/>',
    "grafico": '<path d="M4 20V4"/><path d="M4 20h16"/><path d="M8 16v-5M12 16V8M16 16v-8"/>',
    "menu": '<path d="M4 7h16M4 12h16M4 17h16"/>',
    "cerrar": '<path d="M6 6l12 12M18 6L6 18"/>',
    "flecha": '<path d="M5 12h14M13 6l6 6-6 6"/>',
    "atras": '<path d="M15 6l-6 6 6 6"/>',
    "billete": '<rect x="2.5" y="6" width="19" height="12" rx="2"/><circle cx="12" cy="12" r="2.5"/><path d="M6 10v4M18 10v4"/>',
    "descarga": '<path d="M12 4v11M7 10l5 5 5-5"/><path d="M5 20h14"/>',
    "lupa": '<circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/>',
    "whatsapp": '<path d="M4 20l1.3-3.9A8 8 0 1 1 8 19z"/><path d="M9.5 9.5c.3 1.6 1.4 3.2 3 4.1l1.2-1 2 .8-.4 1.6c-3 '
                '.2-6.6-3.2-6.6-6.4l1.6-.4.8 2z"/>',
    "lista": '<path d="M8 6h13M8 12h13M8 18h13"/><circle cx="4" cy="6" r="1"/><circle cx="4" cy="12" r="1"/><circle '
             'cx="4" cy="18" r="1"/>',
    "escudo": '<path d="M12 3l7 3v6c0 5-3.5 8-7 9-3.5-1-7-4-7-9V6l7-3z"/><path d="M12 9v4M12 16h.01"/>',
    "calendario": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 10h18"/>',
    "papelera": '<polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path '
                'd="M10 11v6M14 11v6"/><path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/>',
    "camara": '<path d="M4 8h3l2-3h6l2 3h3a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1z"/><circle '
              'cx="12" cy="13.5" r="3.5"/>',
}


@register.filter
def emoji(cultivo):
    slug = getattr(cultivo, "slug", cultivo) or ""
    return EMOJIS.get(str(slug), "🌱")


@register.simple_tag
def icono(nombre):
    trazo = ICONOS.get(nombre, ICONOS["hoja"])
    return mark_safe(
        '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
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


TRANSPARENTES = (".png", ".webp", ".svg")  # fotos sin fondo (recortadas)

# Cultivos con ilustración propia en static/img/cultivos/<slug>.svg
ILUSTRADOS = set(EMOJIS)


def _foto_estatica(slug):
    """Foto real del cultivo (fondo transparente) en static/img/cultivos/fotos/<slug>.webp, si existe."""
    ruta = f"img/cultivos/fotos/{slug}.webp"
    return static(ruta) if slug and finders.find(ruta) else ""


def imagenes_etapas(cultivo):
    """{orden: url} con la imagen de cada etapa del cultivo.

    Prioridad: imagen subida por el agrónomo → foto en static/img/etapas/<slug>/<orden>.webp.
    Una etapa sin ninguna de las dos no aparece (la plantilla usa la foto del cultivo).
    """
    from apps.catalogo.models import Etapa

    slug = getattr(cultivo, "slug", "")
    fotos = {}
    for orden in range(1, 13):
        ruta = f"img/etapas/{slug}/{orden}.webp"
        if slug and finders.find(ruta):
            fotos[orden] = static(ruta)
    for e in Etapa.objects.filter(cultivo=cultivo).exclude(imagen=""):
        fotos[e.orden] = e.imagen.url
    return fotos


@register.filter
def cultivo_img(cultivo):
    """Imagen pequeña del cultivo (íconos del selector y de las ofertas): siempre la
    ilustración; si no hay, la foto subida; si tampoco, "" (se usa el emoji)."""
    slug = getattr(cultivo, "slug", "")
    if slug in ILUSTRADOS:
        return static(f"img/cultivos/{slug}.svg")
    imagen = getattr(cultivo, "imagen", None)
    return imagen.url if imagen else ""


@register.simple_tag
def cultivo_figura(cultivo, perezosa=True):
    """Figura grande del cultivo (portada y tarjetas).

    Prioridad: foto subida desde el sistema → foto en static/img/cultivos/fotos/
    → ilustración → emoji.
    - Fotos con fondo transparente (PNG/WebP/SVG): se apoyan en el suelo con su
      propia sombra y tienen una animación de "asentarse" (no flotan).
    - Foto JPG: se muestra a lo ancho (una foto rectangular no puede flotar).
    - Ilustración: flota sobre su sombra.
    perezosa=False carga la imagen enseguida (portada: se ve apenas se elige).
    """
    carga = "lazy" if perezosa else "eager"
    imagen = getattr(cultivo, "imagen", None)
    slug = getattr(cultivo, "slug", "")
    if imagen and imagen.name.lower().endswith(TRANSPARENTES):
        foto = imagen.url
    else:
        # Una foto recortada (sin fondo) se ve mejor que una JPG con fondo.
        foto = _foto_estatica(slug)
        if not foto and imagen:
            return format_html('<img class="foto-cubre" src="{}" alt="" loading="{}">', imagen.url, carga)
    if foto:
        return format_html(
            '<span class="flotante flotante-foto"><img class="fruto fruto-foto" src="{}" alt="" loading="{}"></span>',
            foto,
            carga,
        )
    if slug in ILUSTRADOS:
        return format_html(
            '<span class="flotante"><img class="fruto" src="{}" alt="" width="200" height="200" loading="{}"></span>'
            '<span class="sombra-suelo" aria-hidden="true"></span>',
            static(f"img/cultivos/{slug}.svg"),
            carga,
        )
    return format_html(
        '<span class="flotante"><span class="fruto fruto-emoji">{}</span></span>'
        '<span class="sombra-suelo" aria-hidden="true"></span>',
        emoji(cultivo),
    )


# --- Fotos del cultivo y de sus etapas en todo el sistema ---------------------------------


def _foto_etapa_estatica(slug, orden):
    ruta = f"img/etapas/{slug}/{orden}.webp"
    return static(ruta) if slug and orden and finders.find(ruta) else ""


@register.filter
def cultivo_foto(cultivo):
    """URL de la mejor imagen del cultivo: foto subida → foto del sistema → ilustración → ""."""
    if not cultivo:
        return ""
    imagen = getattr(cultivo, "imagen", None)
    slug = getattr(cultivo, "slug", "")
    if imagen and imagen.name.lower().endswith(TRANSPARENTES):
        return imagen.url
    # Foto recortada del sistema → foto subida con fondo (JPG) → ilustración.
    return (
        _foto_estatica(slug)
        or (imagen.url if imagen else "")
        or (static(f"img/cultivos/{slug}.svg") if slug in ILUSTRADOS else "")
    )


@register.simple_tag
def cultivo_mini(cultivo, clase=""):
    """Foto pequeña del cultivo para poner junto a su nombre (o el emoji si no tiene foto)."""
    src = cultivo_foto(cultivo)
    if src:
        if not src.lower().split("?")[0].endswith(TRANSPARENTES):
            clase = f"{clase} con-fondo"  # foto rectangular: se recorta en círculo y llena el espacio
        return format_html('<img class="cul-mini {}" src="{}" alt="" loading="lazy">', clase, src)
    return format_html('<span class="cul-mini-emoji {}" aria-hidden="true">{}</span>', clase, emoji(cultivo))


@register.filter
def etapa_foto(etapa):
    """URL de la imagen de una etapa del catálogo: la subida → la del sistema → la del cultivo."""
    if getattr(etapa, "imagen", None):
        return etapa.imagen.url
    cultivo = getattr(etapa, "cultivo", None)
    return _foto_etapa_estatica(getattr(cultivo, "slug", ""), getattr(etapa, "orden", 0)) or cultivo_foto(cultivo)


@register.simple_tag
def foto_etapa(cultivo, orden):
    """URL de la imagen de la etapa `orden` de un cultivo (para etapas copiadas en un ciclo)."""
    if not cultivo:
        return ""
    cache = getattr(cultivo, "_fotos_etapas", None)
    if cache is None:
        cache = cultivo._fotos_etapas = imagenes_etapas(cultivo)
    return cache.get(orden) or cultivo_foto(cultivo)
