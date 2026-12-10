import io
import shutil
import tempfile

from unittest.mock import patch

from django.contrib.staticfiles import finders
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image, ImageDraw

from apps.catalogo.models import Cultivo
from apps.cuentas.models import Usuario

from .analisis import analizar_imagen_planta
from .models import AnalisisImagen, ConfiguracionIA, Enfermedad


def _imagen_prueba(fondo=(65, 135, 55), mancha=None):
    im = Image.new("RGB", (120, 120), fondo)
    if mancha:
        draw = ImageDraw.Draw(im)
        draw.ellipse((20, 20, 95, 95), fill=mancha)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return SimpleUploadedFile("hoja.png", buf.getvalue(), content_type="image/png")


class EnfermedadesTests(TestCase):
    def setUp(self):
        self.admin = Usuario.objects.create_user("admin", password="x123456", rol="admin")
        self.agro = Usuario.objects.create_user("agro", password="x123456", rol="agronomo")
        self.prod = Usuario.objects.create_user("71234567", password="x123456", rol="productor")
        self.papa = Cultivo.objects.create(nombre="Papa", tipo_inicio="directa")
        self.papa.publicar()
        self.tomate = Cultivo.objects.create(nombre="Tomate", tipo_inicio="trasplante")
        self.tomate.publicar()
        self.e_papa = Enfermedad.objects.create(
            cultivo=self.papa,
            slug="tizon-tardio-papa",
            nombre="Tizón tardío",
            nombre_cientifico="Phytophthora infestans",
            tipo=Enfermedad.Tipo.HONGO,
            gravedad=Enfermedad.Gravedad.ALTA,
            descripcion="Manchas café oscuras en bordes de hojas.",
            como_afecta="Seca el follaje y pudre tubérculos.",
            como_combatir="Semilla sana y aporque alto.",
        )
        self.e_tomate = Enfermedad.objects.create(
            cultivo=self.tomate,
            nombre="Marchitez bacteriana",
            tipo=Enfermedad.Tipo.BACTERIA,
            gravedad=Enfermedad.Gravedad.ALTA,
            descripcion="Marchitez repentina de brotes.",
            como_afecta="Mata plantas en producción.",
            como_combatir="Retirar plantas enfermas y desinfectar tijeras.",
        )

    def test_catalogo_publico_y_filtros(self):
        r = self.client.get(reverse("enfermedades:lista"))
        self.assertContains(r, "Tizón tardío")
        self.assertContains(r, "Marchitez bacteriana")

        r = self.client.get(reverse("enfermedades:lista"), {"cultivo": "papa"})
        self.assertContains(r, "Tizón tardío")
        self.assertNotContains(r, "Marchitez bacteriana")

        r = self.client.get(reverse("enfermedades:lista"), {"q": "tubérculos"})
        self.assertContains(r, "Tizón tardío")
        self.assertNotContains(r, "Marchitez bacteriana")

    def test_detalle_muestra_secciones_y_oculta_inactivas(self):
        r = self.client.get(reverse("enfermedades:detalle", args=[self.e_papa.slug]))
        self.assertContains(r, "Descripción y síntomas")
        self.assertContains(r, "Cómo afecta al cultivo")
        self.assertContains(r, "Cómo combatirla")
        self.assertContains(r, "tizon-tardio-papa/01.webp")

        self.e_papa.activa = False
        self.e_papa.save()
        self.assertEqual(self.client.get(reverse("enfermedades:detalle", args=[self.e_papa.slug])).status_code, 404)

        self.client.force_login(self.agro)
        self.assertEqual(self.client.get(reverse("enfermedades:detalle", args=[self.e_papa.slug])).status_code, 200)

    def test_ficha_cultivo_y_consulta_prefill(self):
        r = self.client.get(reverse("publico:ficha", args=["papa"]))
        self.assertContains(r, "Enfermedades frecuentes en papa")
        self.assertContains(r, "Tizón tardío")

        self.client.force_login(self.prod)
        r = self.client.get(reverse("consultas:nueva"), {"asunto": "Tizón tardío (Papa)"})
        self.assertContains(r, "Tizón tardío (Papa)")

    def test_permisos_y_gestion_agronomo(self):
        self.client.force_login(self.prod)
        self.assertEqual(self.client.get(reverse("enfermedades:gestion")).status_code, 403)

        self.client.force_login(self.agro)
        r = self.client.post(
            reverse("enfermedades:nueva"),
            {
                "cultivo": self.papa.pk,
                "nombre": "Sarna común",
                "nombre_cientifico": "Streptomyces scabies",
                "tipo": "bacteria",
                "gravedad": "baja",
                "parte_afectada": "hoja",
                "descripcion": "Lesiones corchosas en la piel.",
                "como_afecta": "Afea la presentación del tubérculo.",
                "como_combatir": "Mantener humedad uniforme en tuberización.",
                "activa": "on",
            },
        )
        nueva = Enfermedad.objects.get(nombre="Sarna común")
        self.assertRedirects(r, reverse("enfermedades:detalle", args=[nueva.slug]))

        # No permite duplicar nombre en el mismo cultivo
        r = self.client.post(
            reverse("enfermedades:nueva"),
            {
                "cultivo": self.papa.pk,
                "nombre": "sarna común",
                "tipo": "bacteria",
                "gravedad": "baja",
                "parte_afectada": "hoja",
                "descripcion": "x",
                "como_afecta": "y",
                "como_combatir": "z",
            },
        )
        self.assertContains(r, "Ya existe una enfermedad")
        # Parte afectada: todas las opciones, con nombres cortos (sin «/ …»).
        r = self.client.get(reverse("enfermedades:nueva"))
        self.assertContains(r, '<option value="hoja" selected>Hojas</option>', html=True)
        self.assertContains(r, '<option value="raiz">Raíz</option>', html=True)
        for viejo in ("Follaje", "Cuello", "Mazorca", "Tubérculo"):
            self.assertNotContains(r, viejo)

        self.client.post(reverse("enfermedades:estado", args=[nueva.pk]))
        nueva.refresh_from_db()
        self.assertFalse(nueva.activa)

        self.client.post(reverse("enfermedades:eliminar", args=[nueva.pk]))
        self.assertFalse(Enfermedad.objects.filter(pk=nueva.pk).exists())


class CargaEnfermedadesTests(TestCase):
    def test_comando_carga_enfermedades_y_plagas_con_fotos_reales(self):
        call_command("cargar_datos_iniciales", stdout=io.StringIO())
        call_command("cargar_enfermedades", stdout=io.StringIO())
        self.assertEqual(Enfermedad.objects.count(), 38)
        self.assertTrue(Enfermedad.objects.filter(slug="gusano-cogollero-maiz", tipo="plaga").exists())
        self.assertTrue(Enfermedad.objects.filter(slug="tizon-tardio-tomate").exists())
        self.assertFalse(
            Enfermedad.objects.filter(
                slug__in=(
                    "antracnosis-pepino",
                    "podredumbre-blanca-esclerotinia-zanahoria",
                    "pudricion-blanda-nematodos-zanahoria",
                )
            ).exists()
        )
        # Sin fotos libres que muestren la plaga sobre ese mismo cultivo: el
        # detector usa solo su perfil_visual hasta que el agrónomo suba fotos.
        sin_fotos = {
            "gorgojo-andes-papa",
            "pulguilla-saltona-papa",
            "trips-pepino",
            "gusano-cortador-zanahoria",
            "minador-hoja-zanahoria",
            "pudricion-blanda-bacteriana-zanahoria",
        }
        for e in Enfermedad.objects.all():
            refs = e.referencias_visuales()
            if e.slug not in sin_fotos:
                self.assertGreaterEqual(len(refs), 1, f"Faltan fotos en carpeta para {e.slug}")
            self.assertTrue(bool(e.perfil_visual), f"Falta perfil_visual para {e.slug}")


class AnalisisImagenTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.media_tmp = tempfile.mkdtemp()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.media_tmp, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        call_command("cargar_datos_iniciales", stdout=io.StringIO())
        call_command("cargar_enfermedades", stdout=io.StringIO())
        self.prod = Usuario.objects.create_user("71234599", password="x123456", rol="productor")
        self.otro = Usuario.objects.create_user("71234588", password="x123456", rol="productor")
        self.pepino = Cultivo.objects.get(nombre="Pepino")
        self.papa = Cultivo.objects.get(nombre="Papa")

    def test_borrar_analisis_solo_su_dueno(self):
        with override_settings(MEDIA_ROOT=self.media_tmp):
            self.client.force_login(self.prod)
            self.client.post(
                reverse("enfermedades:diagnosticar"),
                {"cultivo": self.pepino.pk, "foto": _imagen_prueba(fondo=(70, 140, 60), mancha=(248, 248, 248))},
            )
            a = AnalisisImagen.objects.get()
            url = reverse("enfermedades:eliminar_analisis", args=[a.pk])

            # Otro productor no puede borrarlo
            self.client.force_login(self.otro)
            self.assertEqual(self.client.post(url).status_code, 403)
            self.assertTrue(AnalisisImagen.objects.filter(pk=a.pk).exists())

            # Con GET no se borra nada
            self.client.force_login(self.prod)
            self.assertEqual(self.client.get(url).status_code, 405)
            self.assertTrue(AnalisisImagen.objects.filter(pk=a.pk).exists())

            # Su dueño sí
            r = self.client.post(url)
            self.assertRedirects(r, reverse("enfermedades:diagnosticar"))
            self.assertFalse(AnalisisImagen.objects.filter(pk=a.pk).exists())

    def test_diagnostico_detecta_oidio_blanco_en_pepino(self):
        with override_settings(MEDIA_ROOT=self.media_tmp):
            self.client.force_login(self.prod)
            r = self.client.post(
                reverse("enfermedades:diagnosticar"),
                {
                    "cultivo": self.pepino.pk,
                    "parte_afectada": "hoja",
                    "foto": _imagen_prueba(fondo=(70, 140, 60), mancha=(248, 248, 248)),
                    "nota": "polvo blanco en la hoja",
                },
            )
            a = AnalisisImagen.objects.get()
            self.assertRedirects(r, reverse("enfermedades:resultado", args=[a.pk]))
            self.assertEqual(a.enfermedad_principal.slug, "oidio-pepino")
            self.assertGreaterEqual(a.confianza_pct, 50)
            self.assertGreater(a.detalles_imagen["blanco_pct"], 25)
            resp = self.client.get(reverse("enfermedades:resultado", args=[a.pk]))
            self.assertContains(resp, f"{a.confianza_pct}%")
            self.assertContains(resp, "Cómo combatirla")

            # Otro productor no puede ver análisis ajeno
            self.client.force_login(self.otro)
            self.assertEqual(self.client.get(reverse("enfermedades:resultado", args=[a.pk])).status_code, 403)

    def test_diagnostico_hoja_sana_y_tizon_oscuro_en_papa(self):
        with override_settings(MEDIA_ROOT=self.media_tmp):
            self.client.force_login(self.prod)
            self.client.post(
                reverse("enfermedades:diagnosticar"),
                {"cultivo": self.papa.pk, "parte_afectada": "hoja", "foto": _imagen_prueba(fondo=(60, 145, 50))},
            )
            sana = AnalisisImagen.objects.first()
            self.assertEqual(sana.estado_salud, "sana")

            self.client.post(
                reverse("enfermedades:diagnosticar"),
                {
                    "cultivo": self.papa.pk,
                    "parte_afectada": "hoja",
                    "foto": _imagen_prueba(fondo=(65, 130, 50), mancha=(45, 28, 18)),
                },
            )
            enferma = AnalisisImagen.objects.first()
            self.assertEqual(enferma.enfermedad_principal.slug, "tizon-tardio-papa")
            self.assertEqual(enferma.estado_salud, "enferma")

    def test_comparacion_real_contra_varias_imagenes_cargadas(self):
        with override_settings(MEDIA_ROOT=self.media_tmp):
            # 1. Sin indicar cultivo, recorte real de una foto del catálogo debe reconocer su enfermedad o plaga
            for slug in ("tizon-tardio-papa", "roya-comun-maiz", "oidio-pepino", "gusano-cogollero-maiz"):
                ruta = finders.find(f"img/enfermedades/{slug}/01.webp")
                with Image.open(ruta) as im:
                    w, h = im.size
                    recorte = im.crop((int(w * 0.08), int(h * 0.08), int(w * 0.92), int(h * 0.92)))
                    buf = io.BytesIO()
                    recorte.save(buf, format="JPEG", quality=82)
                    buf.seek(0)
                    res = analizar_imagen_planta(buf)
                self.assertEqual(res["candidatos"][0]["slug"], slug)
                self.assertGreaterEqual(res["candidatos"][0]["porcentaje"], 75)

            # 2. Agrónomo sube múltiples fotos a una enfermedad y el escáner compara contra ellas
            agro = Usuario.objects.create_user("agro_gal", password="x123456", rol="agronomo")
            enf = Enfermedad.objects.get(slug="sarna-comun-papa")
            self.client.force_login(agro)
            foto_a = _imagen_prueba(fondo=(165, 95, 55), mancha=(90, 45, 25))
            foto_b = _imagen_prueba(fondo=(150, 88, 50), mancha=(110, 60, 35))
            r = self.client.post(
                reverse("enfermedades:agregar_imagenes", args=[enf.pk]),
                {"galeria": [foto_a, foto_b]},
            )
            self.assertRedirects(r, reverse("enfermedades:detalle", args=[enf.slug]))
            self.assertEqual(enf.imagenes.count(), 2)
            self.assertTrue(all("hist_centro" in im.firma for im in enf.imagenes.all()))

            # Una foto parecida a las nuevas imágenes cargadas debe coincidir con sarna-comun-papa
            consulta_foto = _imagen_prueba(fondo=(162, 92, 52), mancha=(92, 48, 28))
            res2 = analizar_imagen_planta(consulta_foto, cultivo=self.papa)
            self.assertEqual(res2["candidatos"][0]["slug"], "sarna-comun-papa")
            self.assertGreaterEqual(res2["candidatos"][0]["porcentaje"], 75)

            # Eliminar una imagen de galería
            primera = enf.imagenes.first()
            self.client.post(reverse("enfermedades:eliminar_imagen", args=[primera.pk]))
            self.assertEqual(enf.imagenes.count(), 1)

            # Admin puede editar nota/imagen, establecer como portada y eliminar vía rutas unificadas
            admin = Usuario.objects.create_user("admin_gal", password="x123456", rol="admin")
            restante = enf.imagenes.first()
            self.client.force_login(self.prod)
            self.assertEqual(
                self.client.get(
                    reverse("enfermedades:editar_foto", args=[enf.pk]), {"origen": "galeria", "ref": str(restante.pk)}
                ).status_code,
                403,
            )

            self.client.force_login(admin)
            reemplazo = _imagen_prueba(fondo=(180, 110, 60), mancha=(90, 40, 20))
            r_ed = self.client.post(
                reverse("enfermedades:editar_foto", args=[enf.pk]),
                {
                    "origen": "galeria",
                    "ref": str(restante.pk),
                    "etiqueta": "Tubérculo con costras",
                    "imagen": reemplazo,
                },
            )
            self.assertRedirects(r_ed, reverse("enfermedades:detalle", args=[enf.slug]))
            restante.refresh_from_db()
            self.assertEqual(restante.descripcion, "Tubérculo con costras")

            # Establecer como portada
            self.client.post(
                reverse("enfermedades:portada_foto", args=[enf.pk]),
                {"origen": "galeria", "ref": str(restante.pk)},
            )
            enf.refresh_from_db()
            self.assertTrue(bool(enf.imagen))

            # Seguridad: intento de path traversal devuelve 404
            self.assertEqual(
                self.client.post(
                    reverse("enfermedades:eliminar_foto", args=[enf.pk]),
                    {"origen": "carpeta", "ref": "../../settings.py"},
                ).status_code,
                404,
            )

            # Eliminar foto principal
            self.client.post(
                reverse("enfermedades:eliminar_foto", args=[enf.pk]),
                {"origen": "principal", "ref": "principal"},
            )
            enf.refresh_from_db()
            self.assertFalse(bool(enf.imagen))

            # Eliminar foto de galería con eliminar_foto
            self.client.post(
                reverse("enfermedades:eliminar_foto", args=[enf.pk]),
                {"origen": "galeria", "ref": str(restante.pk)},
            )
            self.assertEqual(enf.imagenes.count(), 0)

    def test_configurar_clave_gemini_y_opcion_internet(self):
        with override_settings(MEDIA_ROOT=self.media_tmp):
            admin = Usuario.objects.create_user("admin_ia", password="x123456", rol="admin")
            agro = Usuario.objects.create_user("agro_ia", password="x123456", rol="agronomo")

            # Solo el admin puede guardar la clave Gemini
            self.client.force_login(agro)
            r = self.client.post(reverse("enfermedades:gestion"), {"accion": "clave_gemini", "clave_gemini": "secret"})
            self.assertEqual(r.status_code, 403)

            self.client.force_login(admin)
            self.client.post(
                reverse("enfermedades:gestion"), {"accion": "clave_gemini", "clave_gemini": "AIza-test-123"}
            )
            self.assertEqual(ConfiguracionIA.clave_activa(), "AIza-test-123")

            # Con usar_ia_internet=True llama a Gemini y devuelve su resultado estructurado
            roya = Enfermedad.objects.get(slug="roya-comun-maiz")

            class RespFalsa:
                status_code = 200

                def raise_for_status(self):
                    return None

                def json(self):
                    return {
                        "candidates": [
                            {
                                "content": {
                                    "parts": [
                                        {
                                            "text": f'{{"estado_salud":"enferma","resumen":"Roya en hoja de '
                                                    'maíz","candidatos":'
                                                    f'[{{"id":{roya.pk},"porcentaje":91,"razon":"Pústulas '
                                                    f'marrón-rojizas en hoja de maíz"}}]}}'
                                        }
                                    ]
                                }
                            }
                        ]
                    }

            self.client.force_login(self.prod)
            with patch("requests.post", return_value=RespFalsa()) as mocked:
                r = self.client.post(
                    reverse("enfermedades:diagnosticar"),
                    {"foto": _imagen_prueba(fondo=(70, 140, 60)), "usar_ia_internet": "on"},
                )
            self.assertTrue(mocked.called)
            a = AnalisisImagen.objects.first()
            self.assertRedirects(r, reverse("enfermedades:resultado", args=[a.pk]))
            self.assertEqual(a.enfermedad_principal_id, roya.pk)
            self.assertEqual(a.confianza_pct, 91)
            self.assertIn("Gemini", a.detalles_imagen["modo"])

    def test_imagen_que_no_es_planta_no_inventa_enfermedades(self):
        with override_settings(MEDIA_ROOT=self.media_tmp):
            self.client.force_login(self.prod)
            # 1. Modo local con imagen que no corresponde a planta (pared / rostro sintético)
            no_planta = _imagen_prueba(fondo=(210, 165, 135), mancha=(160, 160, 165))
            r_local = self.client.post(
                reverse("enfermedades:diagnosticar"),
                {"parte_afectada": "hoja", "foto": no_planta},
            )
            a_local = AnalisisImagen.objects.first()
            self.assertRedirects(r_local, reverse("enfermedades:resultado", args=[a_local.pk]))
            self.assertEqual(a_local.estado_salud, "no_planta")
            self.assertIsNone(a_local.enfermedad_principal)
            self.assertEqual(a_local.confianza_pct, 0)
            self.assertEqual(a_local.resultados, [])
            resp_local = self.client.get(reverse("enfermedades:resultado", args=[a_local.pk]))
            self.assertContains(resp_local, "Imagen no corresponde a un cultivo")
            self.assertNotContains(resp_local, "Cómo combatirla")

            # 2. Modo Gemini IA devolviendo no_planta no debe caer en fallback local
            admin = Usuario.objects.create_user("admin_np", password="x123456", rol="admin")
            self.client.force_login(admin)
            self.client.post(
                reverse("enfermedades:gestion"), {"accion": "clave_gemini", "clave_gemini": "AIza-test-123"}
            )

            class RespNoPlanta:
                status_code = 200

                def raise_for_status(self):
                    return None

                def json(self):
                    return {
                        "candidates": [
                            {
                                "content": {
                                    "parts": [
                                        {
                                            "text": '{"estado_salud":"no_planta","resumen":"Se observa un retrato '
                                                    'humano, no un cultivo agrícola.","candidatos":[]}'
                                        }
                                    ]
                                }
                            }
                        ]
                    }

            self.client.force_login(self.prod)
            with patch("requests.post", return_value=RespNoPlanta()) as mocked:
                r_ia = self.client.post(
                    reverse("enfermedades:diagnosticar"),
                    {"foto": _imagen_prueba(fondo=(210, 165, 135), mancha=(140, 60, 60)), "usar_ia_internet": "on"},
                )
            self.assertTrue(mocked.called)
            a_ia = AnalisisImagen.objects.first()
            self.assertRedirects(r_ia, reverse("enfermedades:resultado", args=[a_ia.pk]))
            self.assertEqual(a_ia.estado_salud, "no_planta")
            self.assertIsNone(a_ia.enfermedad_principal)
            self.assertEqual(a_ia.resultados, [])
            self.assertIn("Gemini", a_ia.detalles_imagen["modo"])
            self.assertIn("retrato humano", a_ia.resumen)

    def test_analizador_requiere_iniciar_sesion_pero_catalogo_es_publico(self):
        # Visitante sin sesión sí puede ver la guía pública y fichas de enfermedades
        self.assertEqual(self.client.get(reverse("enfermedades:lista")).status_code, 200)
        self.assertEqual(
            self.client.get(reverse("enfermedades:detalle", args=["tizon-tardio-papa"])).status_code, 200
        )

        # Al intentar usar el detector (GET o POST) sin iniciar sesión, pide login
        url_diag = reverse("enfermedades:diagnosticar")
        r_get = self.client.get(url_diag)
        self.assertRedirects(r_get, f"{reverse('cuentas:login')}?next={url_diag}")

        r_post = self.client.post(url_diag, {"foto": _imagen_prueba()}, follow=True)
        self.assertRedirects(r_post, f"{reverse('cuentas:login')}?next={url_diag}")
        self.assertContains(r_post, "Inicia sesión para usar el detector de enfermedades con foto.")
        self.assertEqual(AnalisisImagen.objects.count(), 0)

        # Un productor con sesión iniciada sí puede acceder al detector
        self.client.force_login(self.prod)
        self.assertEqual(self.client.get(url_diag).status_code, 200)
