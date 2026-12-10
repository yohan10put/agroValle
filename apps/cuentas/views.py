from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Prefetch, Q, Sum
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from apps.catalogo.models import Comunidad, Cultivo, Departamento, Provincia, Zona
from apps.ciclos.models import CicloCultivo

from .context_processors import ROLES_RAPIDOS

from .forms import (
    AgronomoEditarForm,
    AgronomoForm,
    AsignarAgronomoForm,
    ComunidadForm,
    DepartamentoForm,
    EntrarForm,
    PerfilDatosForm,
    PerfilFotoForm,
    ProvinciaForm,
    RegistroCompradorForm,
    RegistroProductorForm,
    ZonaAgronomoForm,
)
from .models import Usuario
from .permisos import requiere_permiso, rol_requerido, solo_admin


class EntrarView(auth_views.LoginView):
    template_name = "cuentas/entrar.html"
    authentication_form = EntrarForm
    redirect_authenticated_user = True


@require_POST
def entrar_rapido(request):
    """Acceso rápido en 1 clic por rol (solo en desarrollo, cuando DEBUG=True)."""
    if not settings.DEBUG:
        raise Http404()
    rol = request.POST.get("rol", "")
    preferidos = {r: u for r, _, u, _ in ROLES_RAPIDOS}
    usuario = None
    if rol in preferidos:
        usuario = (
            Usuario.objects.filter(username=preferidos[rol], is_active=True).first()
            or Usuario.objects.filter(rol=rol, is_active=True).order_by("id").first()
        )
    if not usuario:
        messages.error(request, "No hay un usuario activo disponible para ese rol.")
        return redirect("cuentas:login")
    login(request, usuario)
    siguiente = request.POST.get("next") or ""
    if siguiente and url_has_allowed_host_and_scheme(siguiente, allowed_hosts={request.get_host()}):
        return redirect(siguiente)
    return redirect("cuentas:inicio")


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


@login_required
def perfil(request):
    """Mi perfil: cambiar nombre y apellido, y cambiar o quitar la foto."""
    u = request.user
    form = PerfilFotoForm()
    datos = PerfilDatosForm(instance=u)
    if request.method == "POST":
        if request.POST.get("accion") == "datos":
            datos = PerfilDatosForm(request.POST, instance=u)
            if datos.is_valid():
                datos.save()
                messages.success(request, "Nombre actualizado.")
                return redirect("cuentas:perfil")
            u.refresh_from_db()
            return render(request, "cuentas/perfil.html", {"form": form, "datos": datos})
        if request.POST.get("accion") == "quitar":
            if u.foto:
                u.foto.delete(save=False)
                u.foto = ""
                u.save(update_fields=["foto"])
                messages.success(request, "Foto de perfil quitada.")
            return redirect("cuentas:perfil")
        form = PerfilFotoForm(request.POST, request.FILES)
        if form.is_valid():
            form.guardar(u)
            messages.success(request, "Foto de perfil actualizada.")
            return redirect("cuentas:perfil")
    return render(request, "cuentas/perfil.html", {"form": form, "datos": datos})


# --- Agrónomo: registro de productores en campo -------------------------------


@rol_requerido("agronomo", permiso="productores")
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
    from apps.enfermedades.models import AnalisisImagen
    from apps.mercado.models import Oferta

    productores = Usuario.objects.filter(rol=Usuario.Rol.PRODUCTOR)
    activos = CicloCultivo.objects.filter(estado=CicloCultivo.Estado.ACTIVO)
    por_cultivo = list(
        activos.values("cultivo_id", "cultivo__nombre")
        .annotate(n=Count("id"), sup=Sum("superficie_ha"))
        .order_by("-sup")
    )
    por_zona = list(
        activos.values("parcela__comunidad__zona__nombre")
        .annotate(n=Count("id"), sup=Sum("superficie_ha"))
        .order_by("parcela__comunidad__zona__nombre")
    )

    # Datos para el gráfico multicolor agrupado (hasta 5 cultivos)
    ofertas_por_cultivo = dict(
        Oferta.objects.visibles().values_list("cultivo_id").annotate(n=Count("id"))
    )
    analisis_por_cultivo = dict(
        AnalisisImagen.objects.exclude(cultivo__isnull=True).values_list("cultivo_id").annotate(n=Count("id"))
    )
    grupos_brutos = []
    vistos_cultivos = set()
    for f in por_cultivo[:5]:
        cid = f["cultivo_id"]
        vistos_cultivos.add(cid)
        grupos_brutos.append({
            "nombre": f["cultivo__nombre"],
            "ciclos": int(f["n"] or 0),
            "sup": round(float(f["sup"] or 0), 1),
            "ofertas": int(ofertas_por_cultivo.get(cid, 0)),
            "analisis": int(analisis_por_cultivo.get(cid, 0)),
        })
    if len(grupos_brutos) < 4:
        for c in Cultivo.objects.filter(activo=True).exclude(pk__in=vistos_cultivos)[: 4 - len(grupos_brutos)]:
            grupos_brutos.append({
                "nombre": c.nombre,
                "ciclos": 0,
                "sup": 0.0,
                "ofertas": int(ofertas_por_cultivo.get(c.pk, 0)),
                "analisis": int(analisis_por_cultivo.get(c.pk, 0)),
            })

    max_c = max((g["ciclos"] for g in grupos_brutos), default=1) or 1
    max_s = max((g["sup"] for g in grupos_brutos), default=1.0) or 1.0
    max_o = max((g["ofertas"] for g in grupos_brutos), default=1) or 1
    max_a = max((g["analisis"] for g in grupos_brutos), default=1) or 1

    def _altura_pct(val, maximo):
        if not val:
            return 4
        return max(10, min(100, round((float(val) / float(maximo)) * 100)))

    grafico_grupos = [
        {
            **g,
            "h_ciclos": _altura_pct(g["ciclos"], max_c),
            "h_sup": _altura_pct(g["sup"], max_s),
            "h_ofertas": _altura_pct(g["ofertas"], max_o),
            "h_analisis": _altura_pct(g["analisis"], max_a),
        }
        for g in grupos_brutos
    ]

    contexto = {
        "n_productores": productores.count(),
        "n_sin_verificar": productores.filter(verificado=False, is_active=True).count(),
        "n_sin_agronomo": productores.filter(agronomo__isnull=True).count(),
        "n_agronomos": Usuario.objects.filter(rol=Usuario.Rol.AGRONOMO, is_active=True).count(),
        "n_revision": Cultivo.objects.filter(estado=Cultivo.Estado.REVISION).count(),
        "n_ciclos": activos.count(),
        "n_analisis": AnalisisImagen.objects.count(),
        "superficie": activos.aggregate(s=Sum("superficie_ha"))["s"] or 0,
        "por_cultivo": por_cultivo,
        "por_zona": por_zona,
        "grafico_grupos": grafico_grupos,
    }
    return render(request, "panel/inicio.html", contexto)


@requiere_permiso("roles")
def agronomos(request, form=None, form_editar=None):
    lista = list(
        Usuario.objects.filter(rol=Usuario.Rol.AGRONOMO)
        .annotate(n_productores=Count("productores_asignados", distinct=True))
        .prefetch_related("zonas")
        .order_by("-is_active", "first_name")
    )
    for a in lista:
        # Cada tarjeta tiene su ventana "Editar"; si falló al guardar, vuelve con los errores.
        if form_editar is not None and form_editar.instance.pk == a.pk:
            a.form_editar = form_editar
        else:
            a.form_editar = AgronomoEditarForm(instance=a, prefix=f"e{a.pk}")
    contexto = {
        "agronomos": lista,
        "n_activos": sum(1 for a in lista if a.is_active),
        "form": form or AgronomoForm(),
        "abrir_editar": form_editar.instance.pk if form_editar is not None else None,
    }
    return render(request, "panel/agronomos.html", contexto)


@requiere_permiso("roles")
def agronomo_nuevo(request):
    # El formulario vive en una ventana flotante de la lista de agrónomos.
    if request.method != "POST":
        return redirect("panel:agronomos")
    form = AgronomoForm(request.POST)
    if form.is_valid():
        a = form.save()
        messages.success(request, f"Agrónomo {a} creado.")
        return redirect("panel:agronomos")
    return agronomos(request, form=form)


@requiere_permiso("roles")
@require_POST
def agronomo_editar(request, pk):
    a = get_object_or_404(Usuario, pk=pk, rol=Usuario.Rol.AGRONOMO)
    form = AgronomoEditarForm(request.POST, instance=a, prefix=f"e{a.pk}")
    if form.is_valid():
        form.save()
        messages.success(request, f"Datos de {a} guardados.")
        return redirect("panel:agronomos")
    return agronomos(request, form_editar=form)


@requiere_permiso("roles")
@require_POST
def agronomo_estado(request, pk):
    a = get_object_or_404(Usuario, pk=pk, rol=Usuario.Rol.AGRONOMO)
    a.is_active = not a.is_active
    a.save(update_fields=["is_active"])
    messages.success(request, f"{a} {'activado' if a.is_active else 'desactivado'}.")
    return redirect("panel:agronomos")


@requiere_permiso("productores")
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
        qs = qs.filter(
            Q(first_name__icontains=buscar) | Q(last_name__icontains=buscar) | Q(username__icontains=buscar)
        )
    contexto = {
        "productores": qs.order_by("verificado", "first_name")[:200],
        "zonas": Zona.objects.all(),
        "zona": zona,
        "filtro": filtro,
        "q": buscar,
    }
    return render(request, "panel/productores.html", contexto)


@requiere_permiso("productores")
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


@requiere_permiso("zonas")
def zonas(request):
    """Territorio: departamentos → provincias → municipios (zonas) → comunidades."""
    municipios = _municipios_con_datos()
    provincias = Provincia.objects.annotate(
        n_municipios=Count("municipios", distinct=True),
        n_comunidades=Count("municipios__comunidades", distinct=True),
        n_productores=Count(
            "municipios__comunidades__usuarios",
            filter=Q(municipios__comunidades__usuarios__rol="productor"),
            distinct=True,
        ),
    ).order_by("-n_municipios", "nombre")
    departamentos = Departamento.objects.prefetch_related(Prefetch("provincias", queryset=provincias))
    form = ZonaAgronomoForm(prefix="nueva")
    form_dep = DepartamentoForm(prefix="dep")
    form_prov = ProvinciaForm(prefix="prov")
    abierto, abierto_id = "", ""
    if request.method == "POST":
        accion = request.POST.get("accion", "municipio")
        if accion == "departamento":
            form_dep = DepartamentoForm(request.POST, prefix="dep")
            if form_dep.is_valid():
                d = form_dep.save()
                messages.success(request, f"Departamento «{d}» creado. Ahora agregue sus provincias.")
                return redirect(f"{reverse('panel:zonas')}#dep-{d.pk}")
            abierto = "dep"
        elif accion == "provincia":
            form_prov = ProvinciaForm(request.POST, prefix="prov")
            if form_prov.is_valid():
                p = form_prov.save()
                messages.success(
                    request, f"Provincia «{p}» agregada a {p.departamento}. Ahora agregue sus municipios."
                )
                return redirect("panel:provincia", pk=p.pk)
            abierto, abierto_id = "prov", request.POST.get("prov-departamento", "")
        else:
            form = ZonaAgronomoForm(request.POST, prefix="nueva")
            if form.is_valid():
                zona = form.save()
                messages.success(request, f"Municipio «{zona}» creado. Ahora agregue sus comunidades.")
                return redirect("panel:zona", pk=zona.pk)
            abierto, abierto_id = "mun", request.POST.get("nueva-provincia", "")
    contexto = {
        "departamentos": departamentos,
        "sin_ubicar": [z for z in municipios if z.provincia_id is None],
        "agronomos": form.fields["agronomo"].queryset,
        "form": form,
        "form_dep": form_dep,
        "form_prov": form_prov,
        "abierto": abierto,
        "abierto_id": int(abierto_id) if str(abierto_id).isdigit() else None,
    }
    return render(request, "panel/zonas.html", contexto)


@requiere_permiso("zonas")
def departamento_editar(request, pk):
    d = get_object_or_404(Departamento, pk=pk)
    if request.method == "POST" and request.POST.get("accion") == "eliminar":
        if d.provincias.exists():
            messages.error(request, f"«{d}» tiene provincias: muévalas o elimínelas primero.")
            return redirect("panel:departamento", pk=pk)
        d.delete()
        messages.success(request, f"Departamento «{d.nombre}» eliminado.")
        return redirect("panel:zonas")
    form = DepartamentoForm(request.POST or None, instance=d)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Departamento «{d}» guardado.")
        return redirect(f"{reverse('panel:zonas')}#dep-{d.pk}")
    return render(
        request,
        "panel/territorio_form.html",
        {"form": form, "obj": d, "tipo": "departamento", "vacio": not d.provincias.exists()},
    )


def _municipios_con_datos():
    """Municipios con sus comunidades y el número de productores, para las tarjetas."""
    return (
        Zona.objects.select_related("agronomo")
        .annotate(n_productores=Count("comunidades__usuarios", filter=Q(comunidades__usuarios__rol="productor")))
        .prefetch_related(Prefetch("comunidades", queryset=Comunidad.objects.order_by("-activa", "nombre")))
        .order_by("-activa", "nombre")
    )


@requiere_permiso("zonas")
def provincia_editar(request, pk):
    """Página de una provincia: sus municipios en tarjetas, agregar municipio, renombrar o eliminar."""
    p = get_object_or_404(Provincia.objects.select_related("departamento"), pk=pk)
    form = ProvinciaForm(instance=p, prefix="prov")
    form_mun = ZonaAgronomoForm(prefix="nueva")
    abierto = ""
    if request.method == "POST":
        accion = request.POST.get("accion")
        if accion == "eliminar":
            if p.municipios.exists():
                messages.error(request, f"«{p}» tiene municipios: muévalos o elimínelos primero.")
                return redirect("panel:provincia", pk=pk)
            p.delete()
            messages.success(request, f"Provincia «{p.nombre}» eliminada.")
            return redirect(f"{reverse('panel:zonas')}#dep-{p.departamento_id}")
        if accion == "municipio":
            datos = request.POST.copy()
            datos["nueva-provincia"] = p.pk
            form_mun = ZonaAgronomoForm(datos, prefix="nueva")
            if form_mun.is_valid():
                zona = form_mun.save()
                messages.success(request, f"Municipio «{zona}» creado en {p}. Ahora agregue sus comunidades.")
                return redirect("panel:zona", pk=zona.pk)
            abierto = "mun"
        else:
            form = ProvinciaForm(request.POST, instance=p, prefix="prov")
            if form.is_valid():
                form.save()
                messages.success(request, f"Provincia «{p}» guardada.")
                return redirect("panel:provincia", pk=p.pk)
            abierto = "editar"
    p.lista_municipios = list(_municipios_con_datos().filter(provincia=p))
    contexto = {
        "prov": p,
        "form": form,
        "form_mun": form_mun,
        "agronomos": form_mun.fields["agronomo"].queryset,
        "abierto": abierto,
    }
    return render(request, "panel/provincia.html", contexto)


@requiere_permiso("zonas")
def zona_editar(request, pk):
    zona = get_object_or_404(Zona.objects.select_related("agronomo", "provincia__departamento"), pk=pk)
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
                n = Usuario.objects.filter(rol=Usuario.Rol.PRODUCTOR, comunidad__zona=zona).update(
                    agronomo=zona.agronomo
                )
                messages.success(
                    request, f"Municipio actualizado y {n} productores asignados a {zona.agronomo or 'nadie'}."
                )
            else:
                messages.success(
                    request, "Municipio actualizado. Los productores nuevos se asignarán automáticamente."
                )
            return redirect("panel:zona", pk=zona.pk)
    comunidades = zona.comunidades.annotate(
        n_productores=Count("usuarios", filter=PRODUCTORES, distinct=True), n_parcelas=Count("parcelas", distinct=True)
    ).order_by("-activa", "nombre")
    comunidades = list(comunidades)
    contexto = {
        "zona": zona,
        "form": form,
        "form_comunidad": form_comunidad,
        "comunidades": comunidades,
        "total_productores": sum(c.n_productores for c in comunidades),
        "total_parcelas": sum(c.n_parcelas for c in comunidades),
        "n_activas": sum(1 for c in comunidades if c.activa),
    }
    return render(request, "panel/zona.html", contexto)


@requiere_permiso("zonas")
@require_POST
def zona_estado(request, pk):
    zona = get_object_or_404(Zona, pk=pk)
    zona.activa = not zona.activa
    zona.save(update_fields=["activa"])
    if zona.activa:
        messages.success(request, f"Municipio «{zona}» activado.")
    else:
        messages.success(request, f"Municipio «{zona}» desactivado. Sus productores y parcelas siguen igual.")
    return redirect("panel:zona", pk=zona.pk)


@requiere_permiso("zonas")
def comunidad_editar(request, pk):
    c = get_object_or_404(Comunidad.objects.select_related("zona"), pk=pk)
    form = ComunidadForm(request.POST or None, instance=c)
    if request.method == "POST" and form.is_valid():
        c = form.save()
        messages.success(request, f"Comunidad «{c.nombre}» guardada.")
        return redirect("panel:zona", pk=c.zona_id)
    volver = reverse("panel:zona", args=[c.zona_id])
    return render(request, "form.html", {"form": form, "titulo": f"Comunidad {c.nombre}", "volver_url": volver})


@requiere_permiso("zonas")
@require_POST
def comunidad_estado(request, pk):
    c = get_object_or_404(Comunidad, pk=pk)
    c.activa = not c.activa
    c.save(update_fields=["activa"])
    messages.success(request, f"Comunidad «{c.nombre}» {'activada' if c.activa else 'desactivada'}.")
    return redirect("panel:zona", pk=c.zona_id)
