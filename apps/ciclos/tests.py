import io
from datetime import date, timedelta
from unittest import mock

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from apps.catalogo.models import Actividad, Comunidad, Cultivo, Etapa, Zona
from apps.cuentas.models import Usuario

from .forms import leer_gastos
from .gastos import cuentas_del_ciclo, tipo_de_concepto
from .models import CicloCultivo, GastoActividad, Parcela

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


class EtapasConstructorTests(Base):
    """Constructor de etapas: se agregan una por una (nombre, información e imagen)."""

    def setUp(self):
        super().setUp()
        self.c = Cultivo.objects.create(nombre="Haba", tipo_inicio="directa")
        self.url = reverse("agronomo:etapas", args=[self.c.pk])
        self.client.force_login(self.agro)

    def test_agrega_etapas_en_orden_y_con_imagen(self):
        import tempfile

        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.test import override_settings

        from io import BytesIO

        from PIL import Image

        buf = BytesIO()
        Image.new("RGB", (4, 4), (13, 122, 95)).save(buf, "PNG")
        gif = buf.getvalue()
        with tempfile.TemporaryDirectory() as tmp, override_settings(MEDIA_ROOT=tmp):
            r = self.client.post(self.url, {
                "nombre": "Siembra", "descripcion": "Surcos a 60 cm.", "duracion_dias": "20", "accion": "otra",
                "imagen": SimpleUploadedFile("s.png", gif, content_type="image/png"),
            })
            self.assertRedirects(r, self.url + "#nueva-etapa", fetch_redirect_response=False)
            r = self.client.post(
                self.url,
                {
                    "nombre": "Floración",
                    "descripcion": "",
                    "duracion_dias": "30",
                    "margen_dias": "10",
                    "accion": "terminar",
                },
            )
            self.assertRedirects(r, reverse("agronomo:cultivo", args=[self.c.pk]), fetch_redirect_response=False)
            etapas = list(self.c.etapas.all())
            self.assertEqual([(e.orden, e.nombre) for e in etapas], [(1, "Siembra"), (2, "Floración")])
            self.assertTrue(etapas[0].imagen)
            self.assertContains(self.client.get(self.url), "Siguiente etapa")

    def test_editar_no_cambia_el_orden(self):
        e1 = Etapa.objects.create(cultivo=self.c, orden=1, nombre="Siembra")
        Etapa.objects.create(cultivo=self.c, orden=2, nombre="Cosecha")
        self.assertContains(self.client.get(self.url + f"?editar={e1.pk}"), "Editar etapa")
        self.client.post(
            self.url,
            {
                "editar": e1.pk,
                "nombre": "Siembra directa",
                "descripcion": "x",
                "duracion_dias": "20",
                "accion": "otra",
            },
        )
        e1.refresh_from_db()
        self.assertEqual((e1.orden, e1.nombre), (1, "Siembra directa"))
        self.assertEqual(self.c.etapas.count(), 2)

    def test_subir_y_bajar(self):
        Etapa.objects.create(cultivo=self.c, orden=1, nombre="A")
        b = Etapa.objects.create(cultivo=self.c, orden=2, nombre="B")
        self.client.post(self.url, {"accion": "subir", "etapa": b.pk})
        self.assertEqual(list(self.c.etapas.values_list("nombre", flat=True)), ["B", "A"])
        self.client.post(self.url, {"accion": "bajar", "etapa": b.pk})
        self.assertEqual(list(self.c.etapas.values_list("nombre", flat=True)), ["A", "B"])

    def test_nombre_obligatorio(self):
        r = self.client.post(self.url, {"nombre": "", "accion": "otra"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.c.etapas.count(), 0)

    def test_publicado_vuelve_a_borrador_al_agregar(self):
        self.c.estado = Cultivo.Estado.PUBLICADO
        self.c.save()
        self.client.post(self.url, {"nombre": "Siembra", "duracion_dias": "20", "accion": "otra"})
        self.c.refresh_from_db()
        self.assertEqual(self.c.estado, "borrador")


class EtapaVerEditarTests(Base):
    """Desde la ficha del cultivo, cada etapa se puede ver o editar."""

    def setUp(self):
        super().setUp()
        self.c = Cultivo.objects.create(nombre="Haba", tipo_inicio="directa")
        self.e1 = Etapa.objects.create(cultivo=self.c, orden=1, nombre="Siembra", descripcion="Surcos")
        self.e2 = Etapa.objects.create(cultivo=self.c, orden=2, nombre="Cosecha")
        self.a = Actividad.objects.create(etapa=self.e1, nombre="Sembrar", dia_relativo=0)
        self.client.force_login(self.agro)

    def test_ficha_lista_etapas_con_ver_y_editar(self):
        r = self.client.get(reverse("agronomo:cultivo", args=[self.c.pk]))
        self.assertContains(r, reverse("agronomo:etapa_ver", args=[self.c.pk, self.e1.pk]))
        self.assertContains(r, reverse("agronomo:etapa_editar", args=[self.c.pk, self.e2.pk]))

    def test_ver_etapa_muestra_info_actividades_y_siguiente(self):
        r = self.client.get(reverse("agronomo:etapa_ver", args=[self.c.pk, self.e1.pk]))
        self.assertContains(r, "Surcos")
        self.assertContains(r, "Sembrar")
        self.assertContains(r, "etapa 1 de 2")
        self.assertContains(r, reverse("agronomo:etapa_ver", args=[self.c.pk, self.e2.pk]))

    def test_etapa_sin_duracion_avisa_que_falta(self):
        r = self.client.get(reverse("agronomo:etapa_editar", args=[self.c.pk, self.e2.pk]))
        self.assertContains(r, "Falta la duración de esta etapa")
        self.e2.duracion_dias = 20
        self.e2.save()
        r = self.client.get(reverse("agronomo:etapa_editar", args=[self.c.pk, self.e2.pk]))
        self.assertNotContains(r, "Falta la duración de esta etapa")

    def test_editar_etapa_vuelve_a_verla(self):
        url = reverse("agronomo:etapa_editar", args=[self.c.pk, self.e2.pk])
        r = self.client.post(url, {"nombre": "Cosecha y secado", "descripcion": "Al sol", "duracion_dias": "15"})
        self.assertRedirects(r, reverse("agronomo:etapa_ver", args=[self.c.pk, self.e2.pk]))
        self.e2.refresh_from_db()
        self.assertEqual((self.e2.nombre, self.e2.orden), ("Cosecha y secado", 2))

    def test_actividad_guardada_vuelve_a_su_etapa(self):
        r = self.client.post(
            reverse("agronomo:actividad_editar", args=[self.c.pk, self.a.pk]),
            {"etapa": self.e1.pk, "nombre": "Sembrar haba", "dia_relativo": 0, "ventana_dias": 3, "orden": 1},
        )
        self.assertRedirects(r, reverse("agronomo:etapa_ver", args=[self.c.pk, self.e1.pk]))

    def test_eliminar_actividad_desde_la_etapa_vuelve_a_ella(self):
        r = self.client.post(
            reverse("agronomo:eliminar", args=[self.c.pk, "actividad", self.a.pk]), {"volver": f"etapa-{self.e1.pk}"}
        )
        self.assertRedirects(r, reverse("agronomo:etapa_ver", args=[self.c.pk, self.e1.pk]))
        self.assertFalse(Actividad.objects.filter(pk=self.a.pk).exists())


class CultivoNuevoTests(Base):
    @staticmethod
    def datos(*etapas, **extra):
        d = {"nombre": "Haba", "nombre_cientifico": "Vicia faba", "tipo_inicio": "directa",
             "etapas-TOTAL_FORMS": str(len(etapas)), "etapas-INITIAL_FORMS": "0",
             "etapas-MIN_NUM_FORMS": "1", "etapas-MAX_NUM_FORMS": "40"}
        for i, (nombre, info) in enumerate(etapas):
            d[f"etapas-{i}-nombre"] = nombre
            d[f"etapas-{i}-descripcion"] = info
            if nombre:  # una tarjeta vacía (quitada) no lleva datos
                d[f"etapas-{i}-duracion_dias"] = str(30 + i)
        d.update(extra)
        return d

    def test_crea_cultivo_con_sus_etapas_en_una_pantalla(self):
        self.client.force_login(self.agro)
        self.assertContains(self.client.get(reverse("agronomo:cultivo_nuevo")), "Primera etapa")
        # La tercera tarjeta se quitó (vacía): se ignora.
        r = self.client.post(reverse("agronomo:cultivo_nuevo"),
                             self.datos(("Siembra", "Surcos a 60 cm"), ("Floración", ""), ("", "")))
        c = Cultivo.objects.get(nombre="Haba")
        self.assertRedirects(r, reverse("agronomo:cultivo", args=[c.pk]))
        self.assertEqual(c.nombre_cientifico, "Vicia faba")
        self.assertEqual([(e.orden, e.nombre) for e in c.etapas.all()], [(1, "Siembra"), (2, "Floración")])

    def test_duracion_es_obligatoria_y_se_publica_con_el_margen(self):
        self.client.force_login(self.agro)
        d = self.datos(("Siembra", "Surcos"))
        del d["etapas-0-duracion_dias"]
        r = self.client.post(reverse("agronomo:cultivo_nuevo"), d)
        self.assertContains(r, "Escriba cuántos días dura la etapa")
        self.assertFalse(Cultivo.objects.filter(nombre="Haba").exists())
        d = self.datos(("Siembra", "Surcos"), ("Floración", ""))
        d["etapas-1-margen_dias"] = "10"
        self.client.post(reverse("agronomo:cultivo_nuevo"), d)
        c = Cultivo.objects.get(nombre="Haba")
        self.assertEqual([(e.duracion_dias, e.margen_dias) for e in c.etapas.all()], [(30, 0), (31, 10)])
        Actividad.objects.create(etapa=c.etapas.get(orden=1), nombre="Sembrar", dia_relativo=0, ventana_dias=2)
        Actividad.objects.create(etapa=c.etapas.get(orden=2), nombre="Revisar flores", dia_relativo=35, ventana_dias=2)
        c.publicar()
        self.assertEqual(c.plan_publicado["etapas"][1]["margen"], 10)

        ciclo = CicloCultivo.objects.create(
            productor=self.prod, cultivo=c, parcela=self.parcela, superficie_ha=1,
            fecha_inicio=INICIO, plan=c.plan_publicado, version_plan=c.version,
        )
        t = ciclo.tiempos_etapas()
        self.assertEqual((t[1]["inicio"], t[1]["fin"]), (INICIO, INICIO + timedelta(days=29)))
        self.assertEqual((t[2]["inicio"], t[2]["limite"]), (INICIO + timedelta(days=30), INICIO + timedelta(days=70)))
        estado = CicloCultivo.estado_etapa
        self.assertEqual(estado(t[2], INICIO + timedelta(days=31), False)["texto"], "Día 2 de 31")
        self.assertEqual(estado(t[2], INICIO + timedelta(days=65), False)["clave"], "tiempo_extra")
        self.assertEqual(estado(t[2], INICIO + timedelta(days=75), False)["clave"], "fuera_margen")
        self.assertEqual(estado(t[2], INICIO + timedelta(days=75), True)["clave"], "terminada")

    def test_sin_etapas_no_crea_el_cultivo(self):
        self.client.force_login(self.agro)
        r = self.client.post(reverse("agronomo:cultivo_nuevo"), self.datos(("", "")))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Cultivo.objects.filter(nombre="Haba").exists())

    def test_nombre_repetido_avisa_sin_error(self):
        self.client.force_login(self.agro)
        for nombre in ("prueba", " Prueba ", "Prúeba"):
            r = self.client.post(reverse("agronomo:cultivo_nuevo"), {"nombre": nombre, "tipo_inicio": "directa"})
            self.assertEqual(r.status_code, 200, nombre)
            self.assertContains(r, "Ya existe el cultivo")
        self.assertEqual(Cultivo.objects.count(), 1)

    def test_variedades_se_ven_pero_no_se_agregan(self):
        """Por ahora el agrónomo no agrega variedades: solo ve las que hay."""
        from apps.catalogo.models import Variedad

        Variedad.objects.create(cultivo=self.cultivo, nombre="Blanco")
        self.client.force_login(self.agro)
        r = self.client.get(reverse("agronomo:cultivo", args=[self.cultivo.pk]))
        self.assertContains(r, "Blanco")
        self.assertNotContains(r, "Agregar variedad")
        r = self.client.post(f"/agronomo/cultivos/{self.cultivo.pk}/variedades/nueva/", {"nombre": "Nueva"})
        self.assertEqual(r.status_code, 404)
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
            reverse("agronomo:cultivo_editar", args=[self.cultivo.pk]),
            {"nombre": "Prueba", "tipo_inicio": "trasplante"},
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
                {
                    "fecha_real": "2026-09-05",
                    "observacion": "Bien",
                    "gasto_concepto": ["Peones", "Semilla", ""],
                    "gasto_cantidad": ["3", "1,5", ""],
                    "gasto_costo": ["80", "20", ""],
                },
            )
        self.assertEqual(r.status_code, 302)
        reg.refresh_from_db()
        self.assertEqual(reg.fecha_real, date(2026, 9, 5))
        # Gastos con su motivo; el total queda en gasto_bs (3 × 80 + 1,5 × 20).
        self.assertEqual([(g.concepto, g.total) for g in reg.gastos.all()], [("Peones", 240), ("Semilla", 30)])
        self.assertEqual(reg.gasto_bs, 270)
        self.assertEqual(ciclo.registros.get(nombre="Deshierbe").fecha_programada, date(2026, 9, 25))

    def test_gasto_sin_motivo_no_se_guarda(self):
        c = self.nuevo_ciclo()
        reg = c.registros.get(nombre="Sembrar")
        self.client.force_login(self.prod)
        with mock.patch("apps.ciclos.forms.hoy", return_value=date(2026, 9, 10)):
            r = self.client.post(
                reverse("productor:actividad", args=[c.pk, reg.pk]),
                {"fecha_real": "2026-09-01", "gasto_concepto": [""], "gasto_cantidad": ["2"], "gasto_costo": ["50"]},
            )
        self.assertContains(r, "escriba en qué gastó")
        reg.refresh_from_db()
        self.assertIsNone(reg.fecha_real)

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

    def test_ciclo_muestra_la_actividad_actual_con_su_formulario(self):
        c = self.nuevo_ciclo()
        primera, segunda = sorted(c.registros.all(), key=lambda r: (r.fecha_programada, r.pk))[:2]
        self.client.force_login(self.prod)
        r = self.client.get(reverse("productor:ciclo", args=[c.pk]))
        self.assertEqual(r.context["actual"].pk, primera.pk)
        self.assertContains(r, reverse("productor:actividad", args=[c.pk, primera.pk]))
        self.assertContains(r, "Guardar y seguir")
        self.assertContains(r, "Tareas de la etapa")
        self.assertContains(r, 'id="dlg-hecha"')
        self.assertContains(r, 'id="dlg-gastos"')
        self.assertContains(r, "Agregar gasto")
        self.assertContains(r, "Registrar cosecha")
        self.assertContains(r, 'id="dlg-etapa"')
        self.assertContains(r, "Cómo hacerla")
        # Al guardar vuelve al ciclo y ya toca la siguiente.
        with mock.patch("apps.ciclos.forms.hoy", return_value=date(2026, 9, 10)):
            r = self.client.post(reverse("productor:actividad", args=[c.pk, primera.pk]), {"fecha_real": "2026-09-01"})
        self.assertRedirects(r, reverse("productor:ciclo", args=[c.pk]))
        self.assertEqual(self.client.get(reverse("productor:ciclo", args=[c.pk])).context["actual"].pk, segunda.pk)

    def test_datos_clave_los_escribe_el_agronomo(self):
        c = self.nuevo_ciclo()
        self.client.force_login(self.prod)
        url = reverse("productor:ciclo", args=[c.pk])
        self.assertNotContains(self.client.get(url), "Datos clave")
        Actividad.objects.filter(nombre="Sembrar").update(datos_clave="- Arar de 20 a 30 cm\n\npH entre 5,5 y 6")
        r = self.client.get(url)
        self.assertContains(r, "📌 Datos clave")
        self.assertContains(r, "<li>Arar de 20 a 30 cm</li>", html=True)
        self.assertContains(r, "<li>pH entre 5,5 y 6</li>", html=True)

    def test_pasos_de_la_actividad(self):
        from .views import _pasos

        self.assertEqual(_pasos("Aflojar el suelo. Hacer surcos; regar."), ["Aflojar el suelo.", "Hacer surcos;", "regar."])
        self.assertEqual(_pasos("- Primero\n- Segundo"), ["Primero", "Segundo"])
        self.assertEqual(_pasos(""), [])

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
        self.assertEqual(r.context["n_atrasados"], 1)  # el ciclo empezó en el pasado
        self.assertNotContains(r, "atrasada")  # la lista muestra solo los datos del productor

    def test_productor_no_entra_al_panel(self):
        self.client.force_login(self.prod)
        self.assertEqual(self.client.get(reverse("panel:inicio")).status_code, 403)
        self.assertEqual(self.client.get(reverse("agronomo:cultivos")).status_code, 403)


class GastosYVentaTests(Base):
    def setUp(self):
        super().setUp()
        self.c = self.nuevo_ciclo()
        self.client.force_login(self.prod)
        self.url = reverse("productor:gastos", args=[self.c.pk])

    def test_tipo_y_cuentas(self):
        self.assertEqual(tipo_de_concepto("3 peones"), "mano_obra")
        self.assertEqual(tipo_de_concepto("Fungicida"), "insumos")
        self.assertEqual(tipo_de_concepto("Tractor"), "maquinaria")
        self.assertEqual(tipo_de_concepto("Algo raro"), "otro")
        r = cuentas_del_ciclo(1000, 2000, vendido_kg=1900, precio_kg=1)
        self.assertEqual(str(r["costo_kg"]), "0.50")
        self.assertEqual(str(r["precio_sugerido_kg"]), "0.65")
        self.assertEqual(str(r["precio_minimo_qq"]), "23.00")
        self.assertEqual(str(r["ganancia"]), "900.00")
        self.assertEqual(r["ganancia_pct"], 90)
        self.assertEqual(r["diferencia_kg"], -100)

    def test_gasto_suelto_de_una_etapa_y_borrarlo(self):
        r = self.client.post(
            self.url,
            {"accion": "gasto", "etapa": "2", "tipo": "transporte", "concepto": "Flete", "cantidad": "2",
             "costo_unitario": "75", "fecha": "2026-09-05"},
        )
        self.assertRedirects(r, self.url)
        g = self.c.gastos.get()
        self.assertEqual((g.etapa_nombre, g.monto, g.registro), ("Labores", 150, None))
        self.assertEqual(self.c.gasto_total(), 150)
        r = self.client.get(self.url)
        self.assertContains(r, "Flete")
        self.assertContains(r, "Transporte")
        self.client.post(reverse("productor:gasto_borrar", args=[self.c.pk, g.pk]))
        self.assertFalse(self.c.gastos.exists())

    def test_gasto_con_error_reabre_la_ventana(self):
        r = self.client.post(self.url, {"accion": "gasto", "etapa": "1", "tipo": "otro", "concepto": "", "cantidad": "1",
                                          "costo_unitario": "5", "fecha": "2026-09-05"})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'var abrir = "gasto"')
        self.assertFalse(self.c.gastos.exists())

    def test_gastos_de_la_tarea_van_a_su_etapa(self):
        reg = self.c.registros.get(nombre="Sembrar")
        with mock.patch("apps.ciclos.forms.hoy", return_value=date(2026, 9, 10)):
            self.client.post(
                reverse("productor:actividad", args=[self.c.pk, reg.pk]),
                {"fecha_real": "2026-09-02", "gasto_concepto": ["Peones"], "gasto_cantidad": ["2"], "gasto_costo": ["90"]},
            )
        g = GastoActividad.objects.get()
        self.assertEqual((g.ciclo, g.etapa_nombre, g.tipo, g.monto, g.fecha), (self.c, "Siembra", "mano_obra", 180, date(2026, 9, 2)))
        # Los gastos de una tarea se corrigen en la tarea, no se borran desde aquí.
        r = self.client.post(reverse("productor:gasto_borrar", args=[self.c.pk, g.pk]))
        self.assertEqual(r.status_code, 404)

    def test_cosecha_precio_sugerido_y_venta(self):
        GastoActividad.objects.create(ciclo=self.c, etapa_orden=1, etapa_nombre="Siembra", concepto="Semilla",
                                      cantidad=1, costo_unitario=1000)
        r = self.client.post(reverse("productor:cosecha", args=[self.c.pk]),
                             {"fecha_cosecha": "2026-11-20", "rendimiento_kg": "2000"})
        self.assertRedirects(r, self.url)
        r = self.client.get(self.url)
        self.assertContains(r, "0,65 Bs/kg")
        self.assertContains(r, "Registrar venta")
        r = self.client.post(self.url, {"accion": "venta", "vendido_kg": "1900", "precio_venta_kg": "1",
                                         "fecha_venta": "2026-11-25"})
        self.assertRedirects(r, self.url + "#cierre", fetch_redirect_response=False)
        self.c.refresh_from_db()
        self.assertEqual((self.c.vendido_kg, self.c.precio_venta_kg), (1900, 1))
        r = self.client.get(self.url)
        self.assertContains(r, "Ganancia")
        self.assertContains(r, "900")
        self.assertContains(r, "100 kg menos")

    def test_agronomo_ve_pero_no_anota(self):
        self.client.force_login(self.agro)
        self.assertEqual(self.client.get(self.url).status_code, 200)
        r = self.client.post(self.url, {"accion": "gasto", "etapa": "1", "tipo": "otro", "concepto": "X",
                                         "cantidad": "1", "costo_unitario": "5", "fecha": "2026-09-05"})
        self.assertEqual(r.status_code, 403)


class RecorridoPantallasTests(TestCase):
    """Abre todas las pantallas con los datos de ejemplo para detectar errores de plantilla."""

    @classmethod
    def setUpTestData(cls):
        call_command("cargar_datos_iniciales", "--demo", stdout=io.StringIO())

    def test_pantallas(self):
        papa = Cultivo.objects.get(nombre="Papa")
        prod = Usuario.objects.get(username="71234567")

        for url in [
            "/",
            f"/cultivos/{papa.slug}/",
            "/ofertas/",
            "/aviso-legal/",
            "/cuentas/entrar/",
            "/cuentas/registro/",
            "/manifest.webmanifest",
            "/sw.js",
        ]:
            self.assertEqual(self.client.get(url).status_code, 200, url)

        self.client.force_login(prod)
        self.client.post(reverse("productor:empezar", args=[papa.slug]),
                         {"parcela": prod.parcelas.first().pk, "superficie_ha": "1", "fecha_inicio": "2026-08-01"})
        ciclo = prod.ciclos.get()
        reg = ciclo.registros.first()
        for url in [
            "/mi/",
            "/mi/parcelas/",
            "/mi/parcelas/nueva/",
            "/mi/cultivos/",
            f"/mi/cultivos/{papa.slug}/empezar/",
            f"/mi/ciclos/{ciclo.pk}/",
            f"/mi/ciclos/{ciclo.pk}/actividad/{reg.pk}/",
            f"/mi/ciclos/{ciclo.pk}/cosecha/",
            f"/mi/ciclos/{ciclo.pk}/gastos/",
            "/mi/historial/",
            "/consultas/",
            "/consultas/nueva/",
            f"/consultas/nueva/?registro={reg.pk}",
            "/alertas/",
            "/avisos/",
        ]:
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
        for url in ["/panel/", "/panel/agronomos/", "/panel/productores/",
                    f"/panel/productores/{prod.pk}/", "/panel/zonas/", f"/panel/zonas/{zona.pk}/",
                    "/panel/revision/", f"/panel/revision/{papa.pk}/", "/admin/", "/panel/reportes/",
                    f"/panel/reportes/?zona={zona.pk}", "/panel/reportes/ciclos.csv", "/alertas/nueva/",
                    "/consultas/", f"/consultas/{consulta.pk}/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)


class AdminSoloObservaTests(Base):
    """El administrador revisa y envía observaciones; no cambia el contenido."""

    def setUp(self):
        super().setUp()
        self.admin = Usuario.objects.create_superuser("jefe", password="x123456")
        self.etapa = self.cultivo.etapas.first()
        self.client.force_login(self.admin)

    def test_no_puede_editar_ni_agregar(self):
        pk = self.cultivo.pk
        urls = [
            reverse("agronomo:cultivo_editar", args=[pk]),
            reverse("agronomo:etapa_editar", args=[pk, self.etapa.pk]),
            reverse("agronomo:actividad_nueva", args=[pk]),
        ]
        for url in urls:
            r = self.client.post(url, {"nombre": "Cambiado"})
            self.assertRedirects(r, reverse("agronomo:cultivo", args=[pk]), msg_prefix=url)
        self.cultivo.refresh_from_db()
        self.etapa.refresh_from_db()
        self.assertNotEqual(self.cultivo.nombre, "Cambiado")
        self.assertNotEqual(self.etapa.nombre, "Cambiado")

    def test_ve_la_etapa_sin_botones_de_edicion(self):
        r = self.client.get(reverse("agronomo:etapa_ver", args=[self.cultivo.pk, self.etapa.pk]))
        self.assertNotContains(r, reverse("agronomo:etapa_editar", args=[self.cultivo.pk, self.etapa.pk]))
        self.assertContains(r, reverse("panel:observar", args=[self.cultivo.pk]))

    def test_observacion_de_etapa_llega_al_agronomo(self):
        self.cultivo.estado = Cultivo.Estado.REVISION
        self.cultivo.save()
        r = self.client.post(
            reverse("panel:observar", args=[self.cultivo.pk]),
            {"etapa": self.etapa.pk, "comentario": "Falta la imagen"},
        )
        self.assertRedirects(r, reverse("agronomo:cultivo", args=[self.cultivo.pk]))
        self.cultivo.refresh_from_db()
        self.assertEqual(self.cultivo.estado, "borrador")
        self.assertIn(f"Etapa «{self.etapa.nombre}»: Falta la imagen", self.cultivo.comentario_revision)
        self.assertTrue(self.agro.notificaciones.filter(titulo__contains="Observación").exists())

    def test_agronomo_no_puede_observar(self):
        self.client.force_login(self.agro)
        r = self.client.post(reverse("panel:observar", args=[self.cultivo.pk]), {"comentario": "x"})
        self.assertEqual(r.status_code, 403)


class PaginaGastosTests(Base):
    """Página «Gastos» del menú del productor: todo por parcela y siembra, con descarga."""

    def setUp(self):
        super().setUp()
        self.c = self.nuevo_ciclo()
        self.client.force_login(self.prod)
        GastoActividad.objects.create(ciclo=self.c, etapa_orden=1, etapa_nombre="Siembra", tipo="insumos",
                                      concepto="Semilla", cantidad=2, costo_unitario=50, fecha=INICIO)
        GastoActividad.objects.create(ciclo=self.c, etapa_orden=2, etapa_nombre="Labores", tipo="mano_obra",
                                      concepto="Peones", cantidad=3, costo_unitario=80, fecha=INICIO)

    def test_menu_y_pagina_con_totales(self):
        url = reverse("productor:mis_gastos")
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, f'href="{url}"')  # enlace en el menú lateral
        self.assertEqual(r.context["total"], 340)
        [p] = r.context["parcelas"]
        self.assertEqual((p["parcela"], p["total"], len(p["siembras"])), (self.c.parcela, 340, 1))
        self.assertContains(r, "Semilla")
        self.assertContains(r, reverse("productor:mis_gastos_csv"))

    def test_descarga_csv_con_subtotales(self):
        r = self.client.get(reverse("productor:mis_gastos_csv"))
        self.assertEqual(r["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn("attachment", r["Content-Disposition"])
        texto = r.content.decode("utf-8-sig")
        self.assertIn("Semilla", texto)
        self.assertIn("Total de la siembra (2 gastos);;;340,00", texto)
        self.assertIn("TOTAL DE LA PARCELA;;;340,00", texto)
        self.assertIn("TOTAL GENERAL;;;340,00", texto)

    def test_solo_ve_sus_gastos(self):
        otro = Usuario.objects.create_user("72222222", password="x123456", rol="productor")
        self.client.force_login(otro)
        r = self.client.get(reverse("productor:mis_gastos"))
        self.assertEqual(r.context["total"], 0)
        self.assertNotIn("Semilla", self.client.get(reverse("productor:mis_gastos_csv")).content.decode("utf-8-sig"))
        self.client.force_login(self.agro)
        self.assertEqual(self.client.get(reverse("productor:mis_gastos")).status_code, 403)

    def test_en_el_cultivo_se_agrega_y_vuelve_al_cultivo(self):
        ciclo_url = reverse("productor:ciclo", args=[self.c.pk])
        r = self.client.get(ciclo_url)
        self.assertContains(r, 'id="dlg-gasto-nuevo"')
        self.assertContains(r, reverse("productor:mis_gastos") + f"?ciclo={self.c.pk}")
        with mock.patch("apps.ciclos.forms.hoy", return_value=date(2026, 9, 10)):
            r = self.client.post(
                reverse("productor:gastos", args=[self.c.pk]),
                {"accion": "gasto", "volver": "ciclo", "etapa": "1", "tipo": "transporte", "concepto": "Flete",
                 "cantidad": "1", "costo_unitario": "40", "fecha": "2026-09-05"},
            )
        self.assertRedirects(r, ciclo_url)
        self.assertEqual(self.c.gasto_total(), 380)


class SoloNumerosTests(TestCase):
    def test_filas_de_gastos_rechazan_letras(self):
        for cantidad, costo in (("2a", "10"), ("1", "1e3"), ("1", "NaN"), ("abc", "5"), ("1", "-5")):
            filas, errores = leer_gastos(_Datos(cantidad, costo))
            self.assertEqual(filas, [], (cantidad, costo))
            self.assertTrue(errores)
        filas, errores = leer_gastos(_Datos("2,5", "10.50"))
        self.assertEqual(errores, [])
        self.assertEqual(str(filas[0][1]), "2.50")


class _Datos:
    def __init__(self, cantidad, costo):
        self.d = {"gasto_concepto": ["Peones"], "gasto_cantidad": [cantidad], "gasto_costo": [costo]}

    def getlist(self, clave):
        return self.d.get(clave, [])
