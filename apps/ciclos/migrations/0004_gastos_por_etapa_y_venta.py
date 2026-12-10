"""Los gastos pasan a ser del ciclo (por etapa y tipo) y el ciclo guarda la venta.

Los gastos ya anotados en una tarea toman el ciclo, la etapa y la fecha de esa
tarea. Las tareas que solo tenían un monto suelto (gasto_bs, sin detalle)
quedan como un gasto «Gasto de la tarea».
"""
import django.db.models.deletion
from django.db import migrations, models

from apps.ciclos.gastos import TIPOS, tipo_de_concepto


def ordenar_gastos(apps, schema_editor):
    Gasto = apps.get_model("ciclos", "GastoActividad")
    Registro = apps.get_model("ciclos", "RegistroActividad")
    for g in Gasto.objects.select_related("registro"):
        r = g.registro
        g.ciclo_id = r.ciclo_id
        g.etapa_orden, g.etapa_nombre = r.etapa_orden, r.etapa_nombre
        g.fecha = r.fecha_real
        g.tipo = tipo_de_concepto(g.concepto)
        g.monto = g.cantidad * g.costo_unitario
        g.save()
    sueltos = Registro.objects.filter(gasto_bs__gt=0, gastos__isnull=True)
    Gasto.objects.bulk_create(
        [
            Gasto(
                ciclo_id=r.ciclo_id, registro=r, etapa_orden=r.etapa_orden, etapa_nombre=r.etapa_nombre,
                tipo="otro", concepto="Gasto de la tarea", cantidad=1, costo_unitario=r.gasto_bs,
                monto=r.gasto_bs, fecha=r.fecha_real,
            )
            for r in sueltos
        ]
    )


class Migration(migrations.Migration):
    # PostgreSQL no permite ALTER TABLE después de mover datos en la misma transacción.
    atomic = False

    dependencies = [("ciclos", "0003_gastos_actividad")]

    operations = [
        migrations.AlterModelOptions(
            name="gastoactividad",
            options={"ordering": ["etapa_orden", "fecha", "id"], "verbose_name": "gasto", "verbose_name_plural": "gastos"},
        ),
        migrations.AddField(
            model_name="gastoactividad",
            name="ciclo",
            field=models.ForeignKey(
                null=True, on_delete=django.db.models.deletion.CASCADE, related_name="gastos", to="ciclos.ciclocultivo"
            ),
        ),
        migrations.AddField(model_name="gastoactividad", name="etapa_orden", field=models.PositiveSmallIntegerField(default=0)),
        migrations.AddField(
            model_name="gastoactividad", name="etapa_nombre",
            field=models.CharField(blank=True, max_length=80, verbose_name="etapa"),
        ),
        migrations.AddField(
            model_name="gastoactividad", name="tipo",
            field=models.CharField(choices=TIPOS, default="otro", max_length=12),
        ),
        migrations.AddField(
            model_name="gastoactividad", name="monto",
            field=models.DecimalField(decimal_places=2, default=0, editable=False, max_digits=12, verbose_name="total (Bs)"),
        ),
        migrations.AddField(model_name="gastoactividad", name="fecha", field=models.DateField(blank=True, null=True)),
        migrations.AlterField(
            model_name="gastoactividad", name="registro",
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="gastos",
                to="ciclos.registroactividad",
            ),
        ),
        migrations.RunPython(ordenar_gastos, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="gastoactividad", name="ciclo",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE, related_name="gastos", to="ciclos.ciclocultivo"
            ),
        ),
        migrations.AddField(
            model_name="ciclocultivo", name="vendido_kg",
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=12, null=True, verbose_name="cantidad vendida (kg)"),
        ),
        migrations.AddField(
            model_name="ciclocultivo", name="precio_venta_kg",
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=10, null=True, verbose_name="precio de venta (Bs por kg)"),
        ),
        migrations.AddField(
            model_name="ciclocultivo", name="fecha_venta",
            field=models.DateField(blank=True, null=True, verbose_name="fecha de venta"),
        ),
    ]
