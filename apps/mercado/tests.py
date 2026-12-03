from django.test import TestCase
from django.urls import reverse

from apps.catalogo.models import Comunidad, Cultivo, Zona
from apps.cuentas.models import Usuario

from .models import Oferta, Pedido


class OfertasTests(TestCase):
    def setUp(self):
        zona = Zona.objects.create(nombre="Z")
        self.com = Comunidad.objects.create(nombre="Guadalupe", zona=zona)
        self.papa = Cultivo.objects.create(nombre="Papa", tipo_inicio="directa", version=1)
        self.prod = Usuario.objects.create_user(
            "71234567", password="x123456", rol="productor", first_name="Juana", comunidad=self.com, verificado=True
        )

    def oferta(self, **extra):
        datos = {"productor": self.prod, "cultivo": self.papa, "cantidad": 45, "unidad": "quintal", "precio": 120}
        datos.update(extra)
        return Oferta.objects.create(**datos)

    def test_textos_de_cantidad_y_precio(self):
        o = self.oferta()
        self.assertEqual(o.cantidad_texto, "45 quintales")
        self.assertEqual(o.precio_texto, "Bs 120")
        self.assertEqual(self.oferta(cantidad=1, unidad="arroba").cantidad_texto, "1 arroba")
        self.assertEqual(self.oferta(cantidad="2.5", unidad="kg").cantidad_texto, "2,5 kg")

    def test_mercado_muestra_solo_ofertas_visibles(self):
        self.oferta()
        self.oferta(activa=False, detalle="retirada")
        sin_verificar = Usuario.objects.create_user("71111111", password="x123456", rol="productor")
        self.oferta(productor=sin_verificar, detalle="no verificado")
        r = self.client.get(reverse("publico:ofertas"))
        self.assertContains(r, "45 quintales")
        self.assertContains(r, "Guadalupe")
        self.assertNotContains(r, "retirada")
        self.assertNotContains(r, "no verificado")

    def test_portada_solo_informa_sin_productos(self):
        self.oferta()
        r = self.client.get(reverse("publico:inicio"))
        self.assertNotContains(r, "45 quintales")
        self.assertContains(r, 'id="mercado"')
        self.assertContains(r, reverse("publico:ofertas"))
        self.assertContains(r, "1</strong> cosecha publicada")

    def test_contacto_solo_con_cuenta(self):
        self.oferta()
        r = self.client.get(reverse("publico:ofertas"))
        self.assertNotContains(r, "wa.me/59171234567")
        self.assertContains(r, reverse("cuentas:registro_comprador"))
        comprador = Usuario.objects.create_user("76666666", password="x123456", rol="comprador")
        self.client.force_login(comprador)
        self.assertContains(self.client.get(reverse("publico:ofertas")), "wa.me/59171234567")

    def test_filtro_por_cultivo(self):
        maiz = Cultivo.objects.create(nombre="Maíz", tipo_inicio="directa", version=1)
        self.oferta()
        self.oferta(cultivo=maiz, cantidad=7, unidad="caja")
        r = self.client.get(reverse("publico:ofertas") + "?cultivo=maiz")
        self.assertContains(r, "7 cajas")
        self.assertNotContains(r, "45 quintales")

    def test_productor_verificado_publica_y_retira(self):
        self.client.force_login(self.prod)
        r = self.client.post(
            reverse("productor:oferta_nueva"), {"cultivo": self.papa.pk, "cantidad": "30", "unidad": "quintal", "precio": "110"}
        )
        self.assertRedirects(r, reverse("productor:ofertas"))
        o = Oferta.objects.get()
        self.assertEqual((o.productor, o.cantidad_texto), (self.prod, "30 quintales"))
        self.client.post(reverse("productor:oferta_retirar", args=[o.pk]))
        o.refresh_from_db()
        self.assertFalse(o.activa)

    def test_productor_sin_verificar_no_publica(self):
        self.prod.verificado = False
        self.prod.save()
        self.client.force_login(self.prod)
        r = self.client.post(
            reverse("productor:oferta_nueva"), {"cultivo": self.papa.pk, "cantidad": "30", "unidad": "quintal", "precio": "110"}
        )
        self.assertRedirects(r, reverse("productor:ofertas"))
        self.assertFalse(Oferta.objects.exists())

    def test_no_se_retira_oferta_ajena(self):
        otro = Usuario.objects.create_user("72222222", password="x123456", rol="productor", verificado=True)
        o = self.oferta(productor=otro)
        self.client.force_login(self.prod)
        self.assertEqual(self.client.post(reverse("productor:oferta_retirar", args=[o.pk])).status_code, 404)

    def test_cantidad_debe_ser_positiva(self):
        self.client.force_login(self.prod)
        r = self.client.post(
            reverse("productor:oferta_nueva"), {"cultivo": self.papa.pk, "cantidad": "0", "unidad": "quintal", "precio": "110"}
        )
        self.assertContains(r, "mayor a cero")
        self.assertFalse(Oferta.objects.exists())


class RegistroCompradorTests(TestCase):
    def test_registro_y_vuelve_a_ofertas(self):
        r = self.client.post(
            reverse("cuentas:registro_comprador"),
            {"first_name": "Ana", "telefono": "765 43 210", "password": "secreto1", "next": "/ofertas/"},
        )
        self.assertRedirects(r, "/ofertas/")
        self.assertEqual(Usuario.objects.get(username="76543210").rol, "comprador")

    def test_no_redirige_a_otro_sitio(self):
        r = self.client.post(
            reverse("cuentas:registro_comprador"),
            {"first_name": "Ana", "telefono": "76543210", "password": "secreto1", "next": "https://malo.example/"},
        )
        self.assertRedirects(r, reverse("publico:ofertas"))


class PedidosTests(TestCase):
    def setUp(self):
        self.papa = Cultivo.objects.create(nombre="Papa", tipo_inicio="directa", version=1)
        self.comprador = Usuario.objects.create_user("76666666", password="x123456", rol="comprador", first_name="Ana")

    def datos(self, **extra):
        d = {"cultivo": self.papa.pk, "titulo": "Papa de primera", "cantidad": "50", "unidad": "quintal",
             "presupuesto": "", "nombre": "Acopio Ana", "zona": "Mataral", "tipo_comprador": "acopiador",
             "logistica": "carretera", "plazo": "urgente", "telefono": "766 66 666"}
        d.update(extra)
        return d

    def test_comprador_publica_y_se_ve_en_la_pestana(self):
        self.client.force_login(self.comprador)
        r = self.client.post(reverse("mercado:pedido_nuevo"), self.datos())
        self.assertRedirects(r, reverse("mercado:mis_pedidos"))
        p = Pedido.objects.get()
        self.assertEqual((p.telefono, p.presupuesto_texto), ("76666666", "A convenir"))
        self.client.logout()
        r = self.client.get(reverse("publico:ofertas") + "?tipo=compradores")
        self.assertContains(r, "Papa de primera")
        self.assertContains(r, "Urgente")
        self.assertNotContains(r, "wa.me/59176666666")       # sin cuenta no se ve el contacto
        self.assertContains(self.client.get(reverse("publico:ofertas")), "Todavía no hay cosechas")

    def test_productor_no_publica_pedidos(self):
        prod = Usuario.objects.create_user("71234567", password="x123456", rol="productor")
        self.client.force_login(prod)
        self.assertEqual(self.client.post(reverse("mercado:pedido_nuevo"), self.datos()).status_code, 403)

    def test_filtros_por_zona_y_texto(self):
        Pedido.objects.create(comprador=self.comprador, cultivo=self.papa, titulo="Papa para feria", cantidad=10,
                              nombre="Ana", zona="Mataral", telefono="76666666")
        Pedido.objects.create(comprador=self.comprador, cultivo=self.papa, titulo="Papa para Abasto", cantidad=80,
                              nombre="Ana", zona="Santa Cruz (Abasto)", telefono="76666666")
        url = reverse("publico:ofertas") + "?tipo=compradores"
        r = self.client.get(url + "&zona=Mataral")
        self.assertContains(r, "Papa para feria")
        self.assertNotContains(r, "Papa para Abasto")
        r = self.client.get(url + "&q=abasto")
        self.assertContains(r, "Papa para Abasto")
        self.assertNotContains(r, "Papa para feria")

    def test_retirar_pedido(self):
        p = Pedido.objects.create(comprador=self.comprador, cultivo=self.papa, titulo="X", cantidad=5,
                                  nombre="Ana", zona="Mataral", telefono="76666666")
        self.client.force_login(self.comprador)
        self.client.post(reverse("mercado:pedido_retirar", args=[p.pk]))
        p.refresh_from_db()
        self.assertFalse(p.activo)


class CultivosPublicadosTests(TestCase):
    def test_formularios_solo_ofrecen_cultivos_publicados(self):
        from .forms import OfertaForm, PedidoForm

        Cultivo.objects.create(nombre="Papa", tipo_inicio="directa", version=1)
        borrador = Cultivo.objects.create(nombre="Camote", tipo_inicio="directa", version=0)
        for form in (OfertaForm(), PedidoForm()):
            self.assertEqual([c.nombre for c in form.fields["cultivo"].queryset], ["Papa"])
        prod = Usuario.objects.create_user("71234567", password="x123456", rol="productor", verificado=True)
        self.client.force_login(prod)
        r = self.client.post(reverse("productor:oferta_nueva"),
                             {"cultivo": borrador.pk, "cantidad": "5", "unidad": "kg", "precio": "10"})
        self.assertEqual(r.status_code, 200)   # el formulario rechaza el cultivo no publicado
        self.assertFalse(Oferta.objects.exists())
