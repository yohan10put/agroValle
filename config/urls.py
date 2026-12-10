import os

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.generic import TemplateView
from django.views.static import serve

from apps.alertas import views as alertas
from apps.catalogo import views as catalogo
from apps.ciclos import views as ciclos
from apps.consultas import views as consultas
from apps.cuentas import views as cuentas
from apps.cuentas import views_roles as cuentas_roles
from apps.mercado import views as mercado
from apps.reportes import views as reportes
from apps.sitio import views as sitio

admin.site.site_header = "AgroValle – Catálogo base"
admin.site.site_title = "AgroValle"

publico = [
    path("", catalogo.inicio_publico, name="inicio"),
    path("cultivos/<slug:slug>/", catalogo.ficha_cultivo, name="ficha"),
    path("ofertas/", mercado.ofertas, name="ofertas"),
    path("aviso-legal/", catalogo.aviso_legal, name="aviso_legal"),
]

panel = [
    path("", cuentas.panel, name="inicio"),
    path("roles/", cuentas_roles.roles, name="roles"),
    path("roles/nuevo/", cuentas_roles.rol_nuevo, name="rol_nuevo"),
    path("roles/<int:pk>/", cuentas_roles.rol_detalle, name="rol"),
    path("roles/<int:pk>/editar/", cuentas_roles.rol_editar, name="rol_editar"),
    path("roles/<int:pk>/borrar/", cuentas_roles.rol_eliminar, name="rol_eliminar"),
    path("roles/persona/<int:pk>/", cuentas_roles.persona_cambiar_rol, name="persona_rol"),
    path("agronomos/", cuentas.agronomos, name="agronomos"),
    path("agronomos/nuevo/", cuentas.agronomo_nuevo, name="agronomo_nuevo"),
    path("agronomos/<int:pk>/editar/", cuentas.agronomo_editar, name="agronomo_editar"),
    path("agronomos/<int:pk>/estado/", cuentas.agronomo_estado, name="agronomo_estado"),
    path("productores/", cuentas.productores, name="productores"),
    path("productores/<int:pk>/", cuentas.productor_admin, name="productor"),
    path("zonas/", cuentas.zonas, name="zonas"),
    path("zonas/<int:pk>/", cuentas.zona_editar, name="zona"),
    path("zonas/<int:pk>/estado/", cuentas.zona_estado, name="zona_estado"),
    path("zonas/departamento/<int:pk>/", cuentas.departamento_editar, name="departamento"),
    path("zonas/provincia/<int:pk>/", cuentas.provincia_editar, name="provincia"),
    path("comunidades/<int:pk>/", cuentas.comunidad_editar, name="comunidad"),
    path("comunidades/<int:pk>/estado/", cuentas.comunidad_estado, name="comunidad_estado"),
    path("revision/", catalogo.revision, name="revision"),
    path("revision/<int:pk>/", catalogo.revisar, name="revisar"),
    path("revision/<int:pk>/observacion/", catalogo.observar, name="observar"),
    path("reportes/", reportes.reportes, name="reportes"),
    path("reportes/ciclos.csv", reportes.exportar_ciclos, name="exportar_ciclos"),
    path("mercado/", mercado.panel_mercado, name="mercado"),
    path("mercado/<str:tipo>/<int:pk>/estado/", mercado.panel_mercado_estado, name="mercado_estado"),
    path("compradores/", mercado.panel_compradores, name="compradores"),
    path("compradores/<int:pk>/estado/", mercado.panel_comprador_estado, name="comprador_estado"),
]

consultas_urls = [
    path("", consultas.lista, name="lista"),
    path("nueva/", consultas.nueva, name="nueva"),
    path("<int:pk>/", consultas.detalle, name="detalle"),
    path("<int:pk>/cerrar/", consultas.cerrar, name="cerrar"),
]

alertas_urls = [
    path("alertas/", alertas.lista, name="lista"),
    path("alertas/nueva/", alertas.nueva, name="nueva"),
    path("alertas/alcance/", alertas.alcance, name="alcance"),
    path("alertas/<int:pk>/", alertas.detalle, name="detalle"),
    path("avisos/", alertas.bandeja, name="bandeja"),
    path("avisos/<int:pk>/", alertas.abrir, name="abrir"),
    path("avisos/leer-todas/", alertas.leer_todas, name="leer_todas"),
    path("avisos/suscribir/", alertas.suscribir, name="suscribir"),
    path("avisos/desuscribir/", alertas.desuscribir, name="desuscribir"),
]

agronomo = [
    path("", ciclos.agronomo_inicio, name="inicio"),
    path("productores/nuevo/", cuentas.registrar_productor, name="registrar_productor"),
    path("productores/<int:pk>/", ciclos.agronomo_productor, name="productor"),
    path("cultivos/", catalogo.cultivos, name="cultivos"),
    path("cultivos/nuevo/", catalogo.cultivo_nuevo, name="cultivo_nuevo"),
    path("cultivos/<int:pk>/", catalogo.cultivo_detalle, name="cultivo"),
    path("cultivos/<int:pk>/editar/", catalogo.cultivo_editar, name="cultivo_editar"),
    path("cultivos/<int:pk>/etapas/", catalogo.etapas, name="etapas"),
    path("cultivos/<int:pk>/etapas/nueva/", catalogo.etapa_form, name="etapa_nueva"),
    path("cultivos/<int:pk>/etapas/<int:etapa_id>/", catalogo.etapa_ver, name="etapa_ver"),
    path("cultivos/<int:pk>/etapas/<int:etapa_id>/editar/", catalogo.etapa_editar, name="etapa_editar"),
    path("cultivos/<int:pk>/actividades/nueva/", catalogo.actividad_form, name="actividad_nueva"),
    path("cultivos/<int:pk>/actividades/<int:actividad_id>/", catalogo.actividad_form, name="actividad_editar"),
    path("cultivos/<int:pk>/eliminar/<str:tipo>/<int:obj_id>/", catalogo.eliminar, name="eliminar"),
    path("cultivos/<int:pk>/enviar/", catalogo.enviar_revision, name="enviar_revision"),
]

productor = [
    path("", ciclos.inicio, name="inicio"),
    path("parcelas/", ciclos.parcelas, name="parcelas"),
    path("parcelas/nueva/", ciclos.parcela_form, name="parcela_nueva"),
    path("parcelas/<int:pk>/", ciclos.parcela_form, name="parcela_editar"),
    path("cultivos/", ciclos.elegir_cultivo, name="cultivos"),
    path("cultivos/<slug:slug>/empezar/", ciclos.empezar, name="empezar"),
    path("ciclos/<int:pk>/", ciclos.ciclo, name="ciclo"),
    path("ciclos/<int:pk>/actividad/<int:rid>/", ciclos.actividad, name="actividad"),
    path("ciclos/<int:pk>/actualizar-plan/", ciclos.actualizar_plan, name="actualizar_plan"),
    path("ciclos/<int:pk>/cosecha/", ciclos.cosecha, name="cosecha"),
    path("ciclos/<int:pk>/gastos/", ciclos.gastos, name="gastos"),
    path("ciclos/<int:pk>/gastos/<int:gid>/borrar/", ciclos.gasto_borrar, name="gasto_borrar"),
    path("ciclos/<int:pk>/cancelar/", ciclos.cancelar, name="cancelar"),
    path("historial/", ciclos.historial, name="historial"),
    path("gastos/", ciclos.mis_gastos, name="mis_gastos"),
    path("gastos/planilla.csv", ciclos.mis_gastos_csv, name="mis_gastos_csv"),
    path("ofertas/", mercado.mis_ofertas, name="ofertas"),
    path("ofertas/nueva/", mercado.nueva, name="oferta_nueva"),
    path("ofertas/<int:pk>/retirar/", mercado.retirar, name="oferta_retirar"),
    path("sin-conexion/paginas.json", ciclos.paginas_sin_conexion, name="paginas_sin_conexion"),
]

sitio_urls = [
    path("textos/", sitio.editar_textos, name="textos"),
]

# Pedidos de compra (compradores). El mercado público es publico:ofertas (/ofertas/).
mercado_urls = [
    path("mis-pedidos/", mercado.mis_pedidos, name="mis_pedidos"),
    path("mis-pedidos/nuevo/", mercado.pedido_nuevo, name="pedido_nuevo"),
    path("mis-pedidos/<int:pk>/retirar/", mercado.pedido_retirar, name="pedido_retirar"),
]

urlpatterns = [
    path("", include((publico, "publico"))),
    path("cuentas/", include("apps.cuentas.urls")),
    path("panel/", include((panel, "panel"))),
    path("panel/", include((sitio_urls, "sitio"))),
    path("agronomo/", include((agronomo, "agronomo"))),
    path("mi/", include((productor, "productor"))),
    path("mercado/", include((mercado_urls, "mercado"))),
    path("enfermedades/", include("apps.enfermedades.urls")),
    path("consultas/", include((consultas_urls, "consultas"))),
    path("", include((alertas_urls, "alertas"))),
    path("admin/", admin.site.urls),
    path(
        "manifest.webmanifest",
        TemplateView.as_view(template_name="manifest.webmanifest", content_type="application/manifest+json"),
        name="manifest",
    ),
    path("sw.js", TemplateView.as_view(template_name="sw.js", content_type="application/javascript"), name="sw"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
elif os.environ.get("DJANGO_SERVIR_MEDIA") == "1":
    urlpatterns += [re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT})]

# Páginas de error simples ("Error <código>" y el motivo). Ver apps/cuentas/errores.py.
handler400 = "apps.cuentas.errores.error_400"
handler403 = "apps.cuentas.errores.error_403"
handler404 = "apps.cuentas.errores.error_404"
handler500 = "apps.cuentas.errores.error_500"
