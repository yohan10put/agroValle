from django.db import migrations

ROLES = (
    ("Administrador", "admin", "Acceso completo al panel. No se puede quitar permisos."),
    ("Agrónomo", "agronomo", "Acompaña a los productores de su zona y edita cultivos."),
    ("Productor", "productor", "Siembra, sigue su calendario y vende en el mercado."),
    ("Comprador", "comprador", "Busca ofertas y publica pedidos en el mercado."),
)


def crear(apps, schema_editor):
    RolUsuario = apps.get_model("cuentas", "RolUsuario")
    for nombre, tipo, desc in ROLES:
        if not RolUsuario.objects.filter(sistema=True, tipo=tipo).exists():
            RolUsuario.objects.create(nombre=nombre, tipo=tipo, descripcion=desc, sistema=True, permisos=[])


def borrar(apps, schema_editor):
    apps.get_model("cuentas", "RolUsuario").objects.filter(sistema=True).delete()


class Migration(migrations.Migration):
    dependencies = [("cuentas", "0003_roles")]
    operations = [migrations.RunPython(crear, borrar)]
