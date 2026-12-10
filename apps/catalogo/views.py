from django.contrib import messages
from functools import wraps

from django.db import transaction
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.alertas.servicios import notificar_devolucion, notificar_observacion, notificar_plan_nuevo
from apps.cuentas.permisos import requiere_permiso, rol_requerido

from .forms import (
    ActividadForm,
    CultivoForm,
    EtapaForm,
    EtapaPasoForm,
    EtapasNuevasFormSet,
    RevisionForm,
    VariedadForm,
)
from .models import Actividad, Cultivo, Etapa, Variedad

editor = rol_requerido("agronomo", permiso="cultivos")


def solo_agronomo(vista):
    """Cambiar el contenido es tarea del agrónomo: el administrador solo lo revisa,
    lo aprueba y le envía observaciones."""

    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if request.user.es_admin:
            messages.info(request, "El administrador no modifica el contenido: envíe una observación al agrónomo.")
            pk = kwargs.get("pk")
            return redirect("agronomo:cultivo", pk=pk) if pk else redirect("agronomo:cultivos")
        return vista(request, *args, **kwargs)

    return editor(envoltura)


# --- Página pública -----------------------------------------------------------


def _etapas_calendario(cultivo):
    """Etapas del plan publicado con el día en que empiezan y terminan (relativo a la siembra)."""
    etapas = []
    for etapa in cultivo.plan_publicado.get("etapas", []):
        dias = [a["dia"] for a in etapa["actividades"]]
        if not dias:
            continue
        fin = max(a["dia"] + (a.get("ventana") or 0) for a in etapa["actividades"])
        etapas.append({"nombre": etapa["nombre"], "desde": min(dias), "hasta": fin})
    return etapas


def inicio_publico(request):
    from apps.mercado.models import Oferta, Pedido
    from apps.sitio.clima import clima_actual

    cultivos = list(Cultivo.objects.filter(activo=True, version__gt=0))
    return render(
        request,
        "publico/inicio.html",
        {
            "cultivos": cultivos,
            "calendarios": {
                c.slug: {"nombre": c.nombre, "inicio": c.get_tipo_inicio_display(), "etapas": _etapas_calendario(c)}
                for c in cultivos
            },
            # La portada solo informa del mercado (sin productos): cuántas publicaciones hay
            "n_ofertas": Oferta.objects.visibles().count(),
            "n_pedidos": Pedido.objects.visibles().count(),
            "clima": clima_actual(),
        },
    )


def ficha_cultivo(request, slug):
    cultivo = get_object_or_404(Cultivo, slug=slug, activo=True)
    if not cultivo.esta_publicado:
        raise Http404
    return render(
        request,
        "publico/ficha.html",
        {
            "cultivo": cultivo,
            "plan": cultivo.plan_publicado,
            "variedades": cultivo.variedades.all(),
            "enfermedades": cultivo.enfermedades.filter(activa=True),
        },
    )


def aviso_legal(request):
    return render(request, "publico/aviso_legal.html")


# --- Editor de contenido (agrónomos; el admin también puede) -----------------


@editor
def cultivos(request):
    lista = list(
        Cultivo.objects.annotate(
            n_etapas=Count("etapas", distinct=True),
            n_actividades=Count("etapas__actividades", distinct=True),
            n_ciclos=Count("ciclos", filter=Q(ciclos__estado="activo"), distinct=True),
        )
    )
    cuenta = {e: sum(1 for c in lista if c.estado == e) for e in Cultivo.Estado.values}
    return render(request, "agronomo/cultivos.html", {"cultivos": lista, "cuenta": cuenta})


@solo_agronomo
def cultivo_nuevo(request):
    """Cultivo nuevo en una sola pantalla: nombre, nombre científico y sus etapas (1, 2, 3…)."""
    form = CultivoForm(request.POST or None, request.FILES or None)
    etapas = EtapasNuevasFormSet(
        request.POST or None, request.FILES or None, queryset=Etapa.objects.none(), prefix="etapas"
    )
    if request.method == "POST" and form.is_valid() and etapas.is_valid():
        with transaction.atomic():
            c = form.save()
            orden = 0
            for f in etapas.forms:
                if not f.has_changed():  # tarjeta quitada o dejada vacía
                    continue
                e = f.save(commit=False)
                e.cultivo = c
                orden += 1
                e.orden = orden
                e.save()
        messages.success(
            request,
            f"Cultivo {c} creado con {orden} etapa{'s' if orden != 1 else ''}. Ahora puede agregar las actividades de "
            "cada etapa.",
        )
        return redirect("agronomo:cultivo", pk=c.pk)
    return render(request, "agronomo/cultivo_nuevo.html", {"form": form, "etapas": etapas})


@editor
def cultivo_detalle(request, pk):
    return pagina_cultivo(request, get_object_or_404(Cultivo, pk=pk))


def calcular_duraciones(etapas):
    """Prepara en cada etapa su cantidad de actividades y en qué días ocurren (primer y último día),
    y devuelve cuántos días dura el cultivo: la suma de las duraciones cargadas si todas las
    etapas la tienen; si no, desde la primera hasta la última actividad (las etapas se superponen)."""
    todos = []
    for e in etapas:
        dias = [a.dia_relativo for a in e.actividades.all()]
        e.n_act = len(dias)
        e.dia_ini, e.dia_fin = (min(dias), max(dias)) if dias else (None, None)
        todos += dias
    if etapas and all(e.duracion_dias for e in etapas):
        return sum(e.duracion_dias for e in etapas), False
    if todos:
        return max(todos) - min(todos) + 1, True
    return 0, False


def pagina_cultivo(request, cultivo, form_var=None):
    etapas = list(cultivo.etapas.prefetch_related("actividades"))
    dias_total, por_actividades = calcular_duraciones(etapas)
    contexto = {
        "cultivo": cultivo,
        "etapas": etapas,
        "n_actividades": sum(e.n_act for e in etapas),
        "dias_total": dias_total,
        "por_actividades": por_actividades,
        "variedades": cultivo.variedades.all(),
        "form_var": form_var or VariedadForm(),
    }
    return render(request, "agronomo/cultivo.html", contexto)


@solo_agronomo
def cultivo_editar(request, pk):
    cultivo = get_object_or_404(Cultivo, pk=pk)
    form = CultivoForm(request.POST or None, request.FILES or None, instance=cultivo)
    if request.method == "POST" and form.is_valid():
        form.save()
        cultivo.marcar_editado()
        messages.success(request, "Datos del cultivo guardados.")
        return redirect("agronomo:cultivo", pk=pk)
    return render(request, "agronomo/cultivo_form.html", {"form": form, "cultivo": cultivo})


def cultivo_url(cultivo):
    return reverse("agronomo:cultivo", args=[cultivo.pk])


@solo_agronomo
def etapa_form(request, pk, etapa_id=None):
    cultivo = get_object_or_404(Cultivo, pk=pk)
    etapa = get_object_or_404(Etapa, pk=etapa_id, cultivo=cultivo) if etapa_id else None
    inicial = {"orden": (cultivo.etapas.count() + 1)} if not etapa else None
    form = EtapaForm(request.POST or None, request.FILES or None, instance=etapa, initial=inicial)
    if request.method == "POST" and form.is_valid():
        e = form.save(commit=False)
        e.cultivo = cultivo
        e.save()
        cultivo.marcar_editado()
        messages.success(request, "Etapa guardada.")
        return redirect("agronomo:cultivo", pk=pk)
    titulo = f"{'Editar' if etapa else 'Nueva'} etapa – {cultivo}"
    return render(request, "form.html", {"form": form, "titulo": titulo, "volver_url": cultivo_url(cultivo)})


@solo_agronomo
def etapas(request, pk):
    """Constructor de etapas: se agregan una por una (nombre, información e imagen) hasta terminar.

    POST "accion": "otra" guarda y deja la tarjeta lista para la siguiente; "terminar" guarda y
    vuelve a la ficha del cultivo; "subir"/"bajar" cambian el orden de una etapa.
    """
    cultivo = get_object_or_404(Cultivo, pk=pk)
    lista = list(cultivo.etapas.annotate(n_actividades=Count("actividades")).order_by("orden", "id"))
    accion = request.POST.get("accion", "")

    if request.method == "POST" and accion in ("subir", "bajar"):
        e = get_object_or_404(Etapa, pk=request.POST.get("etapa"), cultivo=cultivo)
        i = next(n for n, x in enumerate(lista) if x.pk == e.pk)
        j = i - 1 if accion == "subir" else i + 1
        if 0 <= j < len(lista):
            lista[i], lista[j] = lista[j], lista[i]
            for n, x in enumerate(lista, start=1):
                if x.orden != n:
                    Etapa.objects.filter(pk=x.pk).update(orden=n)
            cultivo.marcar_editado()
        return redirect(reverse("agronomo:etapas", args=[pk]) + f"#etapa-{e.pk}")

    editando = None
    editar_id = request.POST.get("editar") or request.GET.get("editar")
    if editar_id:
        editando = get_object_or_404(Etapa, pk=editar_id, cultivo=cultivo)
    form = EtapaPasoForm(request.POST or None, request.FILES or None, instance=editando)
    if request.method == "POST" and form.is_valid():
        e = form.save(commit=False)
        e.cultivo = cultivo
        if not editando:
            e.orden = max((x.orden for x in lista), default=0) + 1
        e.save()
        cultivo.marcar_editado()
        if accion == "terminar":
            messages.success(
                request, f"Etapa «{e.nombre}» guardada. El cultivo tiene {cultivo.etapas.count()} etapas."
            )
            return redirect("agronomo:cultivo", pk=pk)
        if editando:
            messages.success(request, f"Etapa «{e.nombre}» actualizada.")
        else:
            messages.success(request, f"Etapa {e.orden} «{e.nombre}» guardada. Agregue la siguiente.")
        return redirect(reverse("agronomo:etapas", args=[pk]) + "#nueva-etapa")

    siguiente = editando.orden if editando else len(lista) + 1
    return render(
        request,
        "agronomo/etapas.html",
        {"cultivo": cultivo, "etapas": lista, "form": form, "editando": editando, "siguiente": siguiente},
    )


@editor
def etapa_ver(request, pk, etapa_id):
    """Una etapa: su imagen, la información importante y sus actividades."""
    cultivo = get_object_or_404(Cultivo, pk=pk)
    etapa = get_object_or_404(Etapa.objects.prefetch_related("actividades"), pk=etapa_id, cultivo=cultivo)
    todas = list(cultivo.etapas.order_by("orden", "id"))
    i = next(n for n, e in enumerate(todas) if e.pk == etapa.pk)
    return render(
        request,
        "agronomo/etapa_ver.html",
        {
            "cultivo": cultivo,
            "etapa": etapa,
            "numero": i + 1,
            "total": len(todas),
            "anterior": todas[i - 1] if i > 0 else None,
            "siguiente": todas[i + 1] if i + 1 < len(todas) else None,
        },
    )


@solo_agronomo
def etapa_editar(request, pk, etapa_id):
    """Editar solo una etapa (nombre, información e imagen)."""
    cultivo = get_object_or_404(Cultivo, pk=pk)
    etapa = get_object_or_404(Etapa, pk=etapa_id, cultivo=cultivo)
    form = EtapaPasoForm(request.POST or None, request.FILES or None, instance=etapa)
    if request.method == "POST" and form.is_valid():
        form.save()
        cultivo.marcar_editado()
        messages.success(request, f"Etapa «{etapa.nombre}» guardada.")
        return redirect("agronomo:etapa_ver", pk=pk, etapa_id=etapa.pk)
    return render(request, "agronomo/etapa_editar.html", {"cultivo": cultivo, "etapa": etapa, "form": form})


@solo_agronomo
def actividad_form(request, pk, actividad_id=None):
    cultivo = get_object_or_404(Cultivo, pk=pk)
    actividad = get_object_or_404(Actividad, pk=actividad_id, etapa__cultivo=cultivo) if actividad_id else None
    inicial = None
    if not actividad and request.GET.get("etapa"):
        inicial = {"etapa": request.GET["etapa"]}
    form = ActividadForm(
        request.POST or None, request.FILES or None, instance=actividad, initial=inicial, cultivo=cultivo
    )
    if request.method == "POST" and form.is_valid():
        a = form.save()
        cultivo.marcar_editado()
        messages.success(request, "Actividad guardada.")
        return redirect("agronomo:etapa_ver", pk=pk, etapa_id=a.etapa_id)
    titulo = f"{'Editar' if actividad else 'Nueva'} actividad – {cultivo}"
    # "Volver" y "Cancelar" llevan a la etapa de la que se vino.
    etapa_id = actividad.etapa_id if actividad else request.GET.get("etapa", "")
    volver_url = cultivo_url(cultivo)
    if str(etapa_id).isdigit() and cultivo.etapas.filter(pk=etapa_id).exists():
        volver_url = reverse("agronomo:etapa_ver", args=[cultivo.pk, int(etapa_id)])
    return render(request, "form.html", {"form": form, "titulo": titulo, "volver_url": volver_url})


@solo_agronomo
@require_POST
def eliminar(request, pk, tipo, obj_id):
    cultivo = get_object_or_404(Cultivo, pk=pk)
    modelos = {
        "etapa": (Etapa, {"cultivo": cultivo}),
        "actividad": (Actividad, {"etapa__cultivo": cultivo}),
        "variedad": (Variedad, {"cultivo": cultivo}),
    }
    if tipo not in modelos:
        raise Http404
    modelo, filtro = modelos[tipo]
    get_object_or_404(modelo, pk=obj_id, **filtro).delete()
    if tipo != "variedad":
        cultivo.marcar_editado()
    messages.success(request, "Eliminado.")
    # Desde el constructor de etapas se vuelve a él.
    volver = request.POST.get("volver", "")
    if volver == "etapas":
        return redirect("agronomo:etapas", pk=pk)
    if volver.startswith("etapa-") and volver[6:].isdigit() and cultivo.etapas.filter(pk=volver[6:]).exists():
        return redirect("agronomo:etapa_ver", pk=pk, etapa_id=int(volver[6:]))
    return redirect("agronomo:cultivo", pk=pk)


@solo_agronomo
def variedad_nueva(request, pk):
    cultivo = get_object_or_404(Cultivo, pk=pk)
    if request.method != "POST":  # p. ej. al recargar tras un error: volver a la ficha
        return redirect("agronomo:cultivo", pk=pk)
    form = VariedadForm(request.POST)
    if form.is_valid():
        v = form.save(commit=False)
        v.cultivo = cultivo
        if Variedad.objects.filter(cultivo=cultivo, nombre__iexact=v.nombre).exists():
            form.add_error("nombre", f"La variedad «{v.nombre}» ya existe en este cultivo.")
        else:
            v.save()
            messages.success(request, "Variedad agregada.")
            return redirect("agronomo:cultivo", pk=pk)
    # Se vuelve a mostrar la página con el error junto al campo (antes se perdía).
    return pagina_cultivo(request, cultivo, form_var=form)


@solo_agronomo
@require_POST
def enviar_revision(request, pk):
    cultivo = get_object_or_404(Cultivo, pk=pk)
    if not cultivo.etapas.filter(actividades__isnull=False).exists():
        messages.error(request, "Agregue al menos una etapa con actividades antes de enviar.")
        return redirect("agronomo:cultivo", pk=pk)
    cultivo.estado = Cultivo.Estado.REVISION
    cultivo.enviado_por = request.user
    cultivo.enviado_en = timezone.now()
    cultivo.save(update_fields=["estado", "enviado_por", "enviado_en"])
    messages.success(request, "Enviado al administrador para su revisión.")
    return redirect("agronomo:cultivo", pk=pk)


# --- Revisión del administrador ----------------------------------------------


@requiere_permiso("revision")
def revision(request):
    pendientes = Cultivo.objects.filter(estado=Cultivo.Estado.REVISION).select_related("enviado_por")
    return render(request, "panel/revision.html", {"pendientes": pendientes})


@requiere_permiso("revision")
@require_POST
def observar(request, pk):
    """El administrador deja una observación (del cultivo o de una etapa) para el agrónomo."""
    cultivo = get_object_or_404(Cultivo, pk=pk)
    volver = redirect("agronomo:cultivo", pk=pk)
    texto = request.POST.get("comentario", "").strip()[:1000]
    if not texto:
        messages.error(request, "Escriba la observación antes de enviarla.")
        return volver
    etapa_id = request.POST.get("etapa", "")
    etapa = cultivo.etapas.filter(pk=etapa_id).first() if etapa_id.isdigit() else None
    if etapa:
        texto = f"Etapa «{etapa.nombre}»: {texto}"
    previo = cultivo.comentario_revision.strip()
    cultivo.comentario_revision = f"{previo}\n{texto}" if previo else texto
    campos = ["comentario_revision"]
    if cultivo.estado == Cultivo.Estado.REVISION:
        # Con una corrección pendiente, el contenido vuelve al agrónomo.
        cultivo.estado = Cultivo.Estado.BORRADOR
        campos.append("estado")
    cultivo.save(update_fields=campos)
    n = notificar_observacion(cultivo, texto)
    messages.success(request, f"Observación enviada. Se avisó a {n} agrónomo{'s' if n != 1 else ''}.")
    return volver


@requiere_permiso("revision")
def revisar(request, pk):
    cultivo = get_object_or_404(Cultivo, pk=pk)
    en_revision = cultivo.estado == Cultivo.Estado.REVISION
    if request.method == "POST" and not en_revision:
        # Solo se publica o devuelve lo que el agrónomo envió (evita publicar un borrador por su URL).
        messages.error(request, f"{cultivo} no está en revisión: el agrónomo debe enviarlo primero.")
        return redirect("panel:revision")
    form = RevisionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        if request.POST.get("accion") == "publicar":
            cultivo.publicar()
            n = notificar_plan_nuevo(cultivo)
            messages.success(
                request,
                f"{cultivo} publicado (versión {cultivo.version}). Se avisó a {n} productor{'es' if n != 1 else ''} "
                "con cultivos en curso.",
            )
        else:
            cultivo.estado = Cultivo.Estado.BORRADOR
            cultivo.comentario_revision = form.cleaned_data["comentario"]
            cultivo.save(update_fields=["estado", "comentario_revision"])
            n = notificar_devolucion(cultivo)
            messages.success(
                request,
                f"{cultivo} devuelto al agrónomo. Se avisó a {n} agrónomo{'s' if n != 1 else ''}.",
            )
        return redirect("panel:revision")
    plan = cultivo.generar_plan()
    actividades = [a for e in plan["etapas"] for a in e["actividades"]]
    dias = [a["dia"] for a in actividades]
    return render(
        request,
        "panel/revisar.html",
        {
            "cultivo": cultivo,
            "plan": plan,
            "form": form,
            "en_revision": en_revision,
            "n_actividades": len(actividades),
            "dias_total": (max(dias) - min(min(dias), 0)) if dias else 0,
        },
    )
