"""El mercado conectado con el resto del sistema: avisos, panel del administrador,
reportes, vista del agrónomo y menús."""

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.alertas.models import Notificacion
from apps.catalogo.models import Comunidad, Cultivo, Zona
from apps.ciclos.models import CicloCultivo, Parcela
from apps.cuentas.models import Usuario

from .models import Oferta, Pedido


class ConexionesTests(TestCase):
    def setUp(self):
        zona = Zona.objects.create(nombre="Z")
        self.com = Comunidad.objects.create(nombre="Guadalupe", zona=zona)
        self.papa = Cultivo.objects.create(nombre="Papa", tipo_inicio="directa", version=1)
        self.admin = Usuario.objects.create_user("admin", password="x123456", rol="admin")
        self.agro = Usuario.objects.create_user("agro", password="x123456", rol="agronomo")
        self.prod = Usuario.objects.create_user(
            "71234567", password="x123456", rol="productor", first_name="Juana", comunidad=self.com,
            agronomo=self.agro, verificado=True,
        )
        self.comprador = Usuario.objects.create_user("76666666", password="x123456", rol="comprador", first_name="Ana")

    def avisos(self, usuario):
        return list(Notificacion.objects.filter(usuario=usuario).values_list("titulo", flat=True))

    def pedido(self, **extra):
        datos = {"comprador": self.comprador, "cultivo": self.papa, "titulo": "Papa", "cantidad": 50,
                 "nombre": "Acopio Ana", "zona": "Mataral", "telefono": "76666666"}
        datos.update(extra)
        return Pedido.objects.create(**datos)

    # --- Avisos -------------------------------------------------------------------

    def test_verificar_avisa_al_productor(self):
        self.prod.verificado = False
        self.prod.save()
        self.client.force_login(self.admin)
        self.client.post(reverse("panel:productor", args=[self.prod.pk]), {"accion": "verificar"})
        self.assertIn("Su cuenta fue verificada", self.avisos(self.prod))

    def test_nueva_oferta_avisa_a_compradores_interesados_y_al_agronomo(self):
        self.pedido()
        otro = Usuario.objects.create_user("77777777", password="x123456", rol="comprador")
        maiz = Cultivo.objects.create(nombre="Maíz", tipo_inicio="directa", version=1)
        self.pedido(comprador=otro, cultivo=maiz)
        self.client.force_login(self.prod)
        self.client.post(reverse("productor:oferta_nueva"),
                         {"cultivo": self.papa.pk, "cantidad": "30", "unidad": "quintal", "precio": "110",
                          "comunidad": self.com.pk})
        self.assertEqual(self.avisos(self.comprador), ["Hay papa disponible: 30 quintales"])
        self.assertEqual(self.avisos(otro), [])                       # busca maíz, no papa
        self.assertEqual(self.avisos(self.agro), ["Juana publicó su cosecha de papa"])

    def test_nuevo_pedido_avisa_a_productores_del_cultivo(self):
        parcela = Parcela.objects.create(productor=self.prod, nombre="P", comunidad=self.com, superficie_ha=1)
        CicloCultivo.objects.create(productor=self.prod, cultivo=self.papa, parcela=parcela, superficie_ha=1,
                                    fecha_inicio=timezone.localdate(), plan={}, version_plan=1)
        sin_papa = Usuario.objects.create_user("72222222", password="x123456", rol="productor", verificado=True)
        self.client.force_login(self.comprador)
        self.client.post(
            reverse("mercado:pedido_nuevo"),
            {
                "cultivo": self.papa.pk,
                "titulo": "Papa",
                "cantidad": "50",
                "unidad": "quintal",
                "presupuesto": "",
                "nombre": "Acopio Ana",
                "lugar": f"c-{self.com.pk}",
                "tipo_comprador": "acopiador",
                "logistica": "carretera",
                "plazo": "urgente",
                "telefono": "76666666",
            },
        )
        self.assertEqual(self.avisos(self.prod), ["Buscan papa: 50 quintales"])
        self.assertEqual(self.avisos(sin_papa), [])

    # --- Panel del administrador --------------------------------------------------

    def test_admin_oculta_y_muestra_publicaciones(self):
        o = Oferta.objects.create(productor=self.prod, cultivo=self.papa, cantidad=10, precio=100)
        p = self.pedido()
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse("panel:mercado")), "10 quintales")
        self.client.post(reverse("panel:mercado_estado", args=["oferta", o.pk]))
        self.client.post(reverse("panel:mercado_estado", args=["pedido", p.pk]))
        o.refresh_from_db()
        p.refresh_from_db()
        self.assertEqual((o.activa, p.activo), (False, False))
        self.assertNotContains(self.client.get(reverse("publico:ofertas")), "10 quintales")

    def test_admin_desactiva_comprador_y_sus_pedidos_dejan_de_verse(self):
        self.pedido(titulo="Papa para feria")
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse("panel:compradores")), "Ana")
        self.client.post(reverse("panel:comprador_estado", args=[self.comprador.pk]))
        self.comprador.refresh_from_db()
        self.assertFalse(self.comprador.is_active)
        self.assertNotContains(self.client.get(reverse("publico:ofertas") + "?tipo=compradores"), "Papa para feria")

    def test_solo_el_admin_modera(self):
        self.client.force_login(self.agro)
        self.assertEqual(self.client.get(reverse("panel:mercado")).status_code, 403)
        self.assertEqual(self.client.get(reverse("panel:compradores")).status_code, 403)

    def test_panel_y_reportes_muestran_el_mercado(self):
        Oferta.objects.create(productor=self.prod, cultivo=self.papa, cantidad=10, precio=100)
        self.pedido()
        self.client.force_login(self.admin)
        inicio = self.client.get(reverse("panel:inicio"))
        for url in (reverse("panel:mercado"), reverse("panel:roles"), reverse("sitio:textos")):
            self.assertContains(inicio, url)
        # Compradores vive dentro de Roles.
        self.assertContains(self.client.get(reverse("panel:roles")), reverse("panel:compradores"))
        r = self.client.get(reverse("panel:reportes"))
        self.assertContains(r, "<h2>Mercado</h2>", html=False)
        self.assertEqual(r.context["mercado"], [{"cultivo": "Papa", "ofertas": 1, "pedidos": 1}])

    # --- Agrónomo y menús ---------------------------------------------------------

    def test_agronomo_ve_las_ofertas_de_su_productor(self):
        Oferta.objects.create(productor=self.prod, cultivo=self.papa, cantidad=10, precio=100)
        self.client.force_login(self.agro)
        r = self.client.get(reverse("agronomo:productor", args=[self.prod.pk]))
        # La ficha muestra solo el resumen: cuántas ofertas tiene publicadas.
        self.assertEqual(r.context["resumen"]["ofertas"], 1)
        self.assertContains(r, "oferta publicada")
        self.assertNotContains(r, "Cosecha en el mercado")

    def test_menus_llevan_al_mercado(self):
        casos = [(self.prod, reverse("productor:ofertas")),
                 (self.admin, reverse("panel:mercado")), (self.comprador, reverse("mercado:mis_pedidos"))]
        for usuario, url in casos:
            self.client.force_login(usuario)
            items = self.client.get(reverse("alertas:bandeja")).context["menu_items"]
            self.assertIn(url, [i["url"] for i in items], usuario.rol)
        # El agrónomo no tiene Mercado ni Detector en su menú.
        self.client.force_login(self.agro)
        textos = [i["texto"] for i in self.client.get(reverse("alertas:bandeja")).context["menu_items"]]
        self.assertNotIn("Mercado", textos)
        self.assertNotIn("Detector", textos)
