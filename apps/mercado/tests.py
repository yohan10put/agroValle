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
            reverse("productor:oferta_nueva"),
            {
                "cultivo": self.papa.pk,
                "cantidad": "30",
                "unidad": "quintal",
                "precio": "110",
                "comunidad": self.com.pk,
            },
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
            reverse("productor:oferta_nueva"),
            {
                "cultivo": self.papa.pk,
                "cantidad": "30",
                "unidad": "quintal",
                "precio": "110",
                "comunidad": self.com.pk,
            },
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
            reverse("productor:oferta_nueva"),
            {"cultivo": self.papa.pk, "cantidad": "0", "unidad": "quintal", "precio": "110", "comunidad": self.com.pk},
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
        self.zona = Zona.objects.create(nombre="Mataral")
        self.com = Comunidad.objects.create(nombre="Guadalupe", zona=self.zona)
        self.papa = Cultivo.objects.create(nombre="Papa", tipo_inicio="directa", version=1)
        self.comprador = Usuario.objects.create_user("76666666", password="x123456", rol="comprador", first_name="Ana")

    def datos(self, **extra):
        d = {"cultivo": self.papa.pk, "titulo": "Papa de primera", "cantidad": "50", "unidad": "quintal",
             "presupuesto": "", "nombre": "Acopio Ana", "lugar": f"m-{self.zona.pk}", "tipo_comprador": "acopiador",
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


class VerComoPublicoTests(TestCase):
    """«Ver como el público» desde el panel muestra el mercado sin la barra de arriba."""

    def test_sin_barra_y_volver_al_panel(self):
        from apps.cuentas.models import Usuario

        admin = Usuario.objects.create_user("adm-pub", password="x123456", rol="admin")
        self.client.force_login(admin)
        r = self.client.get(reverse("publico:ofertas") + "?tipo=compradores&vista=panel")
        self.assertNotContains(r, 'class="cabecera"')
        self.assertContains(r, reverse("panel:mercado") + "?tipo=compradores")

    def test_publico_normal_con_barra(self):
        r = self.client.get(reverse("publico:ofertas") + "?vista=panel")
        self.assertContains(r, 'class="cabecera"')


class LugarTests(TestCase):
    """El productor elige dónde está su cosecha y el comprador dónde quiere el producto."""

    def setUp(self):
        from apps.catalogo.models import Departamento, Provincia

        dep, _ = Departamento.objects.get_or_create(nombre="Santa Cruz")
        prov, _ = Provincia.objects.get_or_create(nombre="Vallegrande", departamento=dep)
        self.pucara, _ = Zona.objects.get_or_create(nombre="Pucará", defaults={"provincia": prov})
        self.vg, _ = Zona.objects.get_or_create(nombre="Vallegrande", defaults={"provincia": prov})
        self.loma = Comunidad.objects.create(nombre="Loma Alta", zona=self.pucara)
        self.casa = Comunidad.objects.create(nombre="Guadalupe Test", zona=self.vg)
        self.papa = Cultivo.objects.create(nombre="Papa", tipo_inicio="directa", version=1)
        self.prod = Usuario.objects.create_user(
            "71234567", password="x123456", rol="productor", first_name="Juana", comunidad=self.casa, verificado=True
        )

    def test_oferta_propone_la_comunidad_del_productor_y_guarda_la_elegida(self):
        from .forms import OfertaForm

        self.assertEqual(OfertaForm(usuario=self.prod).initial["comunidad"], self.casa.pk)
        self.client.force_login(self.prod)
        self.client.post(
            reverse("productor:oferta_nueva"),
            {
                "cultivo": self.papa.pk,
                "cantidad": "10",
                "unidad": "quintal",
                "precio": "100",
                "comunidad": self.loma.pk,
            },
        )
        oferta = Oferta.objects.get()
        self.assertEqual(oferta.comunidad, self.loma)
        self.assertEqual(oferta.lugar_partes, ("Loma Alta", "Pucará · Prov. Vallegrande · Santa Cruz"))
        r = self.client.get(reverse("publico:ofertas"))
        self.assertContains(r, "Loma Alta")
        self.assertContains(r, 'data-mun="Pucará"')  # la lista para la cascada lleva el municipio

    def test_oferta_sin_lugar_no_se_publica(self):
        self.client.force_login(self.prod)
        r = self.client.post(reverse("productor:oferta_nueva"),
                             {"cultivo": self.papa.pk, "cantidad": "10", "unidad": "quintal", "precio": "100"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Oferta.objects.exists())

    def test_pedido_en_un_municipio_o_en_una_comunidad(self):
        comprador = Usuario.objects.create_user("76666666", password="x123456", rol="comprador", first_name="Ana")
        self.client.force_login(comprador)
        base = {"cultivo": self.papa.pk, "titulo": "Papa", "cantidad": "5", "unidad": "quintal", "presupuesto": "",
                "nombre": "Ana", "tipo_comprador": "acopiador", "logistica": "convenir", "plazo": "mes",
                "telefono": "76666666"}
        self.client.post(reverse("mercado:pedido_nuevo"), {**base, "lugar": f"m-{self.pucara.pk}"})
        self.client.post(reverse("mercado:pedido_nuevo"), {**base, "lugar": f"c-{self.loma.pk}"})
        en_municipio, en_comunidad = Pedido.objects.order_by("pk")
        self.assertEqual(
            (en_municipio.municipio, en_municipio.comunidad, en_municipio.zona), (self.pucara, None, "Pucará")
        )
        self.assertEqual((en_comunidad.municipio, en_comunidad.comunidad), (self.pucara, self.loma))
        self.assertEqual(en_municipio.lugar_partes, ("Pucará", "Prov. Vallegrande · Santa Cruz"))
        # Filtrar por municipio encuentra los dos
        r = self.client.get(reverse("publico:ofertas") + "?tipo=compradores&zona=Pucará")
        self.assertEqual(r.context["n_pedidos"], 2)
        # Un valor inventado no se acepta
        r = self.client.post(reverse("mercado:pedido_nuevo"), {**base, "lugar": "c-99999"})
        self.assertEqual(Pedido.objects.count(), 2)

    def test_registro_de_productor_muestra_el_lugar_en_cascada(self):
        r = self.client.get(reverse("cuentas:registro"))
        self.assertContains(r, "¿Dónde vive y cultiva?")
        self.assertContains(r, 'data-dep="Santa Cruz"')
