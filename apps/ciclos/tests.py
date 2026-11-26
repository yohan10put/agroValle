import io
from datetime import date, timedelta
from unittest import mock

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from apps.catalogo.models import Actividad, Comunidad, Cultivo, Etapa, Zona
from apps.cuentas.models import Usuario

from .models import CicloCultivo, Parcela

INICIO = date(2026, 9, 1)


def crear_cultivo():
    c = Cultivo.objects.create(nombre="Prueba", tipo_inicio="directa")
    e1 = Etapa.objects.create(cultivo=c, orden=1, nombre="Siembra")
    e2 = Etapa.objects.create(cultivo=c, orden=2, nombre="Labores")
    Actividad.objects.create(etapa=e1, nombre="Sembrar", dia_relativo=0, ventana_dias=2)
    Actividad.objects.create(etapa=e2, nombre="Deshierbe", dia_relativo=20, ventana_dias=3)
    Actividad.objects.create(etapa=e2, nombre="Aporque", dia_relativo=40, ventana_dias=3)
    c.publicar()
    return c


class Base(TestCase):
    def setUp(self):
        self.zona = Zona.objects.create(nombre="Z")
        self.com = Comunidad.objects.create(nombre="C", zona=self.zona)
        self.agro = Usuario.objects.create_user("agro", password="x123456", rol="agronomo")
        self.prod = Usuario.objects.create_user(
            "71111111", password="x123456", rol="productor", comunidad=self.com, agronomo=self.agro
        )
        self.parcela = Parcela.objects.create(productor=self.prod, nombre="P", comunidad=self.com, superficie_ha=2)
        self.cultivo = crear_cultivo()

    def nuevo_ciclo(self):
        c = CicloCultivo.objects.create(
            productor=self.prod, cultivo=self.cultivo, parcela=self.parcela, superficie_ha=1,
            fecha_inicio=INICIO, plan=self.cultivo.plan_publicado, version_plan=self.cultivo.version,
        )
        c.generar_calendario()
        return c


class CalendarioTests(Base):
    def test_genera_fechas_desde_el_inicio(self):
        c = self.nuevo_ciclo()
        fechas = list(c.registros.values_list("nombre", "fecha_programada"))
        self.assertEqual(fechas, [
            ("Sembrar", INICIO), ("Deshierbe", INICIO + timedelta(20)), ("Aporque", INICIO + timedelta(40)),
        ])

    def test_confirmar_tarde_corre_las_siguientes(self):
        c = self.nuevo_ciclo()
        deshierbe = c.registros.get(nombre="Deshierbe")
        deshierbe.fecha_real = INICIO + timedelta(27)  # 7 días tarde
        deshierbe.save()
        c.recalcular_fechas()
        self.assertEqual(c.registros.get(nombre="Aporque").fecha_programada, INICIO + timedelta(47))

    def test_confirmar_temprano_no_adelanta(self):
        c = self.nuevo_ciclo()
        r = c.registros.get(nombre="Deshierbe")
        r.fecha_real = INICIO + timedelta(15)
        r.save()
        c.recalcular_fechas()
        self.assertEqual(c.registros.get(nombre="Aporque").fecha_programada, INICIO + timedelta(40))

    def test_atrasada_despues_de_la_ventana(self):
        c = self.nuevo_ciclo()
        r = c.registros.get(nombre="Deshierbe")  # día 20, ventana 3
        self.assertFalse(r.esta_atrasada(INICIO + timedelta(23)))
        self.assertTrue(r.esta_atrasada(INICIO + timedelta(24)))
        self.assertEqual(r.estado(INICIO + timedelta(21)), "toca")


class VersionesTests(Base):
    def test_correccion_no_cambia_ciclo_hasta_aplicarla(self):
        c = self.nuevo_ciclo()
        sembrar = c.registros.get(nombre="Sembrar")
        sembrar.fecha_real = INICIO
        sembrar.save()

        act = Actividad.objects.get(nombre="Aporque")
        act.dia_relativo = 45
        act.save()
        Actividad.objects.create(etapa=act.etapa, nombre="Riego", dia_relativo=50)
        self.cultivo.publicar()

        c.refresh_from_db()
        self.assertTrue(c.hay_plan_nuevo)
        self.assertEqual(c.registros.count(), 3)  # sin cambios todavía

        c.actualizar_plan()
        self.assertFalse(c.hay_plan_nuevo)
        self.assertEqual(c.registros.count(), 4)
        self.assertEqual(c.registros.get(nombre="Aporque").fecha_programada, INICIO + timedelta(45))
        self.assertEqual(c.registros.get(nombre="Sembrar").fecha_real, INICIO)  # se conserva lo hecho


class CultivoNuevoTests(Base):
    def test_crea_cultivo(self):
        self.client.force_login(self.agro)
        r = self.client.post(reverse("agronomo:cultivo_nuevo"), {"nombre": "Haba", "tipo_inicio": "directa"})
        c = Cultivo.objects.get(nombre="Haba")
        self.assertRedirects(r, reverse("agronomo:cultivo", args=[c.pk]))

    def test_nombre_repetido_avisa_sin_error(self):
        self.client.force_login(self.agro)
        for nombre in ("prueba", " Prueba ", "Prúeba"):
            r = self.client.post(reverse("agronomo:cultivo_nuevo"), {"nombre": nombre, "tipo_inicio": "directa"})
            self.assertEqual(r.status_code, 200, nombre)
            self.assertContains(r, "Ya existe el cultivo")
        self.assertEqual(Cultivo.objects.count(), 1)

    def test_variedad_repetida_se_muestra_junto_al_campo(self):
        from apps.catalogo.models import Variedad

        Variedad.objects.create(cultivo=self.cultivo, nombre="Blanco")
        self.client.force_login(self.agro)
        url = reverse("agronomo:variedad_nueva", args=[self.cultivo.pk])
        r = self.client.post(url, {"nombre": "BLANCO"})
        self.assertContains(r, "ya existe en este cultivo")
        self.assertContains(r, 'aria-invalid="true"')
        r = self.client.post(url, {"nombre": ""})
        self.assertContains(r, 'class="err"')
        self.assertRedirects(self.client.get(url), reverse("agronomo:cultivo", args=[self.cultivo.pk]))
        self.assertEqual(Variedad.objects.count(), 1)

    def test_fechas_fuera_de_rango_avisan(self):
        self.client.force_login(self.prod)
        r = self.client.post(
            reverse("productor:empezar", args=[self.cultivo.slug]),
            {"parcela": self.parcela.pk, "superficie_ha": "1", "fecha_inicio": "0001-01-01"},
        )
        self.assertContains(r, "hace más de un año")
        self.assertContains(r, "data-resumen-errores")
        c = self.nuevo_ciclo()
        r = self.client.post(
            reverse("productor:cosecha", args=[c.pk]), {"fecha_cosecha": "2020-01-01", "rendimiento_kg": "100"}
        )
        self.assertContains(r, "antes del inicio del ciclo")

    def test_editar_conserva_su_nombre(self):
        self.client.force_login(self.agro)
        r = self.client.post(
            reverse("agronomo:cultivo_editar", args=[self.cultivo.pk]), {"nombre": "Prueba", "tipo_inicio": "trasplante"}
        )
        self.assertEqual(r.status_code, 302)


class VistasTests(Base):
    def test_productor_empieza_y_confirma(self):
        self.client.force_login(self.prod)
        url = reverse("productor:empezar", args=[self.cultivo.slug])
        r = self.client.post(url, {"parcela": self.parcela.pk, "superficie_ha": "1.5", "fecha_inicio": "2026-09-01"})
        ciclo = CicloCultivo.objects.get()
        self.assertRedirects(r, reverse("productor:ciclo", args=[ciclo.pk]))
        self.assertEqual(ciclo.registros.count(), 3)

        reg = ciclo.registros.get(nombre="Sembrar")
        with mock.patch("apps.ciclos.forms.hoy", return_value=date(2026, 9, 10)):
            r = self.client.post(
                reverse("productor:actividad", args=[ciclo.pk, reg.pk]),
                {"fecha_real": "2026-09-05", "observacion": "Bien", "gasto_bs": "120"},
            )
        self.assertEqual(r.status_code, 302)
        reg.refresh_from_db()
        self.assertEqual(reg.fecha_real, date(2026, 9, 5))
        self.assertEqual(ciclo.registros.get(nombre="Deshierbe").fecha_programada, date(2026, 9, 25))

    def test_mensaje_confirmada_vs_corregida(self):
        c = self.nuevo_ciclo()
        reg = c.registros.get(nombre="Sembrar")
        url = reverse("productor:actividad", args=[c.pk, reg.pk])
        self.client.force_login(self.prod)
        with mock.patch("apps.ciclos.forms.hoy", return_value=date(2026, 9, 10)):
            r = self.client.post(url, {"fecha_real": "2026-09-01"}, follow=True)
            self.assertContains(r, "Actividad confirmada.")
            r = self.client.post(url, {"fecha_real": "2026-09-02"}, follow=True)
            self.assertContains(r, "Registro corregido.")

    def test_envio_desde_app_js_responde_json_sin_perder_el_mensaje(self):
        c = self.nuevo_ciclo()
        reg = c.registros.get(nombre="Sembrar")
        self.client.force_login(self.prod)
        with mock.patch("apps.ciclos.forms.hoy", return_value=date(2026, 9, 10)):
            r = self.client.post(
                reverse("productor:actividad", args=[c.pk, reg.pk]),
                {"fecha_real": "2026-09-01"},
                HTTP_X_SIN_CONEXION="1",
            )
        self.assertEqual(r.json(), {"redirigir": reverse("productor:ciclo", args=[c.pk])})
        # El mensaje sigue pendiente y se muestra en la página de destino
        self.assertContains(self.client.get(reverse("productor:ciclo", args=[c.pk])), "Actividad confirmada.")

    def test_formulario_de_cosecha_trae_la_fecha_de_hoy(self):
        c = self.nuevo_ciclo()
        self.client.force_login(self.prod)
        with mock.patch("apps.ciclos.forms.hoy", return_value=date(2027, 1, 5)):
            r = self.client.get(reverse("productor:cosecha", args=[c.pk]))
        self.assertContains(r, 'value="2027-01-05"')

    def test_superficie_no_mayor_a_la_parcela(self):
        self.client.force_login(self.prod)
        r = self.client.post(
            reverse("productor:empezar", args=[self.cultivo.slug]),
            {"parcela": self.parcela.pk, "superficie_ha": "5", "fecha_inicio": "2026-09-01"},
        )
        self.assertEqual(r.status_code, 200)
        self.assertFalse(CicloCultivo.objects.exists())

    def test_otro_productor_no_ve_el_ciclo(self):
        c = self.nuevo_ciclo()
        otro = Usuario.objects.create_user("72222222", password="x123456", rol="productor")
        self.client.force_login(otro)
        self.assertEqual(self.client.get(reverse("productor:ciclo", args=[c.pk])).status_code, 403)

    def test_agronomo_asignado_ve_el_ciclo_y_atrasos(self):
        c = self.nuevo_ciclo()
        self.client.force_login(self.agro)
        self.assertEqual(self.client.get(reverse("productor:ciclo", args=[c.pk])).status_code, 200)
        r = self.client.get(reverse("agronomo:inicio"))
        self.assertContains(r, "atrasada")  # el ciclo empezó en el pasado

    def test_productor_no_entra_al_panel(self):
        self.client.force_login(self.prod)
        self.assertEqual(self.client.get(reverse("panel:inicio")).status_code, 403)
        self.assertEqual(self.client.get(reverse("agronomo:cultivos")).status_code, 403)


class RecorridoPantallasTests(TestCase):
    """Abre todas las pantallas con los datos de ejemplo para detectar errores de plantilla."""

    @classmethod
    def setUpTestData(cls):
        call_command("cargar_datos_iniciales", "--demo", stdout=io.StringIO())

    def test_pantallas(self):
        papa = Cultivo.objects.get(nombre="Papa")
        prod = Usuario.objects.get(username="71234567")

        for url in ["/", f"/cultivos/{papa.slug}/", "/ofertas/", "/aviso-legal/", "/cuentas/entrar/", "/cuentas/registro/",
                    "/manifest.webmanifest", "/sw.js"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)

        self.client.force_login(prod)
        self.client.post(reverse("productor:empezar", args=[papa.slug]),
                         {"parcela": prod.parcelas.first().pk, "superficie_ha": "1", "fecha_inicio": "2026-08-01"})
        ciclo = prod.ciclos.get()
        reg = ciclo.registros.first()
        for url in ["/mi/", "/mi/parcelas/", "/mi/parcelas/nueva/", "/mi/cultivos/", f"/mi/cultivos/{papa.slug}/empezar/",
                    f"/mi/ciclos/{ciclo.pk}/", f"/mi/ciclos/{ciclo.pk}/actividad/{reg.pk}/",
                    f"/mi/ciclos/{ciclo.pk}/cosecha/", "/mi/historial/", "/consultas/", "/consultas/nueva/",
                    f"/consultas/nueva/?registro={reg.pk}", "/alertas/", "/avisos/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)
        paginas = self.client.get("/mi/sin-conexion/paginas.json").json()["urls"]
        self.assertIn(f"/mi/ciclos/{ciclo.pk}/actividad/{reg.pk}/", paginas)
        self.client.post("/consultas/nueva/", {"asunto": "Duda", "texto": "¿Cuándo aporco?", "ciclo": ciclo.pk})
        consulta = prod.consultas.get()

        self.client.force_login(Usuario.objects.get(username="agronomo"))
        for url in ["/agronomo/", "/agronomo/productores/nuevo/", f"/agronomo/productores/{prod.pk}/",
                    "/agronomo/cultivos/", f"/agronomo/cultivos/{papa.pk}/", f"/agronomo/cultivos/{papa.pk}/editar/",
                    f"/agronomo/cultivos/{papa.pk}/etapas/nueva/", f"/agronomo/cultivos/{papa.pk}/actividades/nueva/",
                    f"/mi/ciclos/{ciclo.pk}/", "/consultas/", f"/consultas/{consulta.pk}/", "/alertas/",
                    "/alertas/nueva/", "/avisos/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)

        self.client.force_login(Usuario.objects.get(username="admin"))
        zona = Zona.objects.first()
        for url in ["/panel/", "/panel/agronomos/", "/panel/agronomos/nuevo/", "/panel/productores/",
                    f"/panel/productores/{prod.pk}/", "/panel/zonas/", f"/panel/zonas/{zona.pk}/",
                    "/panel/revision/", f"/panel/revision/{papa.pk}/", "/admin/", "/panel/reportes/",
                    f"/panel/reportes/?zona={zona.pk}", "/panel/reportes/ciclos.csv", "/alertas/nueva/",
                    "/consultas/", f"/consultas/{consulta.pk}/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)
