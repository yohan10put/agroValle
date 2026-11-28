from django.urls import reverse


def menu(request):
    """Menú principal según el rol y contadores de avisos.

    "Entrar" y "Registrarme" no van aquí: son botones de la cabecera.
    """
    u = request.user
    contexto = {"n_avisos": 0}
    if not u.is_authenticated:
        # Visitantes: cada enlace lleva a una sección de la portada. En la portada,
        # app.js marca el enlace de la sección que se está viendo.
        inicio = reverse("publico:inicio")
        secciones = [
            ("Inicio", inicio, "casa", ""),
            ("Cómo funciona", inicio + "#como-funciona", "lista", "como-funciona"),
            ("Cultivos", inicio + "#cultivos", "hoja", "cultivos"),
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

        n_revision = Cultivo.objects.filter(estado=Cultivo.Estado.REVISION).count()
        items = [
            ("Panel", reverse("panel:inicio"), "casa"),
            ("Productores", reverse("panel:productores"), "personas"),
            ("Revisión", reverse("panel:revision"), "check", n_revision),
            ("Alertas", reverse("alertas:lista"), "campana"),
            ("Mercado", reverse("panel:mercado"), "canasta"),
            ("Reportes", reverse("panel:reportes"), "grafico"),
        ]
    elif u.es_agronomo:
        items = [
            ("Inicio", reverse("agronomo:inicio"), "casa"),
            ("Consultas", reverse("consultas:lista"), "chat", n_consultas),
            ("Alertas", reverse("alertas:lista"), "campana"),
            ("Registrar", reverse("agronomo:registrar_productor"), "mas"),
            ("Cultivos", reverse("agronomo:cultivos"), "hoja"),
            ("Mercado", reverse("publico:ofertas"), "canasta"),
        ]
    elif u.es_productor:
        items = [
            ("Inicio", reverse("productor:inicio"), "casa"),
            ("Sembrar", reverse("productor:cultivos"), "brote"),
            ("Consultas", reverse("consultas:lista"), "chat"),
            ("Parcelas", reverse("productor:parcelas"), "mapa"),
            ("Historial", reverse("productor:historial"), "lista"),
            ("Ofertas", reverse("productor:ofertas"), "canasta"),
        ]
    else:
        # Comprador: el mercado y sus pedidos de compra
        items = [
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
            "activo": item[1] == elegida,
        }
        for item in items
    ]
