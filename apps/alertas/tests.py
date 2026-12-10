import json
from datetime import date, timedelta
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse

from apps.catalogo.models import Actividad, Comunidad, Cultivo, Etapa, Zona
from apps.ciclos.models import CicloCultivo, Parcela
from apps.cuentas.models import Usuario

from .models import Alerta, Notificacion, SuscripcionPush
from .servicios import enviar_push_pendientes, enviar_recordatorios, notificar_plan_nuevo


class Base(TestCase):
    def setUp(self):
        self.z1 = Zona.objects.create(nombre="Norte")
        self.z2 = Zona.objects.create(nombre="Sur")
        c1 = Comunidad.objects.create(nombre="A", zona=self.z1)
        c2 = Comunidad.objects.create(nombre="B", zona=self.z2)
        self.admin = Usuario.objects.create_user("admin", password="x123456", rol="admin")
        self.agro = Usuario.objects.create_user("agro", password="x123456", rol="agronomo")
        self.p1 = Usuario.objects.create_user(
            "71111111", password="x123456", rol="productor", comunidad=c1, agronomo=self.agro
        )
        self.p2 = Usuario.objects.create_user("72222222", password="x123456", rol="productor", comunidad=c2)
        self.cultivo = Cultivo.objects.create(nombre="Papa", tipo_inicio="directa")
        e = Etapa.objects.create(cultivo=self.cultivo, orden=1, nombre="Siembra")
        Actividad.objects.create(etapa=e, nombre="Sembrar", dia_relativo=0, ventana_dias=2)
        Actividad.objects.create(etapa=e, nombre="Deshierbe", dia_relativo=10, ventana_dias=2)
        self.cultivo.publicar()
        self.parcela = Parcela.objects.create(productor=self.p1, nombre="P", comunidad=c1, superficie_ha=1)

    def ciclo(self, inicio):
        c = CicloCultivo.objects.create(
            productor=self.p1, cultivo=self.cultivo, parcela=self.parcela, superficie_ha=1, fecha_inicio=inicio,
            plan=self.cultivo.plan_publicado, version_plan=self.cultivo.version,
        )
        c.generar_calendario()
        return c


class AlertasTests(Base):
    def test_alerta_por_zona_llega_solo_a_esa_zona(self):
        self.client.force_login(self.agro)
        r = self.client.post(reverse("alertas:nueva"), {
            "tipo": "plaga", "titulo": "Polilla", "mensaje": "Revise", "zonas": [self.z1.pk],
            "vigente_hasta": (date.today() + timedelta(5)).isoformat(),
        })
        alerta = Alerta.objects.get()
        self.assertRedirects(r, reverse("alertas:detalle", args=[alerta.pk]))
        self.assertEqual(alerta.n_destinatarios, 1)
        self.assertTrue(Notificacion.objects.filter(usuario=self.p1).exists())
        self.assertFalse(Notificacion.objects.filter(usuario=self.p2).exists())

    def test_agronomo_debe_elegir_zona_y_no_puede_avisar_ferias(self):
        self.client.force_login(self.agro)
        r = self.client.post(
            reverse("alertas:nueva"), {"tipo": "feria", "titulo": "x", "mensaje": "y", "vigente_hasta": "2099-01-01"}
        )
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Alerta.objects.exists())

    def test_aviso_masivo_del_admin_a_todas_las_zonas(self):
        self.client.force_login(self.admin)
        self.client.post(
            reverse("alertas:nueva"),
            {"tipo": "helada", "titulo": "Helada", "mensaje": "Proteja", "vigente_hasta": "2099-01-01"},
        )
        self.assertEqual(Alerta.objects.get().n_destinatarios, 2)

    def test_alerta_filtrada_por_cultivo(self):
        self.ciclo(date.today())
        self.client.force_login(self.admin)
        self.client.post(
            reverse("alertas:nueva"),
            {
                "tipo": "enfermedad",
                "titulo": "Tizón",
                "mensaje": "m",
                "cultivos": [self.cultivo.pk],
                "vigente_hasta": "2099-01-01",
            },
        )
        self.assertEqual(list(Notificacion.objects.values_list("usuario__username", flat=True)), ["71111111"])

    def _cultivo(self, nombre, productor, comunidad):
        """Crea un cultivo publicado y un ciclo activo de ese productor."""
        c = Cultivo.objects.create(nombre=nombre, tipo_inicio="directa")
        e = Etapa.objects.create(cultivo=c, orden=1, nombre="Siembra")
        Actividad.objects.create(etapa=e, nombre="Sembrar", dia_relativo=0, ventana_dias=2)
        c.publicar()
        parcela = Parcela.objects.create(productor=productor, nombre=nombre, comunidad=comunidad, superficie_ha=1)
        CicloCultivo.objects.create(
            productor=productor, cultivo=c, parcela=parcela, superficie_ha=1, fecha_inicio=date.today(),
            plan=c.plan_publicado, version_plan=c.version,
        )
        return c

    def test_varios_cultivos_llega_a_quien_tenga_cualquiera(self):
        self.ciclo(date.today())  # p1 con papa
        maiz = self._cultivo("Maíz", self.p2, self.p2.comunidad)  # p2 con maíz
        tomate = Cultivo.objects.create(nombre="Tomate", tipo_inicio="trasplante")  # nadie lo tiene
        self.client.force_login(self.admin)
        r = self.client.post(reverse("alertas:nueva"), {
            "tipo": "plaga", "urgencia": "alta", "titulo": "Gusano", "mensaje": "Revise",
            "cultivos": [self.cultivo.pk, maiz.pk, tomate.pk], "vigente_hasta": "2099-01-01",
        })
        alerta = Alerta.objects.get()
        self.assertRedirects(r, reverse("alertas:detalle", args=[alerta.pk]))
        self.assertEqual(alerta.n_destinatarios, 2)
        self.assertEqual(alerta.urgencia, "alta")
        self.assertEqual(set(alerta.cultivos.values_list("pk", flat=True)), {self.cultivo.pk, maiz.pk, tomate.pk})
        self.assertTrue(Notificacion.objects.filter(titulo__startswith="⚠️ URGENTE").count() == 2)

    def test_zonas_y_cultivos_combinados(self):
        self.ciclo(date.today())
        maiz = self._cultivo("Maíz", self.p2, self.p2.comunidad)
        self.client.force_login(self.admin)
        self.client.post(reverse("alertas:nueva"), {
            "tipo": "helada", "urgencia": "preventiva", "titulo": "Helada", "mensaje": "m",
            "zonas": [self.z2.pk], "cultivos": [self.cultivo.pk, maiz.pk], "vigente_hasta": "2099-01-01",
        })
        self.assertEqual(list(Notificacion.objects.values_list("usuario__username", flat=True)), ["72222222"])
        self.assertFalse(Notificacion.objects.filter(titulo__startswith="⚠️").exists())

    def test_productor_solo_ve_alertas_de_sus_cultivos(self):
        self.ciclo(date.today())
        otro = Cultivo.objects.create(nombre="Pepino", tipo_inicio="directa")
        a = Alerta.objects.create(tipo="plaga", titulo="Para la papa", mensaje="m")
        a.cultivos.add(self.cultivo, otro)
        b = Alerta.objects.create(tipo="plaga", titulo="Solo pepino", mensaje="m")
        b.cultivos.add(otro)
        self.client.force_login(self.p1)
        r = self.client.get(reverse("alertas:lista"))
        self.assertContains(r, "Para la papa")
        self.assertNotContains(r, "Solo pepino")
        # Las alertas ya no se muestran en el inicio: llegan por la campana.
        self.assertNotContains(self.client.get(reverse("productor:inicio")), "Para la papa")

    def test_alcance_en_vivo(self):
        self.ciclo(date.today())
        self.client.force_login(self.admin)
        url = reverse("alertas:alcance")
        self.assertEqual(self.client.get(url).json(), {"productores": 2})
        self.assertEqual(self.client.get(url, {"zonas": [self.z2.pk]}).json(), {"productores": 1})
        self.assertEqual(self.client.get(url, {"cultivos": [self.cultivo.pk]}).json(), {"productores": 1})
        self.assertEqual(
            self.client.get(url, {"zonas": [self.z2.pk], "cultivos": [self.cultivo.pk]}).json(), {"productores": 0}
        )
        self.client.force_login(self.p1)
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_limites_de_texto_y_fecha_pasada(self):
        self.client.force_login(self.admin)
        r = self.client.post(reverse("alertas:nueva"), {
            "tipo": "otro", "titulo": "x" * 71, "mensaje": "y" * 321, "vigente_hasta": "2000-01-01",
        })
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Alerta.objects.exists())
        self.assertContains(r, "La fecha ya pasó")

    def test_pantalla_muestra_plantillas_y_conteos(self):
        from .models import PlantillaAlerta

        p = PlantillaAlerta.objects.create(nombre="Helada test", emoji="❄️", tipo="helada", titulo="t", mensaje="m")
        p.cultivos.add(self.cultivo)
        self.client.force_login(self.admin)
        r = self.client.get(reverse("alertas:nueva"))
        self.assertContains(r, "Helada test")
        self.assertContains(r, "Todas las zonas")
        self.assertContains(r, f'"cultivos": [{self.cultivo.pk}]')

    def test_productor_ve_alertas_de_su_zona(self):
        a = Alerta.objects.create(tipo="helada", titulo="Helada fuerte", mensaje="m")
        a.zonas.add(self.z1)
        b = Alerta.objects.create(tipo="helada", titulo="Solo sur", mensaje="m")
        b.zonas.add(self.z2)
        self.client.force_login(self.p1)
        r = self.client.get(reverse("alertas:lista"))
        self.assertContains(r, "Helada fuerte")
        self.assertNotContains(r, "Solo sur")
        self.assertEqual(self.client.get(reverse("alertas:detalle", args=[b.pk])).status_code, 403)


class NotificacionesTests(Base):
    def test_bandeja_marca_leida_al_abrir(self):
        n = Notificacion.objects.create(usuario=self.p1, titulo="Hola", url="/mi/")
        self.client.force_login(self.p1)
        self.assertContains(self.client.get(reverse("alertas:bandeja")), "Hola")
        r = self.client.get(reverse("alertas:abrir", args=[n.pk]))
        self.assertRedirects(r, "/mi/")
        n.refresh_from_db()
        self.assertTrue(n.leida)

    def test_solo_avisos_vigentes_y_de_sus_cultivos(self):
        self.ciclo(date.today())
        otro = Cultivo.objects.create(nombre="Pepino", tipo_inicio="directa")
        vigente = Alerta.objects.create(tipo="plaga", titulo="Para la papa", mensaje="m")
        vigente.cultivos.add(self.cultivo)
        pasada = Alerta.objects.create(tipo="helada", titulo="Ya pasó", mensaje="m", vigente_hasta=date.today() - timedelta(days=1))
        ajena = Alerta.objects.create(tipo="plaga", titulo="Solo pepino", mensaje="m")
        ajena.cultivos.add(otro)
        for a in (vigente, pasada, ajena):
            Notificacion.objects.create(usuario=self.p1, titulo=a.titulo, url=f"/alertas/{a.pk}/")
        self.client.force_login(self.p1)
        r = self.client.get(reverse("alertas:bandeja"), {"panel": 1})
        self.assertTemplateUsed(r, "alertas/_panel_avisos.html")
        self.assertContains(r, "Para la papa")
        self.assertNotContains(r, "Ya pasó")
        self.assertNotContains(r, "Solo pepino")
        # La campana cuenta solo la vigente.
        self.assertEqual(self.client.get(reverse("alertas:lista")).context["n_avisos"], 1)

    def test_no_redirige_fuera_del_sitio(self):
        n = Notificacion.objects.create(usuario=self.p1, titulo="x", url="https://malo.example/")
        self.client.force_login(self.p1)
        self.assertRedirects(self.client.get(reverse("alertas:abrir", args=[n.pk])), reverse("alertas:bandeja"))

    def test_suscribir_push(self):
        self.client.force_login(self.p1)
        datos = {"endpoint": "https://push.example/abc", "keys": {"p256dh": "k" * 20, "auth": "a" * 10}}
        r = self.client.post(reverse("alertas:suscribir"), json.dumps(datos), content_type="application/json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(SuscripcionPush.objects.get().usuario, self.p1)

    @override_settings(VAPID_PUBLIC_KEY="pub", VAPID_PRIVATE_KEY="priv")
    def test_envio_push_una_sola_vez_y_borra_suscripciones_vencidas(self):
        from pywebpush import WebPushException

        SuscripcionPush.objects.create(usuario=self.p1, endpoint="https://push.example/1", p256dh="k", auth="a")
        SuscripcionPush.objects.create(usuario=self.p1, endpoint="https://push.example/2", p256dh="k", auth="a")
        Notificacion.objects.create(usuario=self.p1, titulo="Hola")
        Notificacion.objects.create(usuario=self.p2, titulo="Sin teléfono")

        vencida = mock.Mock(status_code=410)

        def falso(subscription_info, **kw):
            if subscription_info["endpoint"].endswith("/2"):
                raise WebPushException("gone", response=vencida)

        with mock.patch("pywebpush.webpush", side_effect=falso) as wp:
            self.assertEqual(enviar_push_pendientes(), 1)
            self.assertEqual(enviar_push_pendientes(), 0)  # no repite
        self.assertEqual(wp.call_count, 2)
        self.assertEqual(SuscripcionPush.objects.count(), 1)
        self.assertEqual(Notificacion.objects.get(usuario=self.p2).push, "sin")

    def test_aviso_de_plan_nuevo(self):
        self.ciclo(date.today())
        Actividad.objects.create(etapa=Etapa.objects.get(), nombre="Riego", dia_relativo=5)
        self.cultivo.publicar()
        self.assertEqual(notificar_plan_nuevo(self.cultivo), 1)
        self.assertTrue(Notificacion.objects.filter(usuario=self.p1, titulo__contains="papa").exists())


class RecordatoriosTests(Base):
    def test_recordatorio_del_dia_y_atrasos_al_agronomo(self):
        hoy = date(2026, 10, 20)
        self.ciclo(hoy)                       # "Sembrar" toca hoy
        self.ciclo(hoy - timedelta(days=13))  # "Deshierbe" (día 10, ventana 2) pasa a atrasada hoy
        n = enviar_recordatorios(hoy)
        self.assertEqual(n, 3)
        titulos = list(Notificacion.objects.filter(usuario=self.p1).values_list("titulo", flat=True))
        self.assertIn("Hoy le toca: Sembrar", titulos)
        self.assertIn("Tiene actividades sin confirmar", titulos)
        self.assertTrue(Notificacion.objects.filter(usuario=self.agro, titulo__contains="atrasadas").exists())
        # Solo una vez por día
        self.assertIsNone(enviar_recordatorios(hoy))


class TiposDeAlertaTests(Base):
    def test_tipos_base_cargados_y_separados(self):
        from .models import TipoAlerta

        etiquetas = {t.slug: str(t) for t in TipoAlerta.objects.all()}
        for slug in [
            "granizo",
            "tormenta",
            "sequia",
            "riego",
            "precios",
            "acopio",
            "helada",
            "plaga",
            "enfermedad",
            "feria",
            "otro",
        ]:
            self.assertIn(slug, etiquetas)
        self.assertEqual(etiquetas["granizo"], "🌨️ Granizo")
        self.assertEqual(etiquetas["riego"], "💧 Riego")

    def test_pantalla_muestra_lista_de_tipos_y_vista_previa(self):
        self.client.force_login(self.admin)
        r = self.client.get(reverse("alertas:nueva"))
        self.assertContains(r, '<select name="tipo"')
        self.assertContains(r, "⛈️ Tormenta")
        self.assertContains(r, "Crear un tipo nuevo")
        self.assertContains(r, "data-vista-abrir")
        self.assertContains(r, "data-am-panel")

    def test_agronomo_no_ve_feria_pero_si_el_resto(self):
        self.client.force_login(self.agro)
        r = self.client.get(reverse("alertas:nueva"))
        self.assertNotContains(r, "🧺 Feria")
        self.assertContains(r, "📦 Acopio")

    def test_crear_tipo_propio_se_guarda_y_aparece_despues(self):
        from .models import TipoAlerta

        self.client.force_login(self.admin)
        r = self.client.post(reverse("alertas:nueva"), {
            "tipo": "__nuevo__", "nuevo_tipo_nombre": "Inundación", "nuevo_tipo_emoji": "🌊",
            "titulo": "Río crecido", "mensaje": "Cuidado", "vigente_hasta": "2099-01-01",
        })
        alerta = Alerta.objects.get()
        self.assertRedirects(r, reverse("alertas:detalle", args=[alerta.pk]))
        self.assertEqual(alerta.tipo, "inundacion")
        self.assertEqual(str(TipoAlerta.objects.get(slug="inundacion")), "🌊 Inundación")
        self.assertEqual(Notificacion.objects.get(usuario=self.p1).titulo, "🌊 Inundación: Río crecido")
        self.assertContains(self.client.get(reverse("alertas:nueva")), "🌊 Inundación")

    def test_tipo_nuevo_sin_nombre_o_con_letras_de_icono_da_error_y_no_crea_nada(self):
        from .models import TipoAlerta

        self.client.force_login(self.admin)
        base = {"tipo": "__nuevo__", "titulo": "x", "mensaje": "y", "vigente_hasta": "2099-01-01"}
        antes = TipoAlerta.objects.count()
        r = self.client.post(reverse("alertas:nueva"), {**base, "nuevo_tipo_nombre": " "})
        self.assertContains(r, "Escriba el nombre del tipo")
        r = self.client.post(
            reverse("alertas:nueva"), {**base, "nuevo_tipo_nombre": "Nieve", "nuevo_tipo_emoji": "abc"}
        )
        self.assertContains(r, "Elija un ícono")
        self.assertEqual(TipoAlerta.objects.count(), antes)
        self.assertFalse(Alerta.objects.exists())

    def test_tipo_nuevo_con_nombre_existente_reutiliza_el_tipo(self):
        from .models import TipoAlerta

        self.client.force_login(self.admin)
        antes = TipoAlerta.objects.count()
        self.client.post(
            reverse("alertas:nueva"),
            {
                "tipo": "__nuevo__",
                "nuevo_tipo_nombre": "sequía",
                "titulo": "x",
                "mensaje": "y",
                "vigente_hasta": "2099-01-01",
            },
        )
        self.assertEqual(Alerta.objects.get().tipo, "sequia")
        self.assertEqual(TipoAlerta.objects.count(), antes)

    def test_agronomo_no_puede_colar_feria_creando_tipo(self):
        self.client.force_login(self.agro)
        r = self.client.post(reverse("alertas:nueva"), {
            "tipo": "__nuevo__", "nuevo_tipo_nombre": "Feria", "zonas": [self.z1.pk],
            "titulo": "x", "mensaje": "y", "vigente_hasta": "2099-01-01",
        })
        self.assertContains(r, "no está disponible")
        self.assertFalse(Alerta.objects.exists())

    def test_tipo_inexistente_se_rechaza(self):
        self.client.force_login(self.admin)
        r = self.client.post(
            reverse("alertas:nueva"), {"tipo": "zzz", "titulo": "x", "mensaje": "y", "vigente_hasta": "2099-01-01"}
        )
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Alerta.objects.exists())

    def test_notificacion_muestra_emoji_y_nombre_del_tipo(self):
        self.client.force_login(self.admin)
        self.client.post(
            reverse("alertas:nueva"),
            {"tipo": "tormenta", "titulo": "Fuerte", "mensaje": "m", "vigente_hasta": "2099-01-01"},
        )
        self.assertEqual(Notificacion.objects.get(usuario=self.p1).titulo, "⛈️ Tormenta: Fuerte")
        self.assertEqual(Alerta.objects.get().get_tipo_display(), "⛈️ Tormenta")
