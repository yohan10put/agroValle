"""Motor de análisis y comparación visual de fotos de plantas.

Combina:
1. Red neuronal visual local CLIP ViT-B/32 (ONNX vía onnxruntime, 0 tokens):
   - Entiende el órgano de la planta (mazorca/hoja de maíz vs papa vs tomate) y el patrón de lesión.
   - Compara cada foto contra TODAS las imágenes reales de cada carpeta (consenso Top-3 + consenso de cultivo).
   - Se complementa con análisis de color/bordes (Pillow) y métricas sintomáticas.
2. IA Multimodal opcional con internet (Gemini Flash):
   - Se activa únicamente si el usuario marca "Usar análisis avanzado con internet" y hay clave configurada.
   - Envía a Gemini la foto del productor junto con las referencias visuales más cercanas encontradas por CLIP.
"""
import logging
import re
from collections import defaultdict

from .firmas import (
    _coseno,
    _firma_referencia,
    _guardar_cache_disco,
    _razones_comparacion,
    _similitud_cultivo_foto,
    _similitud_visual,
    calcular_firma,
    clip_disponible,
)
from .gemini import _analizar_con_gemini
from .models import ConfiguracionIA, Enfermedad

log = logging.getLogger(__name__)


_PALABRAS_VACIAS = ("para", "esta", "este", "tiene", "sobre")


def _enfermedades_a_comparar(cultivo):
    """Enfermedades visibles del cultivo elegido; si no hay ninguna, todas las visibles."""
    qs = Enfermedad.objects.visibles().prefetch_related("imagenes")
    if cultivo:
        qs = qs.filter(cultivo=cultivo)
    enfermedades = list(qs)
    if not enfermedades:
        enfermedades = list(Enfermedad.objects.visibles().prefetch_related("imagenes"))
    return enfermedades


def _comparar_con_referencias(firma_foto, e):
    """Compara la foto con las fotos de referencia de una enfermedad.

    Devuelve (sim_enf, mejor_sim, mejor_clip, mejor_ref, sims) con sims ordenadas de mayor a menor.
    """
    sims = []
    for ref in e.referencias_visuales():
        firma_ref = _firma_referencia(ref)
        if firma_ref is None:
            continue
        sim, sim_clip = _similitud_visual(firma_foto, firma_ref)
        sims.append((sim, sim_clip, ref))
    if not sims:
        return 0.35, 0.35, None, None, sims
    sims.sort(key=lambda x: x[0], reverse=True)
    mejor_sim, mejor_clip, mejor_ref = sims[0]
    top3 = [s for s, _, _ in sims[:3]]
    top3_media = sum(top3) / len(top3)
    sim_enf = 0.65 * mejor_sim + 0.35 * top3_media
    return sim_enf, mejor_sim, mejor_clip, mejor_ref, sims


def _puntajes_por_cultivo(evaluadas_brutas, por_cultivo_sims, firma_foto):
    """Consenso por cultivo, para cuando el productor no dijo qué cultivo es."""
    cultivo_scores = {}
    for *_, e in evaluadas_brutas:
        if e.cultivo_id in cultivo_scores:
            continue
        lista_c = sorted(por_cultivo_sims[e.cultivo_id], reverse=True)[:4]
        media_enf = sum(lista_c) / len(lista_c) if lista_c else 0.4
        sim_c_foto = _similitud_cultivo_foto(firma_foto, e.cultivo)
        cultivo_scores[e.cultivo_id] = (
            (0.75 * media_enf + 0.25 * sim_c_foto) if sim_c_foto is not None else media_enf
        )
    return cultivo_scores


def _vector_perfil(e):
    p = e.perfil_visual or {}
    return [
        float(p.get("oscuro", 0.2)),
        float(p.get("amarillo", 0.2)),
        float(p.get("blanco", 0.2)),
        float(p.get("oxido", 0.2)),
        float(p.get("textura", 0.5)),
    ]


def _ajuste_por_contexto(e, parte, nota_lower):
    """Sube o baja el puntaje según la parte de la planta y las palabras de la nota."""
    ajuste = 0.0
    if parte:
        if e.parte_afectada == parte:
            ajuste += 0.07
        elif e.parte_afectada == Enfermedad.Parte.GENERAL:
            ajuste += 0.02
        else:
            ajuste -= 0.07
    if nota_lower:
        texto_e = f"{e.nombre} {e.descripcion} {e.como_afecta}".lower()
        tokens = [t for t in re.findall(r"\w{4,}", nota_lower) if t not in _PALABRAS_VACIAS]
        coinc = sum(1 for t in tokens if t in texto_e)
        ajuste += min(0.10, coinc * 0.04)
    return ajuste


def _puntaje_final(sim_enf, e, firma_foto, cultivo_scores, usa_clip, parte, nota_lower):
    sim_base = sim_enf
    if e.cultivo_id in cultivo_scores:
        sim_base = 0.78 * sim_enf + 0.22 * cultivo_scores[e.cultivo_id]
    if not usa_clip:
        sim_base = 0.86 * sim_base + 0.14 * _coseno(firma_foto["vec_sintomas"], _vector_perfil(e))
    return max(0.0, min(1.0, sim_base + _ajuste_por_contexto(e, parte, nota_lower)))


def _porcentaje_candidato(idx, score, max_score):
    """Porcentaje que se muestra: el primero entre 12 y 96; los demás bajan según la distancia al primero."""
    if idx == 0:
        return round(max(12, min(96, score * 100)))
    brecha = max(0.0, max_score - score)
    return round(max(4, min(88, (score * 100) - brecha * 75)))


def _candidato_local(e, pct, mejor_ref, n_refs, razones):
    return {
        "id": e.pk,
        "slug": e.slug,
        "nombre": e.nombre,
        "cultivo": e.cultivo.nombre,
        "porcentaje": pct,
        "gravedad": e.get_gravedad_display(),
        "gravedad_clase": e.gravedad_clase,
        "ref_url": mejor_ref["url"] if mejor_ref else e.imagen_url,
        "ref_etiqueta": mejor_ref["etiqueta"] if mejor_ref else "Referencia",
        "ref_ruta": mejor_ref["ruta"] if mejor_ref else "",
        "n_refs": n_refs,
        "razones": razones,
    }


def _intentar_gemini(foto, enfermedades, candidatos_locales, cultivo, parte, nota):
    """Devuelve (resultado de Gemini o None, aviso para el modo si se usó la red local)."""
    if not ConfiguracionIA.clave_activa():
        return None, " (sin clave Gemini configurada, se usó red neuronal local)"
    try:
        ia = _analizar_con_gemini(
            foto, enfermedades, candidatos_locales=candidatos_locales, cultivo=cultivo, parte=parte, nota=nota
        )
        return ia, ""
    except Exception as exc:
        log.warning("Fallback a CLIP local tras fallo de Gemini: %s", exc)
        return None, " (sin conexión con Gemini, se usó red neuronal local)"


def _parece_no_planta(metricas, top_sim_img, top_sim_clip, max_score):
    if max_score < 0.36:
        return True
    if top_sim_clip is not None:
        return metricas["verde_pct"] < 12 and top_sim_img < 0.68 and top_sim_clip < 0.63
    sin_color = metricas["verde_pct"] == 0 and metricas["oscuro_pct"] == 0 and metricas["amarillo_pct"] == 0
    return (metricas["verde_pct"] < 12 and max_score < 0.62) or (sin_color and max_score < 0.85)


def _diagnostico_local(metricas, principal, max_score, total_imagenes_comparadas, nota_lower):
    """Estado de salud y resumen a partir de los colores de la foto y del mejor candidato."""
    dano_total = metricas["oscuro_pct"] + metricas["amarillo_pct"] + metricas["blanco_pct"] + metricas["oxido_pct"]
    if metricas["verde_pct"] >= 65 and dano_total <= 16 and not nota_lower:
        return "sana", (
            f"La parte central se ve mayormente verde y sana ({metricas['verde_pct']} % verde, {dano_total} % de "
            "señales de daño). "
            f"La referencia más cercana es {principal['nombre']} ({principal['porcentaje']} %)."
        )
    if max_score < 0.48:
        return "alerta", (
            f"Coincidencia visual baja ({principal['porcentaje']} %). La foto no se parece con claridad a las "
            f"{total_imagenes_comparadas} imágenes del catálogo; acerca la cámara a la hoja o fruto con buena luz, "
            f"o envía la foto directo a tu agrónomo."
        )
    return "enferma", (
        f"Al comparar tu foto contra {total_imagenes_comparadas} imágenes del catálogo, la mayor similitud "
        f"({principal['porcentaje']} %) es con {principal['nombre']} ({principal['cultivo']})."
    )


def analizar_imagen_planta(foto, cultivo=None, parte="", nota="", usar_ia_internet=False):
    """Analiza la foto con CLIP Vision ONNX local y opcionalmente Gemini con internet."""
    enfermedades = _enfermedades_a_comparar(cultivo)
    usa_clip = clip_disponible()
    firma_foto = calcular_firma(foto, incluir_clip=usa_clip)
    metricas = dict(firma_foto["metricas"])
    nota_lower = (nota or "").lower()

    total_imagenes_comparadas = 0
    por_cultivo_sims = defaultdict(list)
    evaluadas_brutas = []
    for e in enfermedades:
        sim_enf, mejor_sim, mejor_clip, mejor_ref, sims = _comparar_con_referencias(firma_foto, e)
        total_imagenes_comparadas += len(sims)
        if sims:
            por_cultivo_sims[e.cultivo_id].extend(s for s, _, _ in sims[:3])
        evaluadas_brutas.append((sim_enf, mejor_sim, mejor_clip, mejor_ref, len(sims), e))

    cultivo_scores = {}
    if not cultivo and usa_clip:
        cultivo_scores = _puntajes_por_cultivo(evaluadas_brutas, por_cultivo_sims, firma_foto)

    evaluadas = [
        (_puntaje_final(sim_enf, e, firma_foto, cultivo_scores, usa_clip, parte, nota_lower),
         mejor_sim, mejor_clip, mejor_ref, n_refs, e)
        for sim_enf, mejor_sim, mejor_clip, mejor_ref, n_refs, e in evaluadas_brutas
    ]
    evaluadas.sort(key=lambda x: x[0], reverse=True)
    _guardar_cache_disco()
    top = evaluadas[:3]
    metricas["total_comparadas"] = total_imagenes_comparadas

    max_score = top[0][0] if top else 0.0
    candidatos_locales = [
        _candidato_local(
            e,
            _porcentaje_candidato(idx, score, max_score),
            mejor_ref,
            n_refs,
            _razones_comparacion(e, firma_foto, sim_img, sim_clip, n_refs, parte, nota_lower),
        )
        for idx, (score, sim_img, sim_clip, mejor_ref, n_refs, e) in enumerate(top)
    ]

    # Si el usuario pidió IA con internet y hay clave, enviamos foto + top 3 referencias a Gemini
    aviso_fallback = ""
    if usar_ia_internet:
        ia, aviso_fallback = _intentar_gemini(foto, enfermedades, candidatos_locales, cultivo, parte, nota)
        if ia:
            metricas["modo"] = f"IA Multimodal (Gemini) + comparación con {total_imagenes_comparadas} fotos"
            return {
                "estado_salud": ia["estado_salud"],
                "resumen": ia["resumen"],
                "detalles": metricas,
                "candidatos": ia["candidatos"],
            }

    # Limpiar ref_ruta interna antes de guardar en JSONField
    candidatos = [{k: v for k, v in c.items() if k != "ref_ruta"} for c in candidatos_locales]

    motor = "Red neuronal local CLIP + " if usa_clip else "Comparador visual + "
    metricas["modo"] = f"{motor}{total_imagenes_comparadas} imágenes de referencia{aviso_fallback}"

    if not candidatos:
        return {
            "estado_salud": "alerta",
            "resumen": "No hay imágenes de enfermedades en el catálogo para comparar.",
            "detalles": metricas,
            "candidatos": [],
        }

    _, top_sim_img, top_sim_clip, _, _, _ = top[0]
    if _parece_no_planta(metricas, top_sim_img, top_sim_clip, max_score):
        return {
            "estado_salud": "no_planta",
            "resumen": (
                "La imagen no parece corresponder a una planta o cultivo agrícola "
                f"(sin tejido vegetal claro ni coincidencia suficiente con las {total_imagenes_comparadas} fotos del "
                "catálogo). "
                "Sube una foto cercana de la hoja, tallo, fruto o tubérculo con buena luz, o activa «Usar internet "
                "con Gemini IA» para mayor precisión."
            ),
            "detalles": metricas,
            "candidatos": [],
        }

    estado_salud, resumen = _diagnostico_local(
        metricas, candidatos[0], max_score, total_imagenes_comparadas, nota_lower
    )
    return {
        "estado_salud": estado_salud,
        "resumen": resumen,
        "detalles": metricas,
        "candidatos": candidatos,
    }
