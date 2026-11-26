from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.catalogo.models import Cultivo, Zona
from apps.ciclos.models import CicloCultivo

from .forms import (
    AgronomoForm,
    AsignarAgronomoForm,
    EntrarForm,
    RegistroCompradorForm,
    RegistroProductorForm,
    ZonaAgronomoForm,
)
from .models import Usuario
from .permisos import solo_admin, solo_agronomo


class EntrarView(auth_views.LoginView):
    template_name = "cuentas/entrar.html"
    authentication_form = EntrarForm
    redirect_authenticated_user = True


def registro(request):
    if request.user.is_authenticated:
        return redirect("cuentas:inicio")
    form = RegistroProductorForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        usuario = form.guardar()
        login(request, usuario)
        messages.success(request, "¡Bienvenido! Su cuenta fue creada. Ya puede registrar sus cultivos.")
        return redirect("productor:inicio")
    return render(request, "cuentas/registro.html", {"form": form})


def registro_comprador(request):
    """Registro simple para compradores: con la cuenta ven el contacto de los productores."""
    from django.utils.http import url_has_allowed_host_and_scheme

    siguiente = request.POST.get("next") or request.GET.get("next") or ""
    if not url_has_allowed_host_and_scheme(siguiente, allowed_hosts={request.get_host()}):
        siguiente = ""
    if request.user.is_authenticated:
        return redirect(siguiente or "cuentas:inicio")
    form = RegistroCompradorForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        usuario = form.guardar()
        login(request, usuario)
        messages.success(request, "Cuenta creada. Ya puede contactar a los productores por WhatsApp.")
        return redirect(siguiente or "publico:ofertas")
    return render(request, "cuentas/registro_comprador.html", {"form": form, "next": siguiente})


@login_required
def inicio(request):
    """Redirige a la pantalla principal de cada rol."""
    u = request.user
    if u.es_admin:
        return redirect("panel:inicio")
    if u.es_agronomo:
        return redirect("agronomo:inicio")
    if u.es_productor:
        return redirect("productor:inicio")
    return redirect("publico:ofertas")


# --- Agrónomo: registro de productores en campo -------------------------------


@solo_agronomo
def registrar_productor(request):
    form = RegistroProductorForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        p = form.guardar(registrado_por=request.user)
        messages.success(
            request,
            f"Productor {p} registrado. Puede entrar con su celular {p.username} y la contraseña que anotó.",
        )
        return redirect("agronomo:productor", pk=p.pk)
    return render(request, "cuentas/registrar_productor.html", {"form": form})


# --- Panel del administrador --------------------------------------------------


@solo_admin
def panel(request):
    productores = Usuario.objects.filter(rol=Usuario.Rol.PRODUCTOR)
    activos = CicloCultivo.objects.filter(estado=CicloCultivo.Estado.ACTIVO)
    contexto = {
        "n_productores": productores.count(),
        "n_sin_verificar": productores.filter(verificado=False, is_active=True).count(),
        "n_sin_agronomo": productores.filter(agronomo__isnull=True).count(),
        "n_agronomos": Usuario.objects.filter(rol=Usuario.Rol.AGRONOMO, is_active=True).count(),
        "n_revision": Cultivo.objects.filter(estado=Cultivo.Estado.REVISION).count(),
        "n_ciclos": activos.count(),
        "superficie": activos.aggregate(s=Sum("superficie_ha"))["s"] or 0,
        "por_cultivo": activos.values("cultivo__nombre")
        .annotate(n=Count("id"), sup=Sum("superficie_ha"))
        .order_by("-sup"),
        "por_zona": activos.values("parcela__comunidad__zona__nombre")
        .annotate(n=Count("id"), sup=Sum("superficie_ha"))
        .order_by("parcela__comunidad__zona__nombre"),
    }
    return render(request, "panel/inicio.html", contexto)


@solo_admin
def agronomos(request):
    lista = Usuario.objects.filter(rol=Usuario.Rol.AGRONOMO).annotate(
        n_productores=Count("productores_asignados", distinct=True)
    ).prefetch_related("zonas").order_by("-is_active", "first_name")
    return render(request, "panel/agronomos.html", {"agronomos": lista})


@solo_admin
def agronomo_nuevo(request):
    form = AgronomoForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        a = form.save()
        messages.success(request, f"Agrónomo {a} creado.")
        return redirect("panel:agronomos")
    return render(request, "form.html", {"form": form, "titulo": "Nuevo agrónomo", "volver": "panel:agronomos"})


@solo_admin
@require_POST
def agronomo_estado(request, pk):
    a = get_object_or_404(Usuario, pk=pk, rol=Usuario.Rol.AGRONOMO)
    a.is_active = not a.is_active
    a.save(update_fields=["is_active"])
    messages.success(request, f"{a} {'activado' if a.is_active else 'desactivado'}.")
    return redirect("panel:agronomos")


@solo_admin
def productores(request):
    qs = Usuario.objects.filter(rol=Usuario.Rol.PRODUCTOR).select_related("comunidad__zona", "agronomo")
    zona = request.GET.get("zona")
    filtro = request.GET.get("filtro")
    buscar = request.GET.get("q", "").strip()
    if zona:
        qs = qs.filter(comunidad__zona_id=zona)
    if filtro == "sin_verificar":
        qs = qs.filter(verificado=False)
    elif filtro == "sin_agronomo":
        qs = qs.filter(agronomo__isnull=True)
    if buscar:
        qs = qs.filter(Q(first_name__icontains=buscar) | Q(last_name__icontains=buscar) | Q(username__icontains=buscar))
    contexto = {
        "productores": qs.order_by("verificado", "first_name")[:200],
        "zonas": Zona.objects.all(),
        "zona": zona,
        "filtro": filtro,
        "q": buscar,
    }
    return render(request, "panel/productores.html", contexto)


@solo_admin
def productor_admin(request, pk):
    p = get_object_or_404(Usuario, pk=pk, rol=Usuario.Rol.PRODUCTOR)
    form = AsignarAgronomoForm(request.POST or None, instance=p)
    if request.method == "POST":
        accion = request.POST.get("accion")
        if accion == "verificar":
            p.verificado = not p.verificado
            p.verificado_en = timezone.now() if p.verificado else None
            p.save(update_fields=["verificado", "verificado_en"])
            if p.verificado:
                from apps.mercado.avisos import productor_verificado

                productor_verificado(p)
            messages.success(request, f"{p} {'verificado' if p.verificado else 'marcado como no verificado'}.")
            return redirect("panel:productor", pk=p.pk)
        if accion == "activo":
            p.is_active = not p.is_active
            p.save(update_fields=["is_active"])
            messages.success(request, f"Cuenta {'activada' if p.is_active else 'desactivada'}.")
            return redirect("panel:productor", pk=p.pk)
        if form.is_valid():
            form.save()
            messages.success(request, "Agrónomo asignado.")
            return redirect("panel:productor", pk=p.pk)
    ciclos = p.ciclos.select_related("cultivo", "parcela")
    return render(request, "panel/productor.html", {"p": p, "form": form, "ciclos": ciclos})


@solo_admin
def zonas(request):
    lista = Zona.objects.select_related("agronomo").annotate(
        n_productores=Count("comunidades__usuarios", filter=Q(comunidades__usuarios__rol="productor"))
    )
    return render(request, "panel/zonas.html", {"zonas": lista})


@solo_admin
def zona_editar(request, pk):
    zona = get_object_or_404(Zona, pk=pk)
    form = ZonaAgronomoForm(request.POST or None, instance=zona)
    if request.method == "POST" and form.is_valid():
        zona = form.save()
        if form.cleaned_data["aplicar_existentes"]:
            n = Usuario.objects.filter(rol=Usuario.Rol.PRODUCTOR, comunidad__zona=zona).update(agronomo=zona.agronomo)
            messages.success(request, f"Zona actualizada y {n} productores asignados a {zona.agronomo or 'nadie'}.")
        else:
            messages.success(request, "Zona actualizada. Los productores nuevos se asignarán automáticamente.")
        return redirect("panel:zonas")
    return render(request, "form.html", {"form": form, "titulo": f"Agrónomo de la zona {zona}", "volver": "panel:zonas"})
