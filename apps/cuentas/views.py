from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Prefetch, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.catalogo.models import Comunidad, Cultivo, Zona
from apps.ciclos.models import CicloCultivo

from .forms import (
    AgronomoForm,
    AsignarAgronomoForm,
    ComunidadForm,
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
    ciclos = list(p.ciclos.select_related("cultivo", "parcela").order_by("-fecha_inicio"))
    for c in ciclos:
        # Solo lectura, para mostrar en la ficha y en el detalle del ciclo.
        c.pct = c.avance()
        c.n_atrasadas = len(c.atrasadas()) if c.estado == "activo" else 0
        c.prox = c.proxima() if c.estado == "activo" else None
    parcelas = list(p.parcelas.all())
    resumen = {
        "en_curso": sum(1 for c in ciclos if c.estado == "activo"),
        "parcelas": len(parcelas),
        "hectareas": sum(x.superficie_ha for x in parcelas),
        "ofertas": sum(1 for o in p.ofertas.all() if o.activa),
        "atrasadas": sum(c.n_atrasadas for c in ciclos),
    }
    return render(
        request, "panel/productor.html", {"p": p, "form": form, "ciclos": ciclos, "resumen": resumen}
    )


PRODUCTORES = Q(usuarios__rol="productor")


@solo_admin
def zonas(request):
    """Zonas y comunidades: crear, renombrar, desactivar y asignar agrónomo."""
    comunidades = Comunidad.objects.order_by("-activa", "nombre")
    lista = (
        Zona.objects.select_related("agronomo")
        .annotate(n_productores=Count("comunidades__usuarios", filter=Q(comunidades__usuarios__rol="productor")))
        .prefetch_related(Prefetch("comunidades", queryset=comunidades))
        .order_by("-activa", "nombre")
    )
    form = ZonaAgronomoForm(prefix="nueva")
    if request.method == "POST":
        form = ZonaAgronomoForm(request.POST, prefix="nueva")
        if form.is_valid():
            zona = form.save()
            messages.success(request, f"Zona «{zona}» creada. Ahora agregue sus comunidades.")
            return redirect("panel:zona", pk=zona.pk)
    return render(request, "panel/zonas.html", {"zonas": lista, "form": form})


@solo_admin
def zona_editar(request, pk):
    zona = get_object_or_404(Zona.objects.select_related("agronomo"), pk=pk)
    form = ZonaAgronomoForm(instance=zona)
    form_comunidad = ComunidadForm(initial={"zona": zona}, prefix="com")
    if request.method == "POST" and "com-nombre" in request.POST:
        form_comunidad = ComunidadForm(request.POST, prefix="com")
        if form_comunidad.is_valid():
            c = form_comunidad.save()
            messages.success(request, f"Comunidad «{c.nombre}» agregada a {c.zona}.")
            return redirect("panel:zona", pk=c.zona_id)
    elif request.method == "POST":
        form = ZonaAgronomoForm(request.POST, instance=zona)
        if form.is_valid():
            zona = form.save()
            if form.cleaned_data["aplicar_existentes"]:
                n = Usuario.objects.filter(rol=Usuario.Rol.PRODUCTOR, comunidad__zona=zona).update(agronomo=zona.agronomo)
                messages.success(request, f"Zona actualizada y {n} productores asignados a {zona.agronomo or 'nadie'}.")
            else:
                messages.success(request, "Zona actualizada. Los productores nuevos se asignarán automáticamente.")
            return redirect("panel:zona", pk=zona.pk)
    comunidades = zona.comunidades.annotate(
        n_productores=Count("usuarios", filter=PRODUCTORES, distinct=True), n_parcelas=Count("parcelas", distinct=True)
    ).order_by("-activa", "nombre")
    contexto = {"zona": zona, "form": form, "form_comunidad": form_comunidad, "comunidades": comunidades}
    return render(request, "panel/zona.html", contexto)


@solo_admin
@require_POST
def zona_estado(request, pk):
    zona = get_object_or_404(Zona, pk=pk)
    zona.activa = not zona.activa
    zona.save(update_fields=["activa"])
    if zona.activa:
        messages.success(request, f"Zona «{zona}» activada.")
    else:
        messages.success(request, f"Zona «{zona}» desactivada. Sus productores y parcelas siguen igual.")
    return redirect("panel:zona", pk=zona.pk)


@solo_admin
def comunidad_editar(request, pk):
    c = get_object_or_404(Comunidad.objects.select_related("zona"), pk=pk)
    form = ComunidadForm(request.POST or None, instance=c)
    if request.method == "POST" and form.is_valid():
        c = form.save()
        messages.success(request, f"Comunidad «{c.nombre}» guardada.")
        return redirect("panel:zona", pk=c.zona_id)
    volver = reverse("panel:zona", args=[c.zona_id])
    return render(request, "form.html", {"form": form, "titulo": f"Comunidad {c.nombre}", "volver_url": volver})


@solo_admin
@require_POST
def comunidad_estado(request, pk):
    c = get_object_or_404(Comunidad, pk=pk)
    c.activa = not c.activa
    c.save(update_fields=["activa"])
    messages.success(request, f"Comunidad «{c.nombre}» {'activada' if c.activa else 'desactivada'}.")
    return redirect("panel:zona", pk=c.zona_id)
