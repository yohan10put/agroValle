from django.conf import settings
from django.urls import reverse

# Accesos de desarrollo (solo visibles y activos cuando settings.DEBUG=True)
ROLES_RAPIDOS = (
    ("admin", "Admin", "admin", "Panel y reportes"),
    ("agronomo", "Agrónomo", "agronomo", "Seguimiento y cultivos"),
    ("productor", "Productor", "71234567", "Mis cultivos y calendario"),
    ("comprador", "Comprador", "76666666", "Mercado y pedidos"),
)


def menu(request):
    """Menú principal según el rol y contadores de avisos.

    "Entrar" y "Registrarme" no van aquí: son botones de la cabecera.
    """
    u = request.user
    contexto = {"n_avisos": 0}
    if settings.DEBUG:
        contexto["roles_rapidos"] = [
            {"rol": rol, "nombre": nombre, "usuario": usuario, "detalle": detalle}
            for rol, nombre, usuario, detalle in ROLES_RAPIDOS
        ]
    if not u.is_authenticated:
        # Visitantes: cada enlace lleva a una sección de la portada. En la portada,
        # app.js marca el enlace de la sección que se está viendo.
        inicio = reverse("publico:inicio")
        secciones = [
            ("Inicio", inicio, "casa", ""),
            ("Cómo funciona", inicio + "#como-funciona", "lista", "como-funciona"),
            ("Cultivos", inicio + "#cultivos", "hoja", "cultivos"),
            ("Enfermedades", reverse("enfermedades:lista"), "escudo", ""),
            ("Ofertas", reverse("publico:ofertas"), "canasta", ""),   # página del mercado
            ("Nosotros", inicio + "#nosotros", "personas", "nosotros"),
        ]
        contexto["menu_items"] = [
            {
                "texto": texto,
                "url": url,
                "icono": icono,
                "contador": 0,
                "seccion": seccion,
                "activo": url == request.path,
            }
            for texto, url, icono, seccion in secciones
        ]
        return contexto

    from apps.consultas.views import n_pendientes

    contexto["n_avisos"] = u.notificaciones.filter(leida=False).count()
    n_consultas = 0 if u.es_productor else n_pendientes(u)

    if u.es_admin:
        from apps.catalogo.models import Cultivo
        from apps.cuentas.models import Usuario

        n_revision = Cultivo.objects.filter(estado=Cultivo.Estado.REVISION).count()
        n_sin_verif = Usuario.objects.filter(rol=Usuario.Rol.PRODUCTOR, verificado=False, is_active=True).count()
        items = [
            ("Panel", reverse("panel:inicio"), "casa", 0, ""),
            ("Productores", reverse("panel:productores"), "personas", 0, ""),
            ("Revisión", reverse("panel:revision"), "check", n_revision, "rosa"),
            ("Alertas", reverse("alertas:lista"), "campana", 0, ""),
            ("Mercado", reverse("panel:mercado"), "canasta", 0, ""),
            ("Reportes", reverse("panel:reportes"), "grafico", 0, ""),
        ]
        items_sidebar = [
            ("Inicio", reverse("panel:inicio"), "casa", 0, ""),
            ("Productores", reverse("panel:productores"), "personas", n_sin_verif, "ambar"),
            ("Agrónomos", reverse("panel:agronomos"), "persona", 0, ""),
            ("Revisión", reverse("panel:revision"), "check", n_revision, "rosa"),
            ("Consultas", reverse("consultas:lista"), "chat", n_consultas, "verde"),
            ("Cultivos", reverse("agronomo:cultivos"), "hoja", 0, ""),
            ("Enfermedades", reverse("enfermedades:gestion"), "escudo", 0, ""),
            ("Analizador IA", reverse("enfermedades:diagnosticar"), "lupa", 0, ""),
            ("Zonas", reverse("panel:zonas"), "mapa", 0, ""),
            ("Alertas", reverse("alertas:lista"), "campana", 0, ""),
            ("Mercado", reverse("panel:mercado"), "canasta", 0, ""),
            ("Compradores", reverse("panel:compradores"), "personas", 0, ""),
            ("Reportes", reverse("panel:reportes"), "grafico", 0, ""),
            ("Portada", reverse("sitio:textos"), "lista", 0, ""),
        ]
        contexto["admin_menu_items"] = _marcar(request, items_sidebar)
    elif u.es_agronomo:
        items = [
            ("Inicio", reverse("agronomo:inicio"), "casa"),
            ("Consultas", reverse("consultas:lista"), "chat", n_consultas),
            ("Alertas", reverse("alertas:lista"), "campana"),
            ("Cultivos", reverse("agronomo:cultivos"), "hoja"),
            ("Enfermedades", reverse("enfermedades:gestion"), "escudo"),
            ("Detector", reverse("enfermedades:diagnosticar"), "lupa"),
            ("Mercado", reverse("publico:ofertas"), "canasta"),
            ("Portada", reverse("publico:inicio"), "brote"),
        ]
    elif u.es_productor:
        items = [
            ("Inicio", reverse("productor:inicio"), "casa"),
            ("Sembrar", reverse("productor:cultivos"), "brote"),
            ("Enfermedades", reverse("enfermedades:lista"), "escudo"),
            ("Detector", reverse("enfermedades:diagnosticar"), "lupa"),
            ("Consultas", reverse("consultas:lista"), "chat"),
            ("Parcelas", reverse("productor:parcelas"), "mapa"),
            ("Ofertas", reverse("productor:ofertas"), "canasta"),
            ("Portada", reverse("publico:inicio"), "hoja"),
        ]
    else:
        # Comprador: portada pública, el mercado y sus pedidos de compra
        items = [
            ("Portada", reverse("publico:inicio"), "casa"),
            ("Mercado", reverse("publico:ofertas"), "canasta"),
            ("Mis pedidos", reverse("mercado:mis_pedidos"), "lupa"),
        ]
    contexto["menu_items"] = _marcar(request, items)
    contexto["rol"] = u.rol if not u.is_superuser else "admin"
    return contexto


def _marcar(request, items):
    actual = request.path
    # Se marca solo la entrada cuya URL es el prefijo más largo de la página actual.
    coincidencias = [i[1] for i in items if actual == i[1] or (len(i[1]) > 4 and actual.startswith(i[1]))]
    elegida = max(coincidencias, key=len) if coincidencias else None
    return [
        {
            "texto": item[0],
            "url": item[1],
            "icono": item[2],
            "contador": item[3] if len(item) > 3 else 0,
            "badge_color": item[4] if len(item) > 4 else "",
            "activo": item[1] == elegida,
        }
        for item in items
    ]
