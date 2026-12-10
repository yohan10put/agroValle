from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from apps.catalogo.contenido_cultivos import CONTENIDO
from apps.catalogo.models import Actividad, Cultivo
from apps.enfermedades.models import Enfermedad


class ActualizarCultivosTests(TestCase):
    def setUp(self):
        call_command("cargar_datos_iniciales", stdout=StringIO())

    def test_deja_los_6_cultivos_completos_y_publicados(self):
        extra = Cultivo.objects.create(nombre="Camote", tipo_inicio="directa")
        papa = Cultivo.objects.get(nombre="Papa")
        zanahoria = Cultivo.objects.get(nombre="Zanahoria")
        Enfermedad.objects.create(
            cultivo=zanahoria, nombre="Pudrición blanda y nematodos del nudo", tipo="plaga",
            gravedad="media", parte_afectada="raiz",
        )
        version_papa = papa.version

        call_command("actualizar_cultivos", stdout=StringIO())

        self.assertFalse(Cultivo.objects.filter(pk=extra.pk).exists())
        self.assertEqual(set(Cultivo.objects.values_list("nombre", flat=True)), set(CONTENIDO))
        # Cada actividad de los 6 cultivos tiene pasos, recomendación y datos clave.
        self.assertFalse(Actividad.objects.filter(datos_clave="").exists())
        self.assertFalse(Actividad.objects.filter(descripcion="").exists())
        papa.refresh_from_db()
        self.assertEqual(papa.nombre_cientifico, "Solanum tuberosum L.")
        self.assertEqual(papa.version, version_papa + 1)
        siembra = next(
            a for e in papa.plan_publicado["etapas"] for a in e["actividades"]
            if a["nombre"] == "Siembra con fertilización de fondo"
        )
        self.assertIn("0,80 m", siembra["datos_clave"])
        # La ficha mezclada se reemplaza por dos fichas correctas.
        nombres = set(zanahoria.enfermedades.values_list("nombre", flat=True))
        self.assertNotIn("Pudrición blanda y nematodos del nudo", nombres)
        self.assertIn("Pudrición blanda bacteriana", nombres)
        self.assertIn("Nematodo del nudo (agallas en la raíz)", nombres)

        # Correrlo otra vez no publica versiones nuevas.
        call_command("actualizar_cultivos", stdout=StringIO())
        papa.refresh_from_db()
        self.assertEqual(papa.version, version_papa + 1)
