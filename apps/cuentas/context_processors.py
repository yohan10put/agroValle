from django.urls import reverse


def menu(request):
    """Menú inferior según el rol (pensado para celular) y contadores de avisos."""
    u = request.user
    contexto = {"n_avisos": 0}
    if not u.is_authenticated:
        items = [
            ("Inicio", reverse("publico:inicio"), "casa"),
            ("Ofertas", reverse("publico:ofertas"), "canasta"),
            ("Entrar", reverse("cuentas:login"), "persona"),
        ]
        contexto["menu_items"] = _marcar(request, items)
        return contexto

    from apps.consultas.views import n_pendientes

    contexto["n_avisos"] = u.notificaciones.filter(leida=False).count()
    n_consultas = 0 if u.es_productor else n_pendientes(u)

    if u.es_admin:
        items = [
            ("Panel", reverse("panel:inicio"), "casa"),
            ("Productores", reverse("panel:productores"), "personas"),
            ("Revisión", reverse("panel:revision"), "check"),
            ("Alertas", reverse("alertas:lista"), "campana"),
            ("Reportes", reverse("panel:reportes"), "grafico"),
        ]
    elif u.es_agronomo:
        items = [
            ("Inicio", reverse("agronomo:inicio"), "casa"),
            ("Consultas", reverse("consultas:lista"), "chat", n_consultas),
            ("Alertas", reverse("alertas:lista"), "campana"),
            ("Registrar", reverse("agronomo:registrar_productor"), "mas"),
            ("Cultivos", reverse("agronomo:cultivos"), "hoja"),
        ]
    elif u.es_productor:
        items = [
            ("Inicio", reverse("productor:inicio"), "casa"),
            ("Sembrar", reverse("productor:cultivos"), "brote"),
            ("Consultas", reverse("consultas:lista"), "chat"),
            ("Parcelas", reverse("productor:parcelas"), "mapa"),
            ("Historial", reverse("productor:historial"), "lista"),
        ]
    else:
        items = [("Ofertas", reverse("publico:ofertas"), "canasta")]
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
