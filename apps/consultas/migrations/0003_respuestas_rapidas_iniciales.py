"""Respuestas rápidas iniciales del agrónomo (se editan desde el administrador)."""
from django.db import migrations

RESPUESTAS = [
    (
        "Pedir foto cercana",
        "📷",
        "Para darle una recomendación segura necesito ver mejor el problema. ¿Puede enviarme una foto de cerca "
        "de la hoja afectada (por arriba y por abajo) y otra de la planta entera? Si puede, tómelas con buena luz.",
    ),
    (
        "Manejo preventivo",
        "🌿",
        "Mientras lo revisamos, le recomiendo: retire y entierre las hojas o plantas más afectadas, evite regar "
        "por encima de las hojas y revise las plantas vecinas cada 2 o 3 días. No aplique productos sin consultarme.",
    ),
    (
        "Agendar visita",
        "📅",
        "Me gustaría ver la parcela en persona. ¿Qué día de esta semana le queda bien que pase? "
        "Indíqueme también cómo llegar o un punto de referencia.",
    ),
]


def crear(apps, schema_editor):
    RespuestaRapida = apps.get_model("consultas", "RespuestaRapida")
    for orden, (etiqueta, emoji, texto) in enumerate(RESPUESTAS):
        RespuestaRapida.objects.get_or_create(etiqueta=etiqueta, defaults={"emoji": emoji, "texto": texto, "orden": orden})


def borrar(apps, schema_editor):
    apps.get_model("consultas", "RespuestaRapida").objects.filter(etiqueta__in=[r[0] for r in RESPUESTAS]).delete()


class Migration(migrations.Migration):
    dependencies = [("consultas", "0002_respuestas_rapidas")]
    operations = [migrations.RunPython(crear, borrar)]
