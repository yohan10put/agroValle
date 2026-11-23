import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.alertas.models import Notificacion
from apps.catalogo.models import Comunidad, Zona
from apps.cuentas.models import Usuario

from .models import Consulta

# GIF de 1x1 válido para probar la subida de fotos
GIF = (
    b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff!\xf9\x04\x00\x00\x00\x00\x00,"
    b"\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"
)


# Las fotos de prueba van a una carpeta temporal, no a media/ del proyecto.
MEDIA_PRUEBAS = tempfile.mkdtemp(prefix="agrovalle-test-media-")


def tearDownModule():
    shutil.rmtree(MEDIA_PRUEBAS, ignore_errors=True)


@override_settings(MEDIA_ROOT=MEDIA_PRUEBAS)
class ConsultasTests(TestCase):
    def setUp(self):
        zona = Zona.objects.create(nombre="Z")
        com = Comunidad.objects.create(nombre="C", zona=zona)
        self.agro = Usuario.objects.create_user("agro", password="x123456", rol="agronomo")
        self.otro_agro = Usuario.objects.create_user("agro2", password="x123456", rol="agronomo")
        self.prod = Usuario.objects.create_user("71111111", password="x123456", rol="productor", comunidad=com, agronomo=self.agro)

    def crear(self, **extra):
        self.client.force_login(self.prod)
        datos = {"asunto": "Manchas", "texto": "Hojas con manchas negras", "foto": SimpleUploadedFile("f.gif", GIF, "image/gif")}
        datos.update(extra)
        r = self.client.post(reverse("consultas:nueva"), datos)
        return r, Consulta.objects.last()

    def test_productor_consulta_con_foto_y_avisa_al_agronomo(self):
        r, c = self.crear()
        self.assertRedirects(r, reverse("consultas:detalle", args=[c.pk]))
        self.assertEqual(c.agronomo, self.agro)
        self.assertTrue(c.mensajes.get().foto)
        self.assertTrue(Notificacion.objects.filter(usuario=self.agro, url=f"/consultas/{c.pk}/").exists())
        self.assertFalse(Notificacion.objects.filter(usuario=self.otro_agro).exists())

    def test_agronomo_responde_y_avisa_al_productor(self):
        _, c = self.crear()
        self.client.force_login(self.agro)
        self.client.post(reverse("consultas:detalle", args=[c.pk]), {"texto": "Es tizón, aplique…"})
        c.refresh_from_db()
        self.assertEqual(c.estado, "respondida")
        self.assertTrue(Notificacion.objects.filter(usuario=self.prod, titulo__startswith="El agrónomo respondió").exists())

    def test_otro_agronomo_no_ve_consulta_asignada(self):
        _, c = self.crear()
        self.client.force_login(self.otro_agro)
        self.assertEqual(self.client.get(reverse("consultas:detalle", args=[c.pk])).status_code, 403)

    def test_sin_agronomo_la_toma_quien_responde(self):
        self.prod.agronomo = None
        self.prod.save()
        _, c = self.crear()
        self.assertEqual(Notificacion.objects.filter(titulo__startswith="Consulta de").count(), 2)  # ambos agrónomos
        self.client.force_login(self.otro_agro)
        self.client.post(reverse("consultas:detalle", args=[c.pk]), {"texto": "La veo yo"})
        c.refresh_from_db()
        self.assertEqual(c.agronomo, self.otro_agro)

    def test_cerrar_consulta(self):
        _, c = self.crear()
        self.client.post(reverse("consultas:cerrar", args=[c.pk]))
        c.refresh_from_db()
        self.assertEqual(c.estado, "cerrada")
        # No se puede escribir en una consulta cerrada
        self.client.post(reverse("consultas:detalle", args=[c.pk]), {"texto": "otra cosa"})
        self.assertEqual(c.mensajes.count(), 1)
