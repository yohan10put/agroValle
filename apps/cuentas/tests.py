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

    def test_devolver_avisa_al_agronomo_que_envio(self):
        otro = Usuario.objects.create_user("agro2", password="x123456", rol="agronomo")
        self.client.force_login(self.agro)
        self.client.post(reverse("agronomo:enviar_revision", args=[self.c.pk]))
        self.client.force_login(self.admin)
        self.client.post(reverse("panel:revisar", args=[self.c.pk]), {"accion": "devolver", "comentario": "Falta dosis"})
        n = self.agro.notificaciones.get()
        self.assertIn("Papa", n.titulo)
        self.assertEqual(n.texto, "Falta dosis")
        self.assertEqual(n.url, reverse("agronomo:cultivo", args=[self.c.pk]))
        self.assertFalse(otro.notificaciones.exists())

    def test_devolver_sin_remitente_avisa_a_todos_los_agronomos(self):
        self.c.estado = "revision"
        self.c.save()
        self.client.force_login(self.admin)
        self.client.post(reverse("panel:revisar", args=[self.c.pk]), {"accion": "devolver"})
        self.assertEqual(self.agro.notificaciones.count(), 1)

    def test_no_se_publica_ni_devuelve_lo_que_no_esta_en_revision(self):
        self.client.force_login(self.admin)
        r = self.client.post(reverse("panel:revisar", args=[self.c.pk]), {"accion": "publicar"})
        self.assertRedirects(r, reverse("panel:revision"))
        self.c.refresh_from_db()
        self.assertEqual((self.c.estado, self.c.version), ("borrador", 0))
        r = self.client.get(reverse("panel:revisar", args=[self.c.pk]))
        self.assertNotContains(r, 'value="publicar"')
        self.assertContains(r, "No hay nada que revisar")

    def test_menu_muestra_contador_de_revision(self):
        self.client.force_login(self.admin)
        r = self.client.get(reverse("panel:inicio"))
        revision = next(i for i in r.context["menu_items"] if i["texto"] == "Revisión")
        self.assertEqual(revision["contador"], 0)
        self.c.estado = "revision"
        self.c.save()
        r = self.client.get(reverse("panel:inicio"))
        revision = next(i for i in r.context["menu_items"] if i["texto"] == "Revisión")
        self.assertEqual(revision["contador"], 1)


class ZonasComunidadesTests(TestCase):
    """Sección del panel para crear, renombrar y desactivar zonas y comunidades."""

    def setUp(self):
        self.admin = Usuario.objects.create_user("adm", password="x123456", rol="admin")
        self.agro = Usuario.objects.create_user("agro", password="x123456", rol="agronomo")
        self.zona = Zona.objects.create(nombre="Norte")
        self.com = Comunidad.objects.create(nombre="El Pajonal", zona=self.zona)
        self.client.force_login(self.admin)

    def test_solo_el_admin_entra(self):
        self.client.force_login(self.agro)
        r = self.client.get(reverse("panel:zonas"))
        self.assertNotEqual(r.status_code, 200)

    def test_crear_zona_y_comunidad(self):
        r = self.client.post(reverse("panel:zonas"), {"nueva-nombre": "Sur", "nueva-agronomo": self.agro.pk})
        sur = Zona.objects.get(nombre="Sur")
        self.assertRedirects(r, reverse("panel:zona", args=[sur.pk]))
        self.assertEqual(sur.agronomo, self.agro)
        self.assertTrue(sur.activa)
        self.client.post(reverse("panel:zona", args=[sur.pk]), {"com-nombre": "Guadalupe", "com-zona": sur.pk})
        self.assertTrue(Comunidad.objects.filter(nombre="Guadalupe", zona=sur, activa=True).exists())

    def test_nombres_repetidos_se_rechazan(self):
        r = self.client.post(reverse("panel:zonas"), {"nueva-nombre": "Norte"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Zona.objects.filter(nombre="Norte").count(), 1)
        r = self.client.post(reverse("panel:zona", args=[self.zona.pk]), {"com-nombre": "El Pajonal", "com-zona": self.zona.pk})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Comunidad.objects.filter(nombre="El Pajonal").count(), 1)

    def test_renombrar_zona_y_comunidad(self):
        self.client.post(reverse("panel:zona", args=[self.zona.pk]), {"nombre": "Zona Norte", "agronomo": ""})
        self.zona.refresh_from_db()
        self.assertEqual(self.zona.nombre, "Zona Norte")
        r = self.client.post(reverse("panel:comunidad", args=[self.com.pk]), {"nombre": "Pajonal", "zona": self.zona.pk})
        self.assertRedirects(r, reverse("panel:zona", args=[self.zona.pk]))
        self.com.refresh_from_db()
        self.assertEqual(self.com.nombre, "Pajonal")

    def test_desactivar_quita_la_comunidad_del_registro(self):
        registro = reverse("cuentas:registro")
        self.client.post(reverse("panel:comunidad_estado", args=[self.com.pk]))
        self.com.refresh_from_db()
        self.assertFalse(self.com.activa)
        self.client.logout()
        self.assertNotContains(self.client.get(registro), "El Pajonal")
        # Reactivar la comunidad pero desactivar la zona: tampoco se ofrece
        self.client.force_login(self.admin)
        self.client.post(reverse("panel:comunidad_estado", args=[self.com.pk]))
        self.client.post(reverse("panel:zona_estado", args=[self.zona.pk]))
        self.client.logout()
        self.assertNotContains(self.client.get(registro), "El Pajonal")


class AccesoRapidoTests(TestCase):
    def setUp(self):
        self.admin = Usuario.objects.create_user("admin", password="x123456", rol="admin")
        self.agro = Usuario.objects.create_user("agronomo", password="x123456", rol="agronomo")
        self.prod = Usuario.objects.create_user("71234567", password="x123456", rol="productor")
        self.comp = Usuario.objects.create_user("76666666", password="x123456", rol="comprador")

    def test_deshabilitado_fuera_de_debug(self):
        with self.settings(DEBUG=False):
            self.assertNotContains(self.client.get(reverse("cuentas:login")), "Inicio rápido por rol")
            r = self.client.post(reverse("cuentas:entrar_rapido"), {"rol": "admin"})
            self.assertEqual(r.status_code, 404)

    def test_inicia_sesion_por_rol_en_debug(self):
        with self.settings(DEBUG=True):
            self.assertContains(self.client.get(reverse("cuentas:login")), "Inicio rápido por rol")
            for rol, usuario in [
                ("admin", self.admin),
                ("agronomo", self.agro),
                ("productor", self.prod),
                ("comprador", self.comp),
            ]:
                r = self.client.post(reverse("cuentas:entrar_rapido"), {"rol": rol})
                self.assertRedirects(r, reverse("cuentas:inicio"), fetch_redirect_response=False)
                self.assertEqual(int(self.client.session["_auth_user_id"]), usuario.pk)

    def test_rol_invalido_en_debug_no_falla(self):
        with self.settings(DEBUG=True):
            r = self.client.post(reverse("cuentas:entrar_rapido"), {"rol": "desconocido"})
            self.assertRedirects(r, reverse("cuentas:login"))

    def test_panel_admin_muestra_nuevo_diseno_y_modulos(self):
        self.client.force_login(self.admin)
        r = self.client.get(reverse("panel:inicio"))
        self.assertEqual(r.status_code, 200)
        for texto in (
            "admin-sidebar",
            "Panel principal",
            "Actividad por cultivo",
            "Superficie por zona",
        ):
            self.assertContains(r, texto)
        for texto in (
            "t-modulos-todos",
            "dash-calendario",
            "Registros y diagnósticos recientes",
            "Equipo y productores",
            "Consultas y alertas recientes",
        ):
            self.assertNotContains(r, texto)
        self.client.force_login(self.prod)
        self.assertEqual(self.client.get(reverse("panel:inicio")).status_code, 403)

    def test_roles_no_admin_pueden_ir_a_portada_publica(self):
        for usuario in (self.agro, self.prod, self.comp):
            self.client.force_login(usuario)
            r = self.client.get(reverse("publico:inicio"))
            self.assertEqual(r.status_code, 200)
            self.assertTrue(any(i["texto"] == "Portada" and i["url"] == "/" for i in r.context["menu_items"]))
            if usuario in (self.agro, self.prod):
                self.assertTrue(any(i["texto"] == "Enfermedades" for i in r.context["menu_items"]))
                self.assertTrue(any(i["texto"] == "Detector" for i in r.context["menu_items"]))
        self.client.force_login(self.prod)
        r_mi = self.client.get(reverse("productor:inicio"))
        self.assertContains(r_mi, "Detector de enfermedades (foto)")
        self.assertContains(r_mi, "Ver enfermedades y plagas")


class FotoPerfilTests(TestCase):
    """Cambiar y quitar la foto de perfil."""

    def setUp(self):
        import tempfile

        self.media = tempfile.mkdtemp(prefix="agrovalle-perfil-")
        self.ajuste = self.settings(MEDIA_ROOT=self.media)
        self.ajuste.enable()
        self.u = Usuario.objects.create_user("admfoto", password="x", rol=Usuario.Rol.ADMIN, first_name="Ana")
        self.client.force_login(self.u)

    def tearDown(self):
        import shutil

        self.ajuste.disable()
        shutil.rmtree(self.media, ignore_errors=True)

    def _imagen(self, ancho=900, alto=600, nombre="foto.png"):
        from io import BytesIO

        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image

        buf = BytesIO()
        Image.new("RGB", (ancho, alto), (200, 80, 60)).save(buf, "PNG")
        return SimpleUploadedFile(nombre, buf.getvalue(), content_type="image/png")

    def test_sube_foto_recortada_y_se_ve_en_el_panel(self):
        from PIL import Image

        r = self.client.post(reverse("cuentas:perfil"), {"foto": self._imagen()})
        self.assertRedirects(r, reverse("cuentas:perfil"))
        self.u.refresh_from_db()
        self.assertTrue(self.u.foto.name.startswith("perfiles/"))
        with Image.open(self.u.foto.path) as im:
            self.assertEqual(im.size, (400, 400))
        self.assertContains(self.client.get(reverse("panel:inicio")), self.u.foto.url)

    def test_cambiar_foto_borra_la_anterior_y_quitar_la_elimina(self):
        import os

        self.client.post(reverse("cuentas:perfil"), {"foto": self._imagen()})
        self.u.refresh_from_db()
        primera = self.u.foto.path
        self.client.post(reverse("cuentas:perfil"), {"foto": self._imagen(300, 500)})
        self.u.refresh_from_db()
        self.assertFalse(os.path.exists(primera))
        segunda = self.u.foto.path
        self.client.post(reverse("cuentas:perfil"), {"accion": "quitar"})
        self.u.refresh_from_db()
        self.assertFalse(self.u.foto)
        self.assertFalse(os.path.exists(segunda))

    def test_rechaza_archivo_que_no_es_imagen(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        r = self.client.post(reverse("cuentas:perfil"), {"foto": SimpleUploadedFile("x.png", b"no soy imagen")})
        self.assertEqual(r.status_code, 200)
        self.u.refresh_from_db()
        self.assertFalse(self.u.foto)

    def test_requiere_sesion(self):
        self.client.logout()
        r = self.client.get(reverse("cuentas:perfil"))
        self.assertEqual(r.status_code, 302)


class NombrePerfilTests(TestCase):
    def setUp(self):
        self.u = Usuario.objects.create_user("admnom", password="x", rol=Usuario.Rol.ADMIN, first_name="Ana", last_name="Rojas")
        self.client.force_login(self.u)

    def test_cambia_nombre_y_apellido_sin_tocar_el_usuario(self):
        r = self.client.post(reverse("cuentas:perfil"), {"accion": "datos", "first_name": "  María  José ", "last_name": "Pérez"})
        self.assertRedirects(r, reverse("cuentas:perfil"))
        self.u.refresh_from_db()
        self.assertEqual((self.u.first_name, self.u.last_name, self.u.username), ("María José", "Pérez", "admnom"))
        self.assertContains(self.client.get(reverse("panel:inicio")), "María José Pérez")

    def test_nombre_vacio_no_se_guarda(self):
        r = self.client.post(reverse("cuentas:perfil"), {"accion": "datos", "first_name": "", "last_name": "X"})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Revise")
        self.u.refresh_from_db()
        self.assertEqual(self.u.first_name, "Ana")
