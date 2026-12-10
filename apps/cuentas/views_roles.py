"""Roles y permisos del panel: lista de roles, crear y editar, y personas de cada rol."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .forms import CuentaConRolForm, RolForm
from .models import PERMISOS, RolUsuario, Usuario
from .permisos import requiere_permiso, rol_requerido

# Pantallas propias de los roles de sistema que tienen muchas personas.
LISTA_DE_SISTEMA = {
    "productor": ("panel:productores", "productores"),
    "agronomo": ("panel:agronomos", "roles"),
    "comprador": ("panel:compradores", "roles"),
}


def personas_del_rol(rol):
    """Quien tiene el rol asignado; en los de sistema, también quien no tiene ninguno."""
    filtro = Q(rol_asignado=rol)
    if rol.sistema:
        filtro |= Q(rol=rol.tipo, rol_asignado__isnull=True)
    return Usuario.objects.filter(filtro)


def lista_permisos(rol):
    """(código, nombre, descripción, lo tiene) para mostrar los permisos de un rol."""
    tiene = rol.permisos_efectivos
    return [(c, n, d, c in tiene) for c, n, d in PERMISOS]


@rol_requerido(permiso=None)
def roles(request):
    # Se entra con "roles" (todo) o solo con "productores" (ve su acceso a la lista).
    if not (request.user.tiene_permiso("roles") or request.user.tiene_permiso("productores")):
        raise PermissionDenied
    orden = {t: i for i, (t, _) in enumerate(RolUsuario.TIPOS)}
    lista = sorted(RolUsuario.objects.all(), key=lambda r: (not r.sistema, orden[r.tipo], r.nombre.lower()))
    productores = Usuario.objects.filter(rol=Usuario.Rol.PRODUCTOR, is_active=True)
    n_sin_verificar = productores.filter(verificado=False).count()
    u = request.user
    pendientes_tipo = {"productor": [], "agronomo": []}
    if u.tiene_permiso("productores"):
        pendientes_tipo["productor"] = [
            (n_sin_verificar, "por verificar", reverse("panel:productores") + "?filtro=sin_verificar"),
            (
                productores.filter(agronomo__isnull=True).count(),
                "sin agrónomo",
                reverse("panel:productores") + "?filtro=sin_agronomo",
            ),
        ]
    if u.tiene_permiso("revision"):
        from apps.catalogo.models import Cultivo

        pendientes_tipo["agronomo"] = [
            (
                Cultivo.objects.filter(estado=Cultivo.Estado.REVISION).count(),
                "cultivos en revisión",
                reverse("panel:revision"),
            ),
        ]
    for r in lista:
        r.n_personas = personas_del_rol(r).filter(is_active=True).count()
        r.n_permisos = len(r.permisos_efectivos)
        r.pct_permisos = round(100 * r.n_permisos / len(PERMISOS))
        r.lista_url = LISTA_DE_SISTEMA.get(r.tipo, (None,))[0] if r.sistema else None
        r.pendientes = [p for p in pendientes_tipo.get(r.tipo, []) if p[0]] if r.sistema else []
    return render(
        request,
        "panel/roles.html",
        {
            "roles": lista,
            "permisos": PERMISOS,
            "n_permisos": len(PERMISOS),
            "n_sin_verificar": n_sin_verificar,
            "puede_roles": request.user.tiene_permiso("roles"),
        },
    )


@requiere_permiso("roles")
def rol_nuevo(request):
    form = RolForm(request.POST or None, initial={"tipo": "admin"})
    if request.method == "POST" and form.is_valid():
        r = form.save()
        messages.success(request, f"Rol «{r}» creado. Ahora puede agregar personas.")
        return redirect("panel:rol", pk=r.pk)
    return render(
        request,
        "panel/rol_form.html",
        {"form": form, "titulo": "Nuevo rol", "permisos": [(c, n, d, True) for c, n, d in PERMISOS]},
    )


@requiere_permiso("roles")
def rol_editar(request, pk):
    r = get_object_or_404(RolUsuario, pk=pk)
    form = RolForm(request.POST or None, instance=r)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Rol «{r}» guardado.")
        return redirect("panel:rol", pk=r.pk)
    return render(
        request,
        "panel/rol_form.html",
        {"form": form, "el_rol": r, "titulo": f"Editar rol: {r}", "permisos": lista_permisos(r)},
    )


@requiere_permiso("roles")
def rol_detalle(request, pk):
    r = get_object_or_404(RolUsuario, pk=pk)
    lista = LISTA_DE_SISTEMA.get(r.tipo) if r.sistema else None
    if lista:
        # Productores, agrónomos y compradores ya tienen su pantalla completa.
        return redirect(lista[0])
    personas = personas_del_rol(r).order_by("-is_active", "first_name", "username")
    crea_cuentas = r.tipo in ("admin", "agronomo")
    form = CuentaConRolForm(request.POST or None, rol=r) if crea_cuentas else None
    if request.method == "POST" and form is not None and form.is_valid():
        u = form.save()
        messages.success(request, f"Cuenta de {u} creada con el rol «{r}». Entra con el usuario {u.username}.")
        return redirect("panel:rol", pk=r.pk)
    otros = RolUsuario.objects.filter(tipo=r.tipo).exclude(pk=r.pk)
    return render(
        request,
        "panel/rol.html",
        {
            "el_rol": r,
            "personas": personas,
            "form": form,
            "otros_roles": otros,
        },
    )


@requiere_permiso("roles")
@require_POST
def rol_eliminar(request, pk):
    r = get_object_or_404(RolUsuario, pk=pk)
    if r.sistema:
        raise PermissionDenied
    if r.usuarios.exists():
        messages.error(request, f"El rol «{r}» todavía tiene personas. Cámbielas de rol antes de borrarlo.")
        return redirect("panel:rol", pk=r.pk)
    r.delete()
    messages.success(request, f"Rol «{r}» borrado.")
    return redirect("panel:roles")


@requiere_permiso("roles")
@require_POST
def persona_cambiar_rol(request, pk):
    u = get_object_or_404(Usuario, pk=pk)
    if u.pk == request.user.pk:
        messages.error(request, "No puede cambiar su propio rol: podría quedarse sin acceso.")
        return redirect("panel:roles")
    nuevo = get_object_or_404(RolUsuario, pk=request.POST.get("rol"), tipo=u.rol)
    u.rol_asignado = None if nuevo.sistema else nuevo
    u.save(update_fields=["rol_asignado"])
    messages.success(request, f"{u} ahora tiene el rol «{nuevo}».")
    if nuevo.sistema and nuevo.tipo in LISTA_DE_SISTEMA:
        return redirect(LISTA_DE_SISTEMA[nuevo.tipo][0])
    return redirect("panel:rol", pk=nuevo.pk)
