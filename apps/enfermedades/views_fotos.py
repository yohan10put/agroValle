"""Fotos de una enfermedad: editar la nota o el archivo, eliminar, elegir portada y subir varias."""
from pathlib import Path

from django.contrib import messages
from django.core.files.base import ContentFile
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify
from django.views.decorators.http import require_POST
from PIL import Image, ImageOps

from .firmas import calcular_firma, invalidar_cache_ruta
from .forms import FotoReferenciaForm
from .models import EXTENSIONES_IMG, Enfermedad, ImagenEnfermedad
from .views import _guardar_galeria, editor


def _resolver_foto(enfermedad, origen, ref):
    """Localiza de forma segura una foto de la enfermedad (principal, galería o carpeta)."""
    for item in enfermedad.referencias_visuales():
        if item["origen"] == origen and item["ref"] == ref:
            return item
    if origen == "carpeta" and ref:
        carpeta = enfermedad.carpeta_static().resolve()
        candidato = (carpeta / Path(ref).name).resolve()
        if candidato.parent == carpeta and candidato.is_file() and candidato.suffix.lower() in EXTENSIONES_IMG:
            return {
                "origen": "carpeta",
                "ref": candidato.name,
                "etiqueta": candidato.stem,
                "ruta": str(candidato),
                "url": "",
                "obj": None,
            }
    raise Http404("Foto no encontrada.")


def _guardar_webp_en_ruta(archivo, destino):
    archivo.seek(0)
    with Image.open(archivo) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((720, 480), Image.Resampling.LANCZOS)
        im.save(destino, "WEBP", quality=85)


def _guardar_foto_galeria(img, nueva_etq, nuevo_arch):
    """Foto subida a la galería: cambia la nota y, si se envió, el archivo."""
    img.descripcion = nueva_etq
    if nuevo_arch:
        if img.imagen:
            img.imagen.delete(save=False)
        img.imagen = nuevo_arch
    img.save()
    try:
        img.firma = calcular_firma(img.imagen.path)
        img.save(update_fields=["firma"])
    except Exception:
        pass


def _guardar_foto_principal(e, nuevo_arch):
    """Foto principal de la enfermedad: solo cambia si se envió un archivo nuevo."""
    if nuevo_arch:
        if e.imagen:
            e.imagen.delete(save=False)
        e.imagen = nuevo_arch
        e.save(update_fields=["imagen"])


def _destino_con_nombre_nuevo(ruta_actual, nueva_etq, etiqueta_actual, nuevo_arch):
    """En la carpeta, el nombre del archivo es la nota: si la nota cambia, se renombra (sin pisar otro)."""
    if not nueva_etq or nueva_etq == etiqueta_actual:
        return ruta_actual
    nuevo_stem = slugify(nueva_etq)[:60] or ruta_actual.stem
    ext = ".webp" if nuevo_arch else ruta_actual.suffix.lower()
    candidato = ruta_actual.parent / f"{nuevo_stem}{ext}"
    if candidato != ruta_actual and not candidato.exists():
        return candidato
    return ruta_actual


def _guardar_foto_archivo(origen, foto_info, nueva_etq, nuevo_arch):
    """Fotos que son archivos en disco (carpeta de la enfermedad o imagen base)."""
    ruta_actual = Path(foto_info["ruta"])
    invalidar_cache_ruta(str(ruta_actual))
    destino = ruta_actual
    if origen == "carpeta":
        destino = _destino_con_nombre_nuevo(ruta_actual, nueva_etq, foto_info["etiqueta"], nuevo_arch)
    if nuevo_arch and origen == "carpeta":
        destino = destino.with_suffix(".webp")
        _guardar_webp_en_ruta(nuevo_arch, destino)
        if destino != ruta_actual and ruta_actual.exists():
            ruta_actual.unlink()
    elif nuevo_arch:
        _guardar_webp_en_ruta(nuevo_arch, ruta_actual)
    elif destino != ruta_actual and ruta_actual.exists():
        ruta_actual.rename(destino)
    invalidar_cache_ruta(str(destino))


@editor
def editar_foto(request, pk):
    """Permite al admin/agrónomo editar la nota o reemplazar cualquier foto de la enfermedad."""
    e = get_object_or_404(Enfermedad.objects.prefetch_related("imagenes"), pk=pk)
    origen = request.POST.get("origen") or request.GET.get("origen") or ""
    ref = request.POST.get("ref") or request.GET.get("ref") or ""
    volver = request.POST.get("volver") or request.GET.get("volver") or "detalle"
    foto_info = _resolver_foto(e, origen, ref)

    form = FotoReferenciaForm(
        request.POST or None,
        request.FILES or None,
        initial={"etiqueta": foto_info["etiqueta"]},
    )
    if request.method == "POST" and form.is_valid():
        nueva_etq = (form.cleaned_data.get("etiqueta") or "").strip()
        nuevo_arch = form.cleaned_data.get("imagen")
        if origen == "galeria":
            _guardar_foto_galeria(foto_info["obj"], nueva_etq, nuevo_arch)
        elif origen == "principal":
            _guardar_foto_principal(e, nuevo_arch)
        elif origen in ("carpeta", "base"):
            _guardar_foto_archivo(origen, foto_info, nueva_etq, nuevo_arch)

        messages.success(request, "Foto actualizada correctamente.")
        if volver == "editar":
            return redirect("enfermedades:editar", pk=e.pk)
        return redirect("enfermedades:detalle", slug=e.slug)

    return render(
        request,
        "enfermedades/editar_foto.html",
        {"e": e, "foto": foto_info, "form": form, "volver": volver},
    )


@editor
@require_POST
def eliminar_foto(request, pk):
    """Elimina cualquier foto (subida o de la carpeta de la enfermedad)."""
    e = get_object_or_404(Enfermedad.objects.prefetch_related("imagenes"), pk=pk)
    origen = request.POST.get("origen", "")
    ref = request.POST.get("ref", "")
    volver = request.POST.get("volver", "detalle")
    foto_info = _resolver_foto(e, origen, ref)

    if origen == "principal":
        if e.imagen:
            e.imagen.delete(save=True)
    elif origen == "galeria":
        img = foto_info["obj"]
        if img.imagen:
            img.imagen.delete(save=False)
        img.delete()
    elif origen in ("carpeta", "base"):
        ruta = Path(foto_info["ruta"])
        invalidar_cache_ruta(str(ruta))
        if ruta.exists():
            ruta.unlink()

    messages.success(request, "Foto eliminada de la enfermedad.")
    if volver == "editar":
        return redirect("enfermedades:editar", pk=e.pk)
    return redirect("enfermedades:detalle", slug=e.slug)


@editor
@require_POST
def portada_foto(request, pk):
    """Establece una foto de la galería o carpeta como foto principal de la enfermedad."""
    e = get_object_or_404(Enfermedad.objects.prefetch_related("imagenes"), pk=pk)
    origen = request.POST.get("origen", "")
    ref = request.POST.get("ref", "")
    volver = request.POST.get("volver", "detalle")
    foto_info = _resolver_foto(e, origen, ref)

    if origen != "principal":
        ruta_src = Path(foto_info["ruta"])
        if ruta_src.exists():
            if e.imagen:
                try:
                    antigua = Path(e.imagen.path)
                    if antigua.exists():
                        ImagenEnfermedad.objects.create(
                            enfermedad=e,
                            imagen=ContentFile(antigua.read_bytes(), name=antigua.name),
                            descripcion="Portada anterior",
                        )
                except Exception:
                    pass
                e.imagen.delete(save=False)
            e.imagen.save(f"portada-{ruta_src.stem}{ruta_src.suffix}", ContentFile(ruta_src.read_bytes()), save=True)
            messages.success(request, "Foto establecida como portada principal.")

    if volver == "editar":
        return redirect("enfermedades:editar", pk=e.pk)
    return redirect("enfermedades:detalle", slug=e.slug)


@editor
@require_POST
def agregar_imagenes(request, pk):
    e = get_object_or_404(Enfermedad, pk=pk)
    n = _guardar_galeria(e, request.FILES.getlist("galeria"))
    if n:
        messages.success(request, f"Se agregaron {n} foto{'s' if n != 1 else ''} de referencia para comparar.")
    else:
        messages.info(request, "Seleccione una o más imágenes válidas.")
    return redirect("enfermedades:detalle", slug=e.slug)


@editor
@require_POST
def eliminar_imagen(request, img_id):
    img = get_object_or_404(ImagenEnfermedad.objects.select_related("enfermedad"), pk=img_id)
    e = img.enfermedad
    img.delete()
    messages.success(request, "Foto de referencia eliminada.")
    destino = request.POST.get("volver")
    if destino == "editar":
        return redirect("enfermedades:editar", pk=e.pk)
    return redirect("enfermedades:detalle", slug=e.slug)
