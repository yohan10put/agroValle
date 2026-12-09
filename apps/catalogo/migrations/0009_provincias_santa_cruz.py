"""Carga las 15 provincias de Santa Cruz y deja en la provincia Vallegrande solo sus 5 municipios reales.

Las comunidades que estaban en una «zona» que no es municipio (p. ej. «la loma») o en un
municipio equivocado pasan al municipio que corresponde, con sus productores y parcelas.
"""

import unicodedata

from django.db import migrations

PROVINCIAS = [
    "Andrés Ibáñez", "Ángel Sandóval", "Chiquitos", "Cordillera", "Florida", "Germán Busch", "Guarayos",
    "Ichilo", "Ignacio Warnes", "José Miguel de Velasco", "Manuel María Caballero", "Ñuflo de Chávez",
    "Obispo Santistevan", "Sara", "Vallegrande",
]
MUNICIPIOS = ["Vallegrande", "El Trigal", "Moro Moro", "Postrer Valle", "Pucará"]


def clave(texto):
    t = unicodedata.normalize("NFD", texto or "").encode("ascii", "ignore").decode().lower()
    t = t.replace("(centro)", "").strip()
    return t[3:] if t.startswith("el ") else t


def pasar(com, destino, Comunidad, Usuario, Parcela):
    """Mueve la comunidad al municipio destino; si ya hay una igual, las une."""
    igual = next((c for c in Comunidad.objects.filter(zona=destino) if clave(c.nombre) == clave(com.nombre)), None)
    if igual and igual.pk != com.pk:
        Usuario.objects.filter(comunidad=com).update(comunidad=igual)
        Parcela.objects.filter(comunidad=com).update(comunidad=igual)
        com.delete()
    else:
        com.zona = destino
        com.save(update_fields=["zona"])


def acomodar(apps, schema_editor):
    Departamento = apps.get_model("catalogo", "Departamento")
    Provincia = apps.get_model("catalogo", "Provincia")
    Zona = apps.get_model("catalogo", "Zona")
    Comunidad = apps.get_model("catalogo", "Comunidad")
    Usuario = apps.get_model("cuentas", "Usuario")
    Parcela = apps.get_model("ciclos", "Parcela")

    dep, _ = Departamento.objects.get_or_create(nombre="Santa Cruz")
    for nombre in PROVINCIAS:
        Provincia.objects.get_or_create(departamento=dep, nombre=nombre)
    valle = Provincia.objects.get(departamento=dep, nombre="Vallegrande")

    if not Zona.objects.exists():
        return  # base nueva: los municipios los crea cargar_datos_iniciales

    municipios = {}
    for nombre in MUNICIPIOS:
        z = next((z for z in Zona.objects.all() if clave(z.nombre) == clave(nombre)), None)
        if z is None:
            z = Zona.objects.create(nombre=nombre, provincia=valle)
        elif z.provincia_id != valle.pk:
            z.provincia = valle
            z.save(update_fields=["provincia"])
        municipios[clave(nombre)] = z

    # «la loma» no es un municipio: es una comunidad del municipio Vallegrande.
    for z in Zona.objects.filter(provincia=valle).exclude(pk__in=[m.pk for m in municipios.values()]):
        for com in Comunidad.objects.filter(zona=z):
            if clave(com.nombre) == clave("Vallegrande") and clave(z.nombre) != clave("Vallegrande"):
                com.nombre = z.nombre.strip().title()  # se había cargado al revés
                com.save(update_fields=["nombre"])
            pasar(com, municipios[clave("Vallegrande")], Comunidad, Usuario, Parcela)
        # Avisos u otros registros que apuntaban a esta zona pasan al municipio Vallegrande.
        for modelo in apps.get_models():
            for campo in modelo._meta.many_to_many:
                if campo.related_model is Zona:
                    for obj in modelo.objects.filter(**{campo.name: z}):
                        getattr(obj, campo.name).add(municipios[clave("Vallegrande")])
        z.delete()

    # Comunidades con el nombre de otro municipio van a ese municipio (p. ej. «pucara» en El Trigal).
    for com in list(Comunidad.objects.filter(zona__in=municipios.values())):
        destino = municipios.get(clave(com.nombre))
        if destino and destino.pk != com.zona_id:
            pasar(com, destino, Comunidad, Usuario, Parcela)


class Migration(migrations.Migration):
    dependencies = [
        ("catalogo", "0008_departamentos_provincias"),
        ("cuentas", "0004_roles_sistema"),
        ("ciclos", "0002_initial"),
    ]

    operations = [migrations.RunPython(acomodar, migrations.RunPython.noop)]
