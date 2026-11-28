"""Tipos de alerta como tabla propia: separa los combinados y permite crear tipos nuevos.

Las alertas y plantillas guardan el slug del tipo (granizo, sequia y precios siguen siendo
los mismos slugs, ahora con su nombre propio: Granizo, Sequía, Precios).
"""
from django.db import migrations, models

BASE = [
    ("helada", "Helada", "❄️"),
    ("granizo", "Granizo", "🌨️"),
    ("tormenta", "Tormenta", "⛈️"),
    ("plaga", "Plaga", "🐛"),
    ("enfermedad", "Enfermedad", "🍂"),
    ("sequia", "Sequía", "☀️"),
    ("riego", "Riego", "💧"),
    ("precios", "Precios", "💲"),
    ("acopio", "Acopio", "📦"),
    ("feria", "Feria", "🧺"),
    ("otro", "Aviso general", "📢"),
]


def cargar_tipos(apps, schema_editor):
    Tipo = apps.get_model("alertas", "TipoAlerta")
    for orden, (slug, nombre, emoji) in enumerate(BASE):
        Tipo.objects.update_or_create(slug=slug, defaults={"nombre": nombre, "emoji": emoji, "orden": orden})
    # Cualquier valor raro guardado antes se conserva como tipo propio para no perder la etiqueta.
    Alerta = apps.get_model("alertas", "Alerta")
    Plantilla = apps.get_model("alertas", "PlantillaAlerta")
    conocidos = {s for s, _, _ in BASE}
    extra = set(Alerta.objects.values_list("tipo", flat=True)) | set(Plantilla.objects.values_list("tipo", flat=True))
    for slug in sorted(extra - conocidos):
        Tipo.objects.get_or_create(slug=slug, defaults={"nombre": slug.capitalize()[:40], "emoji": "📌", "orden": 100})


class Migration(migrations.Migration):
    dependencies = [("alertas", "0004_quitar_cultivo_unico")]

    operations = [
        migrations.CreateModel(
            name="TipoAlerta",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("nombre", models.CharField(max_length=40, unique=True)),
                ("emoji", models.CharField(default="📌", max_length=16)),
                ("slug", models.SlugField(max_length=40, unique=True)),
                ("orden", models.PositiveSmallIntegerField(default=100)),
            ],
            options={"verbose_name": "tipo de alerta", "verbose_name_plural": "tipos de alerta", "ordering": ["orden", "nombre"]},
        ),
        migrations.AlterField(
            model_name="alerta",
            name="tipo",
            field=models.CharField(help_text="Slug de un TipoAlerta.", max_length=40),
        ),
        migrations.AlterField(model_name="plantillaalerta", name="tipo", field=models.CharField(max_length=40)),
        migrations.RunPython(cargar_tipos, migrations.RunPython.noop),
    ]
