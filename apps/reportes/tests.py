from datetime import date

from django.test import TestCase
from django.urls import reverse

from apps.catalogo.models import Actividad, Comunidad, Cultivo, Etapa, Zona
from apps.ciclos.models import CicloCultivo, Parcela
from apps.cuentas.models import Usuario


class ReportesTests(TestCase):
    def setUp(self):
        zona = Zona.objects.create(nombre="Norte")
        com = Comunidad.objects.create(nombre="A", zona=zona)
        self.admin = Usuario.objects.create_user("admin", password="x123456", rol="admin")
        prod = Usuario.objects.create_user("71111111", password="x123456", rol="productor", comunidad=com)
        cultivo = Cultivo.objects.create(nombre="Papa", tipo_inicio="directa", rendimiento_ref_kg_ha=8000)
        e1 = Etapa.objects.create(cultivo=cultivo, orden=1, nombre="Siembra")
        e6 = Etapa.objects.create(cultivo=cultivo, orden=6, nombre="Cosecha")
        e7 = Etapa.objects.create(cultivo=cultivo, orden=7, nombre="Poscosecha")
        Actividad.objects.create(etapa=e1, nombre="Sembrar", dia_relativo=0)
        Actividad.objects.create(etapa=e6, nombre="Corte del follaje", dia_relativo=125)
        Actividad.objects.create(etapa=e6, nombre="Cosecha", dia_relativo=140)
        Actividad.objects.create(etapa=e7, nombre="Selección", dia_relativo=142)
        cultivo.publicar()
        parcela = Parcela.objects.create(productor=prod, nombre="P", comunidad=com, superficie_ha=3)
        self.ciclo = CicloCultivo.objects.create(
            productor=prod, cultivo=cultivo, parcela=parcela, superficie_ha="1.5", fecha_inicio=date(2026, 9, 1),
            plan=cultivo.plan_publicado, version_plan=1,
        )
        self.ciclo.generar_calendario()

    def test_fecha_estimada_usa_la_actividad_de_cosecha(self):
        self.assertEqual(self.ciclo.fecha_cosecha_estimada(), date(2027, 1, 19))  # 1/9 + 140 días
        self.assertEqual(self.ciclo.kg_estimados(), 12000)

    def test_reporte_y_csv(self):
        self.client.force_login(self.admin)
        r = self.client.get(reverse("panel:reportes"))
        self.assertContains(r, "Ene 2027")
        self.assertContains(r, "12\xa0000")  # kg estimados (es-bo separa miles con espacio)
        csv = self.client.get(reverse("panel:exportar_ciclos"))
        self.assertEqual(csv["Content-Type"], "text/csv; charset=utf-8")
        contenido = csv.content.decode("utf-8-sig")
        self.assertIn("Papa", contenido)
        self.assertIn("2027-01-19", contenido)

    def test_solo_admin(self):
        self.client.force_login(Usuario.objects.get(username="71111111"))
        self.assertEqual(self.client.get(reverse("panel:reportes")).status_code, 403)

    def test_rango_de_fechas(self):
        """Desde/hasta: siembras, cosechas esperadas y planilla se limitan a esas fechas."""
        self.client.force_login(self.admin)
        url = reverse("panel:reportes")
        # La siembra (1/9/2026) y su cosecha esperada (19/1/2027) entran en este rango
        r = self.client.get(url, {"desde": "2026-08-01", "hasta": "2027-02-28"})
        self.assertEqual(r.context["n_ciclos"], 1)
        self.assertContains(r, "Ene 2027")
        self.assertContains(r, "siembras en estas fechas")
        # Rango sin esa siembra ni su cosecha
        r = self.client.get(url, {"desde": "2025-01-01", "hasta": "2025-12-31"})
        self.assertEqual(r.context["n_ciclos"], 0)
        self.assertNotContains(r, "Ene 2027")
        # Fechas al revés se ordenan; una fecha inválida se ignora
        r = self.client.get(url, {"desde": "2027-02-28", "hasta": "2026-08-01"})
        self.assertEqual((r.context["desde"], r.context["hasta"]), (date(2026, 8, 1), date(2027, 2, 28)))
        r = self.client.get(url, {"desde": "no-es-fecha"})
        self.assertFalse(r.context["hay_rango"])
        # La planilla respeta el rango
        csv = self.client.get(reverse("panel:exportar_ciclos"), {"desde": "2025-01-01", "hasta": "2025-12-31"})
        self.assertNotIn("Papa", csv.content.decode("utf-8-sig"))
        csv = self.client.get(reverse("panel:exportar_ciclos"), {"desde": "2026-08-01"})
        self.assertIn("Papa", csv.content.decode("utf-8-sig"))
