from unittest import mock

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.cuentas.models import Usuario
from config.contenido_sitio import SITIO

from . import clima
from .models import TextoEditable


class TextosEditablesTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = Usuario.objects.create_user("admin", password="x123456", rol="admin")

    def datos(self, **cambios):
        d = {
            "portada.titulo": SITIO["portada"]["titulo"],
            "portada.subtitulo": SITIO["portada"]["subtitulo"],
            "mision": SITIO["mision"],
            "vision": SITIO["vision"],
        }
        d.update(cambios)
        return d

    def test_solo_el_admin_edita(self):
        prod = Usuario.objects.create_user("71234567", password="x123456", rol="productor")
        self.client.force_login(prod)
        self.assertEqual(self.client.get(reverse("sitio:textos")).status_code, 403)
        self.assertNotContains(self.client.get(reverse("publico:inicio")), reverse("sitio:textos"))

    def test_guardar_cambia_la_portada_y_restaurar_vuelve(self):
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse("publico:inicio")), reverse("sitio:textos"))
        self.client.post(reverse("sitio:textos"), self.datos(mision="Misión nueva de prueba"))
        self.assertEqual(TextoEditable.objects.count(), 1)   # solo se guarda lo que cambió
        self.client.logout()
        self.assertContains(self.client.get(reverse("publico:inicio")), "Misión nueva de prueba")

        self.client.force_login(self.admin)
        self.client.post(reverse("sitio:textos"), {"accion": "restaurar"})
        self.assertFalse(TextoEditable.objects.exists())
        r = self.client.get(reverse("publico:inicio"))
        self.assertNotContains(r, "Misión nueva de prueba")
        self.assertContains(r, SITIO["mision"][:40])


class ClimaTests(TestCase):
    def setUp(self):
        cache.clear()

    @override_settings(CLIMA_ACTIVO=True)
    def test_muestra_el_clima_real(self):
        datos = {"lugar": "Vallegrande", "temperatura": 21, "humedad": 58, "estado": "Despejado"}
        with mock.patch.object(clima, "_consultar", return_value=datos):
            r = self.client.get(reverse("publico:inicio"))
        self.assertContains(r, "Vallegrande · 21°C Despejado · Humedad 58%")

    def test_promedia_modelos_y_toma_el_estado_mayoritario(self):
        lecturas = [
            {"temperature_2m": 16.2, "relative_humidity_2m": 100, "weather_code": 45},   # niebla (atípico)
            {"temperature_2m": 15.8, "relative_humidity_2m": 97, "weather_code": 3},
            {"temperature_2m": 17.2, "relative_humidity_2m": 91, "weather_code": 3},
        ]
        datos = clima.combinar(lecturas)
        self.assertEqual((datos["temperatura"], datos["humedad"], datos["estado"]), (16, 96, "Nublado"))

    def test_si_todos_difieren_manda_el_primer_modelo(self):
        lecturas = [
            {"temperature_2m": 20, "relative_humidity_2m": 50, "weather_code": 2},
            {"temperature_2m": 20, "relative_humidity_2m": 50, "weather_code": 3},
        ]
        self.assertEqual(clima.combinar(lecturas)["estado"], "Parcialmente nublado")

    @override_settings(CLIMA_ACTIVO=True)
    def test_si_falla_no_inventa_datos(self):
        with mock.patch.object(clima, "_consultar", side_effect=OSError("sin red")):
            r = self.client.get(reverse("publico:inicio"))
        self.assertNotContains(r, 'class="clima"')
        self.assertEqual(r.status_code, 200)
