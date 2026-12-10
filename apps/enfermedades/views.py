
from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.catalogo.models import Cultivo
from apps.cuentas.permisos import rol_requerido

from .analisis import analizar_imagen_planta
from .firmas import calcular_firma
from .forms import ClaveGeminiForm, DiagnosticoForm, EnfermedadForm
from .models import AnalisisImagen, ConfiguracionIA, Enfermedad, ImagenEnfermedad

editor = rol_requerido("agronomo", permiso="enfermedades")


def _es_tecnico(usuario):
    return usuario.is_authenticated and (usuario.es_admin or usuario.es_agronomo)


def lista(request):
    """Guía pública de enfermedades por cultivo."""
    cultivo_slug = request.GET.get("cultivo", "").strip()
    tipo = request.GET.get("tipo", "").strip()
    texto = request.GET.get("q", "").strip()[:60]

    qs = Enfermedad.objects.visibles()
    if cultivo_slug:
        qs = qs.filter(cultivo__slug=cultivo_slug)
    if tipo and tipo in Enfermedad.Tipo.values:
        qs = qs.filter(tipo=tipo)
    else:
        tipo = ""
    if texto:
        qs = qs.filter(
            Q(nombre__icontains=texto)
            | Q(nombre_cientifico__icontains=texto)
            | Q(descripcion__icontains=texto)
            | Q(como_afecta__icontains=texto)
            | Q(como_combatir__icontains=texto)
            | Q(cultivo__nombre__icontains=texto)
        )

    cultivos = Cultivo.objects.filter(activo=True, version__gt=0).order_by("nombre")
    return render(
        request,
        "enfermedades/lista.html",
        {
            "enfermedades": qs[:120],
            "cultivos": cultivos,
            "tipos": Enfermedad.Tipo.choices,
            "cultivo_elegido": cultivo_slug,
            "tipo_elegido": tipo,
            "texto": texto,
            "hay_filtros": bool(cultivo_slug or tipo or texto),
            "es_tecnico": _es_tecnico(request.user),
        },
    )


def _guardar_galeria(enfermedad, archivos):
    """Guarda múltiples imágenes de referencia y precalcula su firma visual."""
    creadas = 0
    for f in archivos:
        if not getattr(f, "content_type", "").startswith("image/") and not f.name.lower().endswith(
            (".jpg", ".jpeg", ".png", ".webp")
        ):
            continue
        img = ImagenEnfermedad.objects.create(enfermedad=enfermedad, imagen=f)
        try:
            img.firma = calcular_firma(img.imagen.path)
            img.save(update_fields=["firma"])
        except Exception:
            pass
        creadas += 1
    return creadas


def detalle(request, slug):
    """Ficha completa de una enfermedad: descripción, cómo afecta, galería y cómo combatir."""
    qs = Enfermedad.objects.select_related("cultivo").prefetch_related("imagenes")
    if not _es_tecnico(request.user):
        qs = qs.filter(activa=True, cultivo__activo=True)
    enfermedad = get_object_or_404(qs, slug=slug)
    return render(
        request,
        "enfermedades/detalle.html",
        {
            "e": enfermedad,
            "galeria": enfermedad.referencias_visuales(),
            "es_tecnico": _es_tecnico(request.user),
        },
    )


@editor
def gestion(request):
    """Listado técnico para agrónomos y administradores."""
    if request.method == "POST" and request.POST.get("accion") == "clave_gemini":
        if not request.user.es_admin:
            raise PermissionDenied
        gemini_form = ClaveGeminiForm(request.POST)
        if gemini_form.is_valid():
            cfg, _ = ConfiguracionIA.objects.get_or_create(pk=1)
            cfg.clave_gemini = gemini_form.cleaned_data["clave_gemini"].strip()
            cfg.save()
            messages.success(
                request,
                "Clave de Gemini guardada para análisis con internet."
                if cfg.clave_gemini
                else "Clave de Gemini eliminada; solo se usará el modelo local.",
            )
        return redirect("enfermedades:gestion")

    cultivo_slug = request.GET.get("cultivo", "").strip()
    gravedad = request.GET.get("gravedad", "").strip()
    texto = request.GET.get("q", "").strip()
    qs = Enfermedad.objects.select_related("cultivo").prefetch_related("imagenes")
    if cultivo_slug:
        qs = qs.filter(cultivo__slug=cultivo_slug)
    if gravedad in Enfermedad.Gravedad.values:
        qs = qs.filter(gravedad=gravedad)
    else:
        gravedad = ""
    # La búsqueda por texto se hace en el navegador, en tiempo real (gestion.html).
    lista_enf = list(qs)
    for item in lista_enf:
        item.n_fotos = len(item.referencias_visuales())
    return render(
        request,
        "enfermedades/gestion.html",
        {
            "enfermedades": lista_enf,
            "cultivos": Cultivo.objects.filter(activo=True).order_by("nombre"),
            "cultivo_elegido": cultivo_slug,
            "gravedad_elegida": gravedad,
            "gravedades": Enfermedad.Gravedad.choices,
            "texto": texto,
            "gemini_form": ClaveGeminiForm(),
            "gemini_activa": bool(ConfiguracionIA.clave_activa()),
        },
    )


@editor
def crear(request):
    form = EnfermedadForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        e = form.save()
        n = _guardar_galeria(e, request.FILES.getlist("galeria"))
        extra = f" con {n} foto{'s' if n != 1 else ''} de referencia" if n else ""
        messages.success(request, f"Enfermedad “{e.nombre}” registrada{extra}.")
        return redirect("enfermedades:detalle", slug=e.slug)
    return render(
        request,
        "enfermedades/form.html",
        {"form": form, "titulo": "Nueva enfermedad", "volver": "enfermedades:gestion"},
    )


@editor
def editar(request, pk):
    e = get_object_or_404(Enfermedad.objects.prefetch_related("imagenes"), pk=pk)
    form = EnfermedadForm(request.POST or None, request.FILES or None, instance=e)
    if request.method == "POST" and form.is_valid():
        e = form.save()
        n = _guardar_galeria(e, request.FILES.getlist("galeria"))
        extra = f" y {n} foto{'s' if n != 1 else ''} agregada{'s' if n != 1 else ''}" if n else ""
        messages.success(request, f"Cambios guardados en “{e.nombre}”{extra}.")
        return redirect("enfermedades:detalle", slug=e.slug)
    return render(
        request,
        "enfermedades/form.html",
        {
            "form": form,
            "e": e,
            "galeria": e.referencias_visuales(),
            "titulo": f"Editar: {e.nombre}",
            "volver": "enfermedades:gestion",
        },
    )


def _volver_gestion(request, ancla=""):
    """Vuelve a la gestión con los mismos filtros (y a la tarjeta tocada, si sigue)."""
    from urllib.parse import urlencode

    filtros = {k: request.POST.get(k, "").strip() for k in ("cultivo", "gravedad", "q")}
    filtros = {k: v for k, v in filtros.items() if v}
    url = reverse("enfermedades:gestion")
    if filtros:
        url += "?" + urlencode(filtros)
    return redirect(url + (f"#{ancla}" if ancla else ""))


@editor
@require_POST
def estado(request, pk):
    e = get_object_or_404(Enfermedad, pk=pk)
    e.activa = not e.activa
    e.save(update_fields=["activa"])
    estado = "vuelve a ser visible para los productores" if e.activa else "quedó oculta: los productores ya no la ven"
    messages.success(request, f"“{e.nombre}” {estado}.")
    return _volver_gestion(request, f"enf-{e.pk}")


@editor
@require_POST
def eliminar(request, pk):
    e = get_object_or_404(Enfermedad, pk=pk)
    nombre = e.nombre
    e.delete()
    messages.success(request, f"Enfermedad “{nombre}” eliminada.")
    return _volver_gestion(request)


def diagnosticar(request):
    """Permite subir una foto de la planta para analizar síntomas y comparar enfermedades (solo con sesión)."""
    if not request.user.is_authenticated:
        messages.info(request, "Inicia sesión para usar el detector de enfermedades con foto.")
        return redirect_to_login(request.get_full_path())

    inicial = {}
    cultivo_slug = request.GET.get("cultivo", "").strip()
    if cultivo_slug:
        c = Cultivo.objects.filter(slug=cultivo_slug, activo=True, version__gt=0).first()
        if c:
            inicial["cultivo"] = c.pk

    form = DiagnosticoForm(request.POST or None, request.FILES or None, initial=inicial)
    if request.method == "POST" and form.is_valid():
        analisis = form.save(commit=False)
        if request.user.is_authenticated:
            analisis.usuario = request.user
        res = analizar_imagen_planta(
            form.cleaned_data["foto"],
            cultivo=analisis.cultivo,
            parte=analisis.parte_afectada,
            nota=analisis.nota,
            usar_ia_internet=bool(form.cleaned_data.get("usar_ia_internet")),
        )
        candidatos = res["candidatos"]
        if candidatos:
            analisis.enfermedad_principal_id = candidatos[0]["id"]
            analisis.confianza_pct = candidatos[0]["porcentaje"]
        analisis.estado_salud = res["estado_salud"]
        analisis.resumen = res["resumen"]
        analisis.detalles_imagen = res["detalles"]
        analisis.resultados = candidatos
        analisis.save()

        modo_txt = (analisis.detalles_imagen or {}).get("modo", "")
        if form.cleaned_data.get("usar_ia_internet") and "Gemini" not in modo_txt:
            if not ConfiguracionIA.clave_activa():
                messages.warning(
                    request,
                    "No se usó Gemini porque aún no hay clave API configurada (Admin → Enfermedades → Gestionar). "
                    "El resultado mostrado se calculó con la red neuronal local CLIP.",
                )
            else:
                messages.warning(
                    request,
                    "No se pudo conectar con Gemini IA; el resultado se calculó con la red neuronal local CLIP.",
                )

        return redirect("enfermedades:resultado", pk=analisis.pk)

    historial = request.user.analisis_plantas.select_related("cultivo", "enfermedad_principal")[:6]
    return render(
        request,
        "enfermedades/diagnosticar.html",
        {
            "form": form,
            "historial": historial,
            "gemini_disponible": bool(ConfiguracionIA.clave_activa()),
        },
    )


@require_POST
def eliminar_analisis(request, pk):
    """Borra un análisis (y su foto). Solo su dueño o el personal técnico."""
    if not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path())
    analisis = get_object_or_404(AnalisisImagen, pk=pk)
    if not (_es_tecnico(request.user) or analisis.usuario_id == request.user.pk):
        raise PermissionDenied
    ruta_foto = analisis.foto.name
    analisis.delete()
    if ruta_foto:
        analisis.foto.storage.delete(ruta_foto)
    messages.success(request, "Análisis borrado.")
    return redirect("enfermedades:diagnosticar")


def resultado_analisis(request, pk):
    """Muestra el resultado porcentual, rasgos detectados y cómo combatir la enfermedad."""
    if not request.user.is_authenticated:
        messages.info(request, "Inicia sesión para ver el resultado del análisis.")
        return redirect_to_login(request.get_full_path())

    analisis = get_object_or_404(
        AnalisisImagen.objects.select_related("cultivo", "enfermedad_principal__cultivo"), pk=pk
    )
    autorizado = _es_tecnico(request.user) or analisis.usuario_id == request.user.pk
    if not autorizado:
        raise PermissionDenied

    ids_cand = [c["id"] for c in analisis.resultados]
    por_id = {e.pk: e for e in Enfermedad.objects.filter(pk__in=ids_cand).select_related("cultivo")}
    comparacion = []
    for item in analisis.resultados:
        obj = por_id.get(item["id"])
        comparacion.append({**item, "obj": obj})

    return render(
        request,
        "enfermedades/resultado.html",
        {
            "a": analisis,
            "principal": analisis.enfermedad_principal,
            "comparacion": comparacion,
            "detalles": analisis.detalles_imagen or {},
        },
    )
