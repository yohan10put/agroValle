from django.test import TestCase
from django.urls import reverse

from apps.catalogo.models import Actividad, Comunidad, Cultivo, Etapa, Zona

from .models import Usuario


class RegistroTests(TestCase):
    def setUp(self):
        self.agro = Usuario.objects.create_user("agro", password="x123456", rol="agronomo")
        self.zona = Zona.objects.create(nombre="Z", agronomo=self.agro)
        self.com = Comunidad.objects.create(nombre="C", zona=self.zona)

    def datos(self, **extra):
        d = {"first_name": "Juan", "last_name": "Pérez", "telefono": "+591 712-34567",
             "comunidad": self.com.pk, "password": "secreto1"}
        d.update(extra)
        return d

    def test_autoregistro_asigna_agronomo_de_la_zona(self):
        r = self.client.post(reverse("cuentas:registro"), self.datos(parcela_nombre="Arriba", parcela_superficie="1"))
        self.assertRedirects(r, reverse("productor:inicio"))
        u = Usuario.objects.get(username="71234567")
        self.assertEqual(u.agronomo, self.agro)
        self.assertFalse(u.verificado)
        self.assertEqual(u.parcelas.count(), 1)

    def test_celular_invalido_o_repetido(self):
        r = self.client.post(reverse("cuentas:registro"), self.datos(telefono="12345"))
        self.assertContains(r, "8 dígitos")
        self.client.post(reverse("cuentas:registro"), self.datos())
        self.client.logout()
        r = self.client.post(reverse("cuentas:registro"), self.datos())
        self.assertContains(r, "Ya existe")

    def test_entrar_con_celular_con_formato(self):
        Usuario.objects.create_user("71234567", password="secreto1", rol="productor")
        r = self.client.post(reverse("cuentas:login"), {"username": "712 34 567", "password": "secreto1"})
        self.assertEqual(r.status_code, 302)

    def test_agronomo_registra_en_campo(self):
        otro = Usuario.objects.create_user("agro2", password="x123456", rol="agronomo")
        self.client.force_login(otro)
        r = self.client.post(reverse("agronomo:registrar_productor"), self.datos())
        p = Usuario.objects.get(username="71234567")
        self.assertRedirects(r, reverse("agronomo:productor", args=[p.pk]))
        self.assertEqual(p.agronomo, otro)  # quien lo registró, no el de la zona
        self.assertEqual(p.registrado_por, otro)


class RevisionTests(TestCase):
    def setUp(self):
        self.admin = Usuario.objects.create_user("admin", password="x123456", rol="admin")
        self.agro = Usuario.objects.create_user("agro", password="x123456", rol="agronomo")
        self.c = Cultivo.objects.create(nombre="Papa", tipo_inicio="directa")
        e = Etapa.objects.create(cultivo=self.c, orden=1, nombre="Siembra")
        Actividad.objects.create(etapa=e, nombre="Sembrar", dia_relativo=0)

    def test_flujo_enviar_publicar_y_ficha_publica(self):
        self.assertEqual(self.client.get(reverse("publico:ficha", args=["papa"])).status_code, 404)
        self.client.force_login(self.agro)
        self.client.post(reverse("agronomo:enviar_revision", args=[self.c.pk]))
        self.c.refresh_from_db()
        self.assertEqual(self.c.estado, "revision")

        self.client.force_login(self.admin)
        self.client.post(reverse("panel:revisar", args=[self.c.pk]), {"accion": "publicar"})
        self.c.refresh_from_db()
        self.assertEqual((self.c.estado, self.c.version), ("publicado", 1))
        self.assertContains(self.client.get(reverse("publico:ficha", args=["papa"])), "Sembrar")

    def test_borrador_no_se_ve_en_publico_hasta_publicar(self):
        self.c.publicar()
        self.client.force_login(self.agro)
        act = Actividad.objects.get()
        self.client.post(
            reverse("agronomo:actividad_editar", args=[self.c.pk, act.pk]),
            {"etapa": act.etapa_id, "nombre": "Sembrar papa nueva", "dia_relativo": 0, "ventana_dias": 3, "orden": 1},
        )
        self.c.refresh_from_db()
        self.assertEqual(self.c.estado, "borrador")
        r = self.client.get(reverse("publico:ficha", args=["papa"]))
        self.assertNotContains(r, "Sembrar papa nueva")

    def test_admin_devuelve_con_comentario(self):
        self.c.estado = "revision"
        self.c.save()
        self.client.force_login(self.admin)
        self.client.post(reverse("panel:revisar", args=[self.c.pk]), {"accion": "devolver", "comentario": "Falta dosis"})
        self.c.refresh_from_db()
        self.assertEqual((self.c.estado, self.c.comentario_revision), ("borrador", "Falta dosis"))
