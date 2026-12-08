from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

app_name = "cuentas"

urlpatterns = [
    path("entrar/", views.EntrarView.as_view(), name="login"),
    path("entrar-rapido/", views.entrar_rapido, name="entrar_rapido"),
    path("salir/", auth_views.LogoutView.as_view(), name="logout"),
    path("registro/", views.registro, name="registro"),
    path("registro/comprador/", views.registro_comprador, name="registro_comprador"),
    path("inicio/", views.inicio, name="inicio"),
    path("perfil/", views.perfil, name="perfil"),
]
