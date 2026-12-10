from django.urls import path

from . import views, views_fotos

app_name = "enfermedades"

urlpatterns = [
    path("", views.lista, name="lista"),
    path("diagnosticar/", views.diagnosticar, name="diagnosticar"),
    path("diagnosticar/<int:pk>/", views.resultado_analisis, name="resultado"),
    path("diagnosticar/<int:pk>/eliminar/", views.eliminar_analisis, name="eliminar_analisis"),
    path("gestion/", views.gestion, name="gestion"),
    path("gestion/nueva/", views.crear, name="nueva"),
    path("gestion/<int:pk>/editar/", views.editar, name="editar"),
    path("gestion/<int:pk>/foto/editar/", views_fotos.editar_foto, name="editar_foto"),
    path("gestion/<int:pk>/foto/eliminar/", views_fotos.eliminar_foto, name="eliminar_foto"),
    path("gestion/<int:pk>/foto/portada/", views_fotos.portada_foto, name="portada_foto"),
    path("gestion/<int:pk>/imagenes/", views_fotos.agregar_imagenes, name="agregar_imagenes"),
    path("gestion/imagen/<int:img_id>/eliminar/", views_fotos.eliminar_imagen, name="eliminar_imagen"),
    path("gestion/<int:pk>/estado/", views.estado, name="estado"),
    path("gestion/<int:pk>/eliminar/", views.eliminar, name="eliminar"),
    path("<slug:slug>/", views.detalle, name="detalle"),
]
