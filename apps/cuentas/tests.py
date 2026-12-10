from django.test import TestCase
from django.urls import reverse

from apps.catalogo.models import Actividad, Comunidad, Cultivo, Departamento, Etapa, Provincia, Zona

from .models import PERMISOS, Usuario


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

    def test_contrasena_debil_se_rechaza(self):
        for clave in ("123456", "12345678", "password", "71234567a"):
            r = self.client.post(reverse("cuentas:registro"), self.datos(password=clave))
            self.assertEqual(r.status_code, 200, clave)
            self.assertFalse(Usuario.objects.filter(username="71234567").exists(), clave)
        r = self.client.post(reverse("cuentas:registro"), self.datos(password="123"))
        self.assertContains(r, "8 caracteres")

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
        self.client.post(
            reverse("panel:revisar", args=[self.c.pk]), {"accion": "devolver", "comentario": "Falta dosis"}
        )
        self.c.refresh_from_db()
        self.assertEqual((self.c.estado, self.c.comentario_revision), ("borrador", "Falta dosis"))

    def test_devolver_avisa_al_agronomo_que_envio(self):
        otro = Usuario.objects.create_user("agro2", password="x123456", rol="agronomo")
        self.client.force_login(self.agro)
        self.client.post(reverse("agronomo:enviar_revision", args=[self.c.pk]))
        self.client.force_login(self.admin)
        self.client.post(
            reverse("panel:revisar", args=[self.c.pk]), {"accion": "devolver", "comentario": "Falta dosis"}
        )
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
        r = self.client.post(
            reverse("panel:zona", args=[self.zona.pk]), {"com-nombre": "El Pajonal", "com-zona": self.zona.pk}
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Comunidad.objects.filter(nombre="El Pajonal").count(), 1)

    def test_renombrar_zona_y_comunidad(self):
        self.client.post(reverse("panel:zona", args=[self.zona.pk]), {"nombre": "Zona Norte", "agronomo": ""})
        self.zona.refresh_from_db()
        self.assertEqual(self.zona.nombre, "Zona Norte")
        r = self.client.post(
            reverse("panel:comunidad", args=[self.com.pk]), {"nombre": "Pajonal", "zona": self.zona.pk}
        )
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
                # El Detector queda solo para el productor.
                tiene_detector = any(i["texto"] == "Detector" for i in r.context["menu_items"])
                self.assertEqual(tiene_detector, usuario == self.prod)
        self.client.force_login(self.prod)
        # En la portada el productor mantiene su barra lateral (sin menú superior).
        r = self.client.get(reverse("publico:inicio"))
        self.assertTrue(r.context["con_sidebar"])
        self.assertContains(r, "admin-sidebar")

    def test_inicio_productor_usa_barra_lateral_sin_accesos_ni_identidad(self):
        self.client.force_login(self.prod)
        r = self.client.get(reverse("productor:inicio"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "admin-sidebar")
        self.assertNotContains(r, "Accesos rápidos")
        self.assertNotContains(r, "Nuestra identidad")
        textos = [i["texto"] for i in r.context["menu_items"]]
        for esperado in ("Sembrar", "Consultas", "Parcelas", "Ofertas", "Detector", "Enfermedades", "Mi historial"):
            self.assertIn(esperado, textos)
        # El agrónomo también usa la barra lateral con su foto de perfil.
        self.client.force_login(self.agro)
        r = self.client.get(reverse("agronomo:inicio"))
        self.assertContains(r, "admin-sidebar")
        self.assertContains(r, "admin-avatar")
        self.assertNotContains(r, "Nuestra identidad")  # Misión y Visión solo en la portada
        self.assertNotContains(r, "Registrar productor")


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
        self.u = Usuario.objects.create_user(
            "admnom", password="x", rol=Usuario.Rol.ADMIN, first_name="Ana", last_name="Rojas"
        )
        self.client.force_login(self.u)

    def test_cambia_nombre_y_apellido_sin_tocar_el_usuario(self):
        r = self.client.post(
            reverse("cuentas:perfil"), {"accion": "datos", "first_name": "  María  José ", "last_name": "Pérez"}
        )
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


class RolesYPermisosTests(TestCase):
    def setUp(self):
        from .models import RolUsuario

        self.RolUsuario = RolUsuario
        self.admin = Usuario.objects.create_user("jefe", password="x", rol=Usuario.Rol.ADMIN, first_name="Jefa")
        self.agro = Usuario.objects.create_user("agro1", password="x", rol=Usuario.Rol.AGRONOMO)
        self.client.force_login(self.admin)

    def _crear_rol(self, nombre="Contador", tipo="admin"):
        r = self.client.post(reverse("panel:rol_nuevo"), {"nombre": nombre, "descripcion": "", "tipo": tipo})
        rol = self.RolUsuario.objects.get(nombre=nombre)
        self.assertRedirects(r, reverse("panel:rol", args=[rol.pk]))
        return rol

    def test_hay_cuatro_roles_de_sistema(self):
        self.assertEqual(
            set(self.RolUsuario.objects.filter(sistema=True).values_list("tipo", flat=True)),
            {"admin", "agronomo", "productor", "comprador"},
        )

    def test_menu_lateral_agrupa_personas_en_roles(self):
        r = self.client.get(reverse("panel:inicio"))
        textos = [i["texto"] for i in r.context["admin_menu_items"]]
        self.assertIn("Roles", textos)
        for quitado in ("Productores", "Agrónomos", "Compradores"):
            self.assertNotIn(quitado, textos)
        r = self.client.get(reverse("panel:productores"))
        activo = [i["texto"] for i in r.context["admin_menu_items"] if i["activo"]]
        self.assertEqual(activo, ["Roles"])
        self.assertContains(self.client.get(reverse("panel:roles")), "Productor")

    def test_rol_nuevo_de_administrador_tiene_todos_los_permisos(self):
        rol = self._crear_rol()
        self.assertEqual(rol.permisos_efectivos, set(c for c, _, _ in PERMISOS))
        r = self.client.post(
            reverse("panel:rol", args=[rol.pk]),
            {"first_name": "Luis", "last_name": "", "username": "conta", "telefono": "", "password": "secreto1"},
        )
        self.assertRedirects(r, reverse("panel:rol", args=[rol.pk]))
        conta = Usuario.objects.get(username="conta")
        self.assertEqual((conta.rol, conta.rol_asignado), ("admin", rol))
        self.client.force_login(conta)
        for nombre in ("panel:inicio", "panel:reportes", "panel:productores", "panel:roles", "panel:zonas"):
            self.assertEqual(self.client.get(reverse(nombre)).status_code, 200, nombre)

    def test_rol_nuevo_solo_administrador_o_agronomo(self):
        r = self.client.get(reverse("panel:rol_nuevo"))
        tipos = [v for v, _ in r.context["form"].fields["tipo"].choices]
        self.assertEqual(tipos, ["admin", "agronomo"])
        self.assertNotContains(r, 'type="checkbox"')
        self.assertContains(r, "Administrador: todos los permisos del panel")
        self.assertContains(r, "Agrónomo: todo lo que hace un agrónomo")
        r = self.client.post(reverse("panel:rol_nuevo"), {"nombre": "Otro", "descripcion": "", "tipo": "productor"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(self.RolUsuario.objects.filter(nombre="Otro").exists())

    def test_rol_de_agronomo_no_entra_al_panel(self):
        rol = self._crear_rol("Agrónomo jefe", tipo="agronomo")
        self.assertEqual(rol.permisos, [])
        u = Usuario.objects.create_user("aj", password="x", rol_asignado=rol)
        self.assertEqual(u.rol, "agronomo")
        self.client.force_login(u)
        self.assertEqual(self.client.get(reverse("agronomo:cultivos")).status_code, 200)
        self.assertEqual(self.client.get(reverse("panel:reportes")).status_code, 403)

    def test_administrador_de_sistema_no_cambia(self):
        adm = self.RolUsuario.de_sistema("admin")
        self.client.post(
            reverse("panel:rol_editar", args=[adm.pk]),
            {"nombre": "Otro", "descripcion": "Nueva", "tipo": "productor", "permisos": []},
        )
        adm.refresh_from_db()
        self.assertEqual((adm.nombre, adm.tipo, adm.descripcion), ("Administrador", "admin", "Nueva"))
        self.assertEqual(self.admin.permisos, adm.permisos_efectivos)
        self.assertEqual(self.client.post(reverse("panel:rol_eliminar", args=[adm.pk])).status_code, 403)

    def test_cambiar_rol_y_borrar(self):
        rol = self._crear_rol()
        otro = Usuario.objects.create_user("o1", password="x", rol="admin")
        self.client.post(reverse("panel:persona_rol", args=[otro.pk]), {"rol": rol.pk})
        otro.refresh_from_db()
        self.assertEqual(otro.rol_asignado, rol)
        # Con personas no se borra.
        self.client.post(reverse("panel:rol_eliminar", args=[rol.pk]))
        self.assertTrue(self.RolUsuario.objects.filter(pk=rol.pk).exists())
        # De vuelta al Administrador y ya se puede borrar.
        self.client.post(reverse("panel:persona_rol", args=[otro.pk]), {"rol": self.RolUsuario.de_sistema("admin").pk})
        otro.refresh_from_db()
        self.assertIsNone(otro.rol_asignado)
        self.client.post(reverse("panel:rol_eliminar", args=[rol.pk]))
        self.assertFalse(self.RolUsuario.objects.filter(pk=rol.pk).exists())

    def test_no_puede_cambiar_su_propio_rol_ni_pasar_a_otro_tipo(self):
        rol = self._crear_rol()
        self.client.post(reverse("panel:persona_rol", args=[self.admin.pk]), {"rol": rol.pk})
        self.admin.refresh_from_db()
        self.assertIsNone(self.admin.rol_asignado)
        prod = self.RolUsuario.de_sistema("productor")
        r = self.client.post(reverse("panel:persona_rol", args=[self.agro.pk]), {"rol": prod.pk})
        self.assertEqual(r.status_code, 404)

    def test_productor_y_agronomo_no_entran_a_roles(self):
        self.client.force_login(self.agro)
        self.assertEqual(self.client.get(reverse("panel:roles")).status_code, 403)
        self.assertEqual(self.client.get(reverse("panel:rol_nuevo")).status_code, 403)

    def test_crear_cuenta_va_en_ventana_y_se_reabre_si_hay_errores(self):
        rol = self._crear_rol()
        r = self.client.get(reverse("panel:rol", args=[rol.pk]))
        self.assertContains(r, 'data-abrir-dialogo="dlg-cuenta"')
        self.assertContains(r, '<dialog class="dialogo dialogo-form" id="dlg-cuenta"')
        self.assertNotContains(r, "showModal")
        r = self.client.post(reverse("panel:rol", args=[rol.pk]), {"first_name": "", "username": "", "password": ""})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "showModal")

    def test_rol_de_sistema_muestra_permisos_sin_casillas(self):
        adm = self.RolUsuario.de_sistema("admin")
        r = self.client.get(reverse("panel:rol_editar", args=[adm.pk]))
        self.assertNotContains(r, 'type="checkbox"')
        self.assertNotContains(r, "Permisos en el panel")
        self.assertContains(r, 'class="rol-permisos"')
        self.assertContains(r, ">Guardar</button>")
        r = self.client.get(reverse("panel:rol_editar", args=[self._crear_rol().pk]))
        self.assertNotContains(r, 'type="checkbox"')

    def test_nuevo_agronomo_en_ventana_flotante(self):
        r = self.client.get(reverse("panel:agronomos"))
        self.assertContains(r, 'data-abrir-dialogo="dlg-agronomo"')
        self.assertNotContains(r, "showModal")
        self.assertRedirects(self.client.get(reverse("panel:agronomo_nuevo")), reverse("panel:agronomos"))
        # Con datos faltantes, la lista se muestra de nuevo con la ventana abierta.
        r = self.client.post(reverse("panel:agronomo_nuevo"), {"first_name": "", "username": "", "password": ""})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "showModal")
        r = self.client.post(
            reverse("panel:agronomo_nuevo"),
            {
                "first_name": "Luis",
                "last_name": "Paz",
                "username": "lpaz",
                "telefono": "",
                "email": "",
                "password": "secreta1",
            },
        )
        self.assertRedirects(r, reverse("panel:agronomos"))
        self.assertTrue(Usuario.objects.filter(username="lpaz", rol=Usuario.Rol.AGRONOMO).exists())

    def test_editar_agronomo_en_ventana_flotante(self):
        a = Usuario.objects.create_user("ana", password="vieja123", rol=Usuario.Rol.AGRONOMO, first_name="Ana")
        r = self.client.get(reverse("panel:agronomos"))
        self.assertContains(r, f'data-abrir-dialogo="dlg-editar-{a.pk}"')
        url = reverse("panel:agronomo_editar", args=[a.pk])
        p = f"e{a.pk}-"
        # Error: nombre vacío → vuelve la lista con esa ventana abierta.
        r = self.client.post(url, {p + "first_name": "", p + "username": "ana"})
        self.assertContains(r, f"dlg-editar-{a.pk}")
        self.assertContains(r, "showModal")
        # Corrige el nombre sin tocar la contraseña.
        r = self.client.post(
            url,
            {
                p + "first_name": "Ana María",
                p + "last_name": "Rojas",
                p + "username": "ana",
                p + "telefono": "71111111",
                p + "email": "",
                p + "password": "",
            },
        )
        self.assertRedirects(r, reverse("panel:agronomos"))
        a.refresh_from_db()
        self.assertEqual(a.first_name, "Ana María")
        self.assertEqual(a.telefono, "71111111")
        self.assertTrue(a.check_password("vieja123"))


class TerritorioTests(ZonasComunidadesTests):
    """Departamento → provincias → municipios (zonas) → comunidades."""

    def test_crear_departamento_provincia_y_municipio(self):
        r = self.client.post(reverse("panel:zonas"), {"accion": "departamento", "dep-nombre": "Chuquisaca"})
        dep = Departamento.objects.get(nombre="Chuquisaca")
        self.assertRedirects(r, reverse("panel:zonas") + f"#dep-{dep.pk}", fetch_redirect_response=False)
        self.client.post(
            reverse("panel:zonas"), {"accion": "provincia", "prov-departamento": dep.pk, "prov-nombre": "Oropeza"}
        )
        prov = Provincia.objects.get(nombre="Oropeza", departamento=dep)
        r = self.client.post(
            reverse("panel:zonas"),
            {
                "accion": "municipio",
                "nueva-provincia": prov.pk,
                "nueva-nombre": "Sucre",
                "nueva-agronomo": self.agro.pk,
            },
        )
        sucre = Zona.objects.get(nombre="Sucre")
        self.assertRedirects(r, reverse("panel:zona", args=[sucre.pk]))
        self.assertEqual((sucre.provincia, sucre.agronomo), (prov, self.agro))
        r = self.client.get(reverse("panel:zonas"))
        self.assertContains(r, "Chuquisaca")
        self.assertContains(r, "Oropeza")
        self.assertContains(self.client.get(reverse("panel:provincia", args=[prov.pk])), "Sucre")

    def test_municipio_sin_provincia_aparece_para_ubicar(self):
        r = self.client.get(reverse("panel:zonas"))
        self.assertContains(r, "Municipios sin provincia")

    def test_provincia_repetida_en_el_mismo_departamento(self):
        dep, _ = Departamento.objects.get_or_create(nombre="Santa Cruz")
        Provincia.objects.get_or_create(departamento=dep, nombre="Vallegrande")
        r = self.client.post(
            reverse("panel:zonas"), {"accion": "provincia", "prov-departamento": dep.pk, "prov-nombre": "Vallegrande"}
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Provincia.objects.filter(nombre="Vallegrande").count(), 1)

    def test_solo_se_elimina_vacia(self):
        dep = Departamento.objects.create(nombre="Tarija")
        prov = Provincia.objects.create(departamento=dep, nombre="Cercado")
        self.zona.provincia = prov
        self.zona.save()
        self.client.post(reverse("panel:provincia", args=[prov.pk]), {"accion": "eliminar"})
        self.assertTrue(Provincia.objects.filter(pk=prov.pk).exists())
        self.client.post(reverse("panel:departamento", args=[dep.pk]), {"accion": "eliminar"})
        self.assertTrue(Departamento.objects.filter(pk=dep.pk).exists())
        self.zona.provincia = None
        self.zona.save()
        self.client.post(reverse("panel:provincia", args=[prov.pk]), {"accion": "eliminar"})
        self.assertFalse(Provincia.objects.filter(pk=prov.pk).exists())

    def test_renombrar_provincia(self):
        dep, _ = Departamento.objects.get_or_create(nombre="Santa Cruz")
        prov = Provincia.objects.create(departamento=dep, nombre="Valle")
        self.client.post(
            reverse("panel:provincia", args=[prov.pk]),
            {"accion": "editar", "prov-nombre": "Valle Alto", "prov-departamento": dep.pk},
        )
        prov.refresh_from_db()
        self.assertEqual(prov.nombre, "Valle Alto")

    def test_santa_cruz_tiene_sus_15_provincias(self):
        dep = Departamento.objects.get(nombre="Santa Cruz")
        self.assertEqual(dep.provincias.count(), 15)
        self.assertTrue(dep.provincias.filter(nombre="Vallegrande").exists())

    def test_crear_municipio_desde_la_provincia(self):
        prov = Provincia.objects.get(nombre="Vallegrande")
        r = self.client.post(
            reverse("panel:provincia", args=[prov.pk]),
            {"accion": "municipio", "nueva-nombre": "Nuevo", "nueva-agronomo": ""},
        )
        z = Zona.objects.get(nombre="Nuevo")
        self.assertRedirects(r, reverse("panel:zona", args=[z.pk]))
        self.assertEqual(z.provincia, prov)


class MunicipioUbicadoTests(ZonasComunidadesTests):
    def test_no_se_cambia_de_provincia_al_editar(self):
        prov = Provincia.objects.get(nombre="Vallegrande")
        otra = Provincia.objects.get(nombre="Sara")
        self.zona.provincia = prov
        self.zona.save()
        r = self.client.get(reverse("panel:zona", args=[self.zona.pk]))
        self.assertNotContains(r, 'name="provincia"')
        self.client.post(
            reverse("panel:zona", args=[self.zona.pk]), {"nombre": "Norte", "agronomo": "", "provincia": otra.pk}
        )
        self.zona.refresh_from_db()
        self.assertEqual(self.zona.provincia, prov)


class PaginaErrorTests(TestCase):
    """La página de error tiene salida (Volver / Ir al inicio) y textos naturales."""

    def test_pagina_inexistente_ofrece_salida(self):
        r = self.client.get("/no-existe-esta-pagina/")
        self.assertContains(r, "Error 404", status_code=404)
        self.assertContains(r, "Ir al inicio", status_code=404)
        self.assertContains(r, ">Volver<", status_code=404)

    def test_persona_borrada_con_texto_natural(self):
        from django.http import Http404

        from .errores import motivo_de_excepcion

        self.assertEqual(
            motivo_de_excepcion(Http404("No Usuario matches the given query.")),
            "Esta persona no existe o fue borrada.",
        )


class TelefonoSoloNumerosTests(TestCase):
    def test_celular_con_letras_no_se_acepta(self):
        from django import forms as djforms

        from .forms import normalizar_celular, telefono_opcional

        self.assertEqual(normalizar_celular("+591 712-34567"), "71234567")
        for malo in ("7123456a", "71a34567", "siete"):
            with self.assertRaises(djforms.ValidationError):
                normalizar_celular(malo)
            with self.assertRaises(djforms.ValidationError):
                telefono_opcional(malo)
        self.assertEqual(telefono_opcional(""), "")
        self.assertEqual(telefono_opcional("4 642 1234"), "46421234")

    def test_registro_rechaza_celular_con_letras(self):
        zona = Zona.objects.create(nombre="Z")
        com = Comunidad.objects.create(nombre="C", zona=zona)
        r = self.client.post(reverse("cuentas:registro"), {
            "first_name": "Juan", "last_name": "Pérez", "telefono": "7123456x", "comunidad": com.pk, "password": "secreto1",
        })
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "solo lleva números")
        self.assertFalse(Usuario.objects.filter(first_name="Juan").exists())

    def test_entrar_con_usuario_sigue_funcionando(self):
        Usuario.objects.create_user("agro", password="x123456", rol="agronomo")
        r = self.client.post(reverse("cuentas:login"), {"username": "agro", "password": "x123456"})
        self.assertEqual(r.status_code, 302)
