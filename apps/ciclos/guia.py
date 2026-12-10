"""Datos clave que se muestran al productor según la tarea que le toca.

Cada cultivo tiene fichas cortas. Se elige la ficha cuyas palabras clave aparecen
en el nombre de la actividad; si ninguna coincide, se usa la ficha general del
cultivo (``"general"``). Para agregar otro cultivo basta con sumar su slug aquí.
"""
import unicodedata

GUIAS = {
    "papa": [
        {
            "claves": ["suelo", "arado", "rastra", "terreno", "surco"],
            "titulo": "El suelo para la papa",
            "datos": [
                "Lo mejor es un suelo franco arenoso: suelto, bien drenado y con abono.",
                "pH ideal entre 5,5 y 6,0. Si el suelo es más alcalino aparece más la sarna común.",
                "Arar de 20 a 30 cm y mezclar abono orgánico o compost 4 a 6 semanas antes de sembrar.",
                "En suelo arcilloso o que se encharca, siembre en camellones (surcos altos).",
                "No siembre donde hubo tomate, pimentón u otra solanácea; rote con frijol o haba.",
                "Saque piedras y terrones y deje el terreno parejo.",
            ],
            "cifras": [("Profundidad de arado", "20–30 cm"), ("pH ideal", "5,5–6,0"), ("Abonar antes", "4–6 semanas")],
        },
        {
            "claves": ["semilla"],
            "titulo": "La semilla de papa",
            "datos": [
                "Use tubérculos sanos y de tamaño parejo: así las plantas crecen iguales.",
                "Si corta la semilla, que cada trozo tenga ojos (brotes) y todos sean del mismo tamaño.",
                "Corte solo semilla joven; cortarla la envejece.",
                "Desinfecte los trozos para evitar hongos y bacterias que pudren la semilla.",
                "Guarde la semilla en lugar fresco, entre 7 y 10 °C.",
            ],
            "cifras": [("Guardar a", "7–10 °C")],
        },
        {
            "claves": ["siembra", "sembrar", "plantar"],
            "titulo": "Cómo sembrar la papa",
            "datos": [
                "Siembre 2 a 4 semanas después de la última helada, con el suelo a 7 °C o más.",
                "Entierre la semilla a 6–8 cm (hasta 10 cm en suelo arenoso).",
                "Deje 75 a 90 cm entre surcos y 22 a 30 cm entre semillas.",
                "Suelo muy mojado pudre la semilla; suelo muy seco retrasa la salida de las plantas.",
            ],
            "cifras": [("Profundidad", "6–8 cm"), ("Entre surcos", "75–90 cm"), ("Entre semillas", "22–30 cm")],
        },
        {
            "claves": ["riego", "regar", "agua"],
            "titulo": "El riego de la papa",
            "datos": [
                "Dé unos 25 mm de agua por semana; en suelo arenoso hasta 50 mm.",
                "Mantenga la humedad pareja: pasar de seco a mojado causa grietas y corazón hueco.",
                "Cuide más el riego después de la floración, sin encharcar.",
                "Mucha agua justo después de sembrar o poca al crecer deja tubérculos deformes.",
                "Cuando las hojas empiezan a secarse al final, deje de regar.",
            ],
            "cifras": [("Agua por semana", "25 mm"), ("Suelo arenoso", "hasta 50 mm")],
        },
        {
            "claves": ["general"],
            "titulo": "Clima ideal para la papa",
            "datos": [
                "De día rinde mejor entre 18 y 29 °C; de noche, entre 13 y 18 °C.",
                "Necesita al menos 6 horas de sol al día; con sombra da papas más pequeñas.",
                "Un cultivo sano y bien cuidado durante todo el ciclo da más y mejores papas.",
            ],
            "cifras": [("Día", "18–29 °C"), ("Noche", "13–18 °C"), ("Sol", "6 h o más")],
        },
    ],
}


def _normal(texto):
    texto = unicodedata.normalize("NFD", texto or "").lower()
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def datos_clave(cultivo_slug, nombre_actividad):
    """Ficha corta para la actividad, o None si el cultivo no tiene guía."""
    fichas = GUIAS.get(cultivo_slug)
    if not fichas:
        return None
    nombre = _normal(nombre_actividad)
    general = None
    for ficha in fichas:
        if ficha["claves"] == ["general"]:
            general = ficha
        elif any(clave in nombre for clave in ficha["claves"]):
            return ficha
    return general
