"""Envía todos los formularios del sistema con datos vacíos, absurdos o repetidos.

Recorre las pantallas con cada rol, encuentra los formularios POST y los envía con
varias combinaciones de datos malos. Ninguno debe terminar en error 500: el sistema
tiene que devolver el formulario con el aviso junto al campo (o redirigir).
"""

import io
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import transaction
from django.test import TestCase, override_settings

from apps.cuentas.models import Usuario

NO_VISITAR = ("/admin", "/cuentas/salir", "/static/", "/media/", "/sw.js", "/manifest")


class _Formularios(HTMLParser):
    def __init__(self):
        super().__init__()
        self.forms, self.links, self._form, self._select, self._textarea = [], [], None, None, None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
        elif tag == "form":
            self._form = {"method": (a.get("method") or "get").lower(), "action": a.get("action"), "campos": []}
            self.forms.append(self._form)
        elif self._form is None:
            return
        elif tag == "input" and a.get("name") and a.get("type") not in ("submit", "button", "reset"):
            self._form["campos"].append({"name": a["name"], "type": a.get("type", "text"), "value": a.get("value", ""),
                                         "checked": "checked" in a})
        elif tag == "select" and a.get("name"):
            self._select = {"name": a["name"], "type": "select", "opciones": []}
            self._form["campos"].append(self._select)
        elif tag == "option" and self._select is not None:
            self._select["opciones"].append(a.get("value", ""))
        elif tag == "textarea" and a.get("name"):
            self._form["campos"].append({"name": a["name"], "type": "textarea", "value": ""})

    def handle_endtag(self, tag):
        if tag == "form":
            self._form = None
        elif tag == "select":
            self._select = None


def _primera_opcion(c):
    reales = [o for o in c.get("opciones", []) if o]
    return reales[0] if reales else ""


# Cada caso convierte un campo en el valor a enviar (None = no enviarlo).
def _vacio(c):
    return None if c["type"] in ("checkbox", "radio", "file") else ""


def _absurdo(c):
    t = c["type"]
    if t == "number":
        return "99999999999999999999"
    if t == "date":
        return "2026-02-30"
    if t == "email":
        return "@@"
    if t in ("select", "radio", "checkbox"):
        return "999999"
    if t == "file":
        return SimpleUploadedFile("x" * 120 + ".jpg", b"no es una imagen", content_type="image/jpeg")
    return "x" * 5000


def _negativo(c):
    t = c["type"]
    if t == "number":
        return "-5"
    if t == "date":
        return "0001-01-01"
    if t in ("select", "radio"):
        return _primera_opcion(c) or c.get("value", "")
    if t == "checkbox":
        return c.get("value") or "on"
    if t == "file":
        return None
    return "abc"


def _repetido(c):
    """Nombres que ya existen escritos de otra forma (minúsculas, espacios, tildes)."""
    t = c["type"]
    if t in ("text", "textarea"):
        return "  papá  "
    if t == "number":
        return "1"
    if t == "date":
        return "2026-09-01"
    if t in ("select", "radio"):
        return _primera_opcion(c) or c.get("value", "")
    if t == "checkbox":
        return c.get("value") or "on"
    return None


CASOS = {"vacío": _vacio, "absurdo": _absurdo, "negativo": _negativo, "repetido": _repetido}


def _enlaces_internos(url, links):
    """Direcciones del mismo sitio a las que lleva la página (con su ?consulta)."""
    internos = []
    for href in links:
        destino = urlparse(urljoin(url, href))
        if destino.netloc in ("", "testserver") and destino.path.startswith("/"):
            internos.append(destino.path + (f"?{destino.query}" if destino.query else ""))
    return internos


def _agregar_formularios_post(url, forms, formularios):
    """Guarda los formularios POST que piden datos al usuario (sin repetir acción y campos)."""
    for f in forms:
        campos = [c for c in f["campos"] if c["name"] != "csrfmiddlewaretoken"]
        datos = [c for c in campos if c["type"] not in ("hidden",)]
        if f["method"] != "post" or not datos:
            continue  # botones sueltos (eliminar, activar...) no reciben datos del usuario
        accion = urlparse(urljoin(url, f["action"] or url)).path
        clave = (accion, tuple(sorted(c["name"] for c in campos)))
        formularios.setdefault(clave, (accion, campos))


@override_settings(DEBUG_PROPAGATE_EXCEPTIONS=False)
class FormulariosRobustosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("cargar_datos_iniciales", "--demo", stdout=io.StringIO())
        # Un ciclo en curso y una consulta abierta, para llegar a sus formularios.
        from datetime import timedelta

        from apps.catalogo.models import Cultivo
        from apps.ciclos.models import CicloCultivo, hoy
        from apps.consultas.models import Consulta, Mensaje

        prod = Usuario.objects.get(username="71234567")
        papa = Cultivo.objects.get(nombre="Papa")
        ciclo = CicloCultivo.objects.create(
            productor=prod, cultivo=papa, parcela=prod.parcelas.first(), superficie_ha=1,
            fecha_inicio=hoy() - timedelta(days=30), plan=papa.plan_publicado, version_plan=papa.version,
        )
        ciclo.generar_calendario()
        consulta = Consulta.objects.create(productor=prod, ciclo=ciclo, asunto="Duda")
        Mensaje.objects.create(consulta=consulta, autor=prod, texto="¿Cuándo aporco?")

    def recorrer(self, inicio, limite=120):
        """Visita pantallas siguiendo enlaces internos y devuelve los formularios POST."""
        pendientes, vistas, formularios = list(inicio), set(), {}
        while pendientes and len(vistas) < limite:
            url = pendientes.pop(0)
            if url in vistas or url.startswith(NO_VISITAR) or url.endswith(".csv"):
                continue
            vistas.add(url)
            r = self.client.get(url)
            self.assertNotEqual(r.status_code, 500, f"GET {url}")
            if r.status_code != 200 or "text/html" not in r.get("Content-Type", ""):
                continue
            p = _Formularios()
            p.feed(r.content.decode())
            pendientes.extend(_enlaces_internos(url, p.links))
            _agregar_formularios_post(url, p.forms, formularios)
        return formularios

    def enviar_todo(self, formularios):
        fallos = []
        for accion, campos in formularios.values():
            for nombre_caso, caso in CASOS.items():
                datos = {}
                for c in campos:
                    valor = c["value"] if c["type"] == "hidden" else caso(c)
                    if valor is not None:
                        datos.setdefault(c["name"], valor)
                with transaction.atomic():
                    try:
                        r = self.client.post(accion, datos)
                        if r.status_code >= 500:
                            fallos.append(f"{nombre_caso}: POST {accion} → {r.status_code}")
                    except Exception as e:  # noqa: BLE001 — se informa cuál formulario falló
                        fallos.append(f"{nombre_caso}: POST {accion} → {type(e).__name__}: {e}"[:300])
                    transaction.set_rollback(True)
        return fallos

    def test_ningun_formulario_da_error_500(self):
        fallos, total = [], 0
        recorridos = [
            (None, ["/", "/cuentas/registro/", "/cuentas/entrar/", "/ofertas/"]),
            (
                "71234567",
                [
                    "/mi/",
                    "/mi/parcelas/",
                    "/mi/cultivos/",
                    "/consultas/",
                    "/consultas/nueva/",
                    "/alertas/",
                    "/mercado/",
                ],
            ),
            (
                "agronomo",
                ["/agronomo/", "/agronomo/cultivos/", "/agronomo/cultivos/nuevo/", "/consultas/", "/alertas/nueva/"],
            ),
            ("admin", ["/panel/", "/panel/zonas/", "/panel/agronomos/nuevo/", "/panel/textos/", "/alertas/nueva/"]),
        ]
        compradores = Usuario.objects.filter(rol="comprador")
        if compradores.exists():
            recorridos.append((compradores.first().username, ["/mercado/", "/ofertas/"]))
        for usuario, inicio in recorridos:
            self.client.logout()
            if usuario:
                self.client.force_login(Usuario.objects.get(username=usuario))
            formularios = self.recorrer(inicio)
            total += len(formularios)
            fallos += [f"[{usuario or 'visitante'}] {f}" for f in self.enviar_todo(formularios)]
        print(f"\n  Formularios probados: {total} × {len(CASOS)} casos")
        self.assertGreater(total, 15, "El recorrido encontró muy pocos formularios")
        self.assertEqual(fallos, [], "\n" + "\n".join(fallos))
