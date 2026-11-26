"""Pasa el cultivo único de las alertas guardadas a la lista de cultivos y crea las plantillas rápidas."""
from django.db import migrations

PLANTILLAS = [
    {
        "nombre": "Granizada",
        "emoji": "🌨️",
        "tipo": "granizo",
        "urgencia": "alta",
        "titulo": "Alerta de granizada en las próximas horas",
        "mensaje": (
            "Se pronostican tormentas con granizo en las próximas 48 horas. Cubra plantines y almácigos, "
            "limpie los drenajes y postergue fumigaciones y abonos foliares hasta que pase la tormenta."
        ),
        "dias_vigencia": 3,
        "cultivos": ["tomate", "pimenton", "pepino"],
    },
    {
        "nombre": "Helada nocturna",
        "emoji": "❄️",
        "tipo": "helada",
        "urgencia": "alta",
        "titulo": "Helada nocturna: proteja sus cultivos esta noche",
        "mensaje": (
            "Se esperan temperaturas bajo cero esta madrugada. Riegue por la tarde, cubra los cultivos "
            "sensibles y, si puede, haga humo en los bordes de la parcela antes del amanecer."
        ),
        "dias_vigencia": 3,
        "cultivos": ["papa", "tomate", "pimenton", "pepino"],
    },
    {
        "nombre": "Alerta de plaga",
        "emoji": "🐛",
        "tipo": "plaga",
        "urgencia": "preventiva",
        "titulo": "Alerta de plaga: revise sus parcelas",
        "mensaje": (
            "Se reportó presencia de plaga en la zona. Revise el envés de las hojas y los brotes; si "
            "encuentra daños, consulte a su agrónomo antes de aplicar cualquier producto."
        ),
        "dias_vigencia": 7,
        "cultivos": ["papa", "maiz", "tomate"],
    },
]


def adelante(apps, schema_editor):
    Alerta = apps.get_model("alertas", "Alerta")
    Plantilla = apps.get_model("alertas", "PlantillaAlerta")
    Cultivo = apps.get_model("catalogo", "Cultivo")
    for a in Alerta.objects.exclude(cultivo__isnull=True):
        a.cultivos.add(a.cultivo_id)
    for orden, datos in enumerate(PLANTILLAS):
        datos = dict(datos)
        slugs = datos.pop("cultivos")
        p, creada = Plantilla.objects.get_or_create(nombre=datos["nombre"], defaults={**datos, "orden": orden})
        if creada:
            p.cultivos.set(Cultivo.objects.filter(slug__in=slugs))


def atras(apps, schema_editor):
    Alerta = apps.get_model("alertas", "Alerta")
    Plantilla = apps.get_model("alertas", "PlantillaAlerta")
    for a in Alerta.objects.prefetch_related("cultivos"):
        primero = a.cultivos.order_by("pk").first()
        if primero:
            a.cultivo = primero
            a.save(update_fields=["cultivo"])
    Plantilla.objects.filter(nombre__in=[p["nombre"] for p in PLANTILLAS]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("alertas", "0002_urgencia_cultivos_plantillas"),
        ("catalogo", "0004_zona_comunidad_activa"),
    ]

    operations = [migrations.RunPython(adelante, atras)]
