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
        self.p1 = Usuario.objects.create_user("71111111", password="x123456", rol="productor", comunidad=c1, agronomo=self.agro)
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
        r = self.client.post(reverse("alertas:nueva"), {"tipo": "feria", "titulo": "x", "mensaje": "y", "vigente_hasta": "2099-01-01"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Alerta.objects.exists())

    def test_aviso_masivo_del_admin_a_todas_las_zonas(self):
        self.client.force_login(self.admin)
        self.client.post(reverse("alertas:nueva"), {"tipo": "helada", "titulo": "Helada", "mensaje": "Proteja", "vigente_hasta": "2099-01-01"})
        self.assertEqual(Alerta.objects.get().n_destinatarios, 2)

    def test_alerta_filtrada_por_cultivo(self):
        self.ciclo(date.today())
        self.client.force_login(self.admin)
        self.client.post(reverse("alertas:nueva"), {
            "tipo": "enfermedad", "titulo": "Tizón", "mensaje": "m", "cultivo": self.cultivo.pk, "vigente_hasta": "2099-01-01",
        })
        self.assertEqual(list(Notificacion.objects.values_list("usuario__username", flat=True)), ["71111111"])

    def test_productor_ve_alertas_de_su_zona_en_inicio(self):
        a = Alerta.objects.create(tipo="helada", titulo="Helada fuerte", mensaje="m")
        a.zonas.add(self.z1)
        b = Alerta.objects.create(tipo="helada", titulo="Solo sur", mensaje="m")
        b.zonas.add(self.z2)
        self.client.force_login(self.p1)
        r = self.client.get(reverse("productor:inicio"))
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
