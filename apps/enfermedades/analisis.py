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
import base64
import colorsys
import io
import json
import logging
import math
import os
import re
import threading
from collections import defaultdict
from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles import finders
from PIL import Image, ImageFilter, ImageOps

from .models import ConfiguracionIA, Enfermedad

log = logging.getLogger(__name__)

DIM = 96
HUE_BINS = 12
CLIP_MEAN = (0.48145466, 0.4578275, 0.40821073)
CLIP_STD = (0.26862954, 0.26130258, 0.27577711)

_CACHE_ESTATICAS = {}
_CACHE_DISCO_CARGADO = False
_CLIP_LOCK = threading.Lock()
_CLIP_SESSION = None
_CLIP_INPUT_NAME = None


def _ruta_modelo_clip():
    candidatos = [
        Path(settings.MEDIA_ROOT) / "modelos_ia" / "clip_vision.onnx",
        Path(settings.BASE_DIR) / "media" / "modelos_ia" / "clip_vision.onnx",
        Path(settings.BASE_DIR) / "modelos_ia" / "clip_vision.onnx",
    ]
    for ruta in candidatos:
        if ruta.is_file():
            return ruta
    return candidatos[0]


def _ruta_cache_disco():
    return Path(settings.MEDIA_ROOT) / ".firmas_enfermedades.json"


def _obtener_sesion_clip():
    """Carga perezosa de CLIP Vision ONNX (una sola vez por proceso)."""
    global _CLIP_SESSION, _CLIP_INPUT_NAME
    if _CLIP_SESSION is not None:
        return _CLIP_SESSION, _CLIP_INPUT_NAME
    ruta = _ruta_modelo_clip()
    if not ruta.is_file():
        return None, None
    with _CLIP_LOCK:
        if _CLIP_SESSION is not None:
            return _CLIP_SESSION, _CLIP_INPUT_NAME
        try:
            import onnxruntime as ort

            opts = ort.SessionOptions()
            opts.intra_op_num_threads = max(1, min(4, os.cpu_count() or 2))
            sesion = ort.InferenceSession(str(ruta), sess_options=opts, providers=["CPUExecutionProvider"])
            _CLIP_INPUT_NAME = sesion.get_inputs()[0].name
            _CLIP_SESSION = sesion
            return _CLIP_SESSION, _CLIP_INPUT_NAME
        except Exception as exc:
            log.warning("No se pudo inicializar CLIP ONNX: %s", exc)
            return None, None


def clip_disponible():
    return _obtener_sesion_clip()[0] is not None


def _embedding_clip_imagen(im_rgb):
    """Genera un vector L2-normalizado (512 dims) usando CLIP Vision ONNX."""
    sesion, input_name = _obtener_sesion_clip()
    if sesion is None:
        return None
    import numpy as np

    w, h = im_rgb.size
    if w <= 0 or h <= 0:
        return None
    escala = 224.0 / min(w, h)
    nw, nh = max(224, int(round(w * escala))), max(224, int(round(h * escala)))
    rec = im_rgb.resize((nw, nh), Image.Resampling.BICUBIC)
    left = (nw - 224) // 2
    top = (nh - 224) // 2
    rec = rec.crop((left, top, left + 224, top + 224))

    arr = np.asarray(rec, dtype=np.float32) / 255.0
    mean = np.array(CLIP_MEAN, dtype=np.float32)
    std = np.array(CLIP_STD, dtype=np.float32)
    arr = (arr - mean) / std
    arr = np.transpose(arr, (2, 0, 1))[None, :, :, :]  # (1, 3, 224, 224)

    salidas = sesion.run(None, {input_name: arr})
    vec = salidas[0][0].astype(np.float32)
    norm = float(np.linalg.norm(vec))
    if norm > 0:
        vec = vec / norm
    return [round(float(x), 4) for x in vec]


def _cargar_cache_disco():
    global _CACHE_DISCO_CARGADO
    if _CACHE_DISCO_CARGADO:
        return
    _CACHE_DISCO_CARGADO = True
    ruta = _ruta_cache_disco()
    if not ruta.exists():
        ruta = Path(settings.BASE_DIR) / "media" / ".firmas_enfermedades.json"
    if not ruta.exists():
        return
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        for k, v in datos.items():
            _CACHE_ESTATICAS[k] = v
    except Exception:
        pass


def _guardar_cache_disco():
    ruta = _ruta_cache_disco()
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(json.dumps(_CACHE_ESTATICAS), encoding="utf-8")
    except Exception:
        pass


def invalidar_cache_ruta(ruta_archivo=""):
    """Limpia la firma en caché cuando el admin edita o elimina una foto de carpeta."""
    _cargar_cache_disco()
    if ruta_archivo:
        prefijo = f"{ruta_archivo}|"
        for k in [k for k in _CACHE_ESTATICAS if k.startswith(prefijo)]:
            _CACHE_ESTATICAS.pop(k, None)
    else:
        _CACHE_ESTATICAS.clear()
    _guardar_cache_disco()


def _histograma_hsv_y_rasgos(im_rgb):
    """Calcula histograma de 28 bins (12x2 cromáticos + 4 neutros) y métricas sintomáticas."""
    pixeles = list(im_rgb.getdata())
    total = max(1, len(pixeles))
    hist = [0.0] * (HUE_BINS * 2 + 4)

    verde = amarillo = oscuro = blanco = oxido = 0
    for r, g, b in pixeles:
        h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
        if s < 0.16:
            if v < 0.25:
                hist[HUE_BINS * 2 + 0] += 1
            elif v < 0.55:
                hist[HUE_BINS * 2 + 1] += 1
            elif v < 0.78:
                hist[HUE_BINS * 2 + 2] += 1
            else:
                hist[HUE_BINS * 2 + 3] += 1
        else:
            hb = min(HUE_BINS - 1, int(h * HUE_BINS))
            vb = 1 if (v >= 0.45 and s >= 0.30) else 0
            hist[hb * 2 + vb] += 1

        if 0.20 <= h <= 0.46 and s >= 0.18 and v >= 0.18:
            verde += 1
        elif 0.10 <= h < 0.20 and s >= 0.22 and v >= 0.26:
            amarillo += 1
        elif v <= 0.26 or (0.03 <= h <= 0.13 and s >= 0.20 and 0.10 <= v <= 0.40):
            oscuro += 1
        elif s <= 0.17 and v >= 0.70:
            blanco += 1
        elif (h < 0.10 or h >= 0.94) and s >= 0.28 and 0.24 <= v <= 0.88:
            oxido += 1

    hist = [x / total for x in hist]
    sintomas = {
        "verde_pct": round(100 * verde / total),
        "oscuro_pct": round(100 * oscuro / total),
        "amarillo_pct": round(100 * amarillo / total),
        "blanco_pct": round(100 * blanco / total),
        "oxido_pct": round(100 * oxido / total),
    }
    return hist, sintomas


def _firma_bordes_4x4(im_rgb):
    """Vector de densidad de bordes/manchas en grilla 4x4 (16 celdas) + contraste global."""
    gris = im_rgb.resize((64, 64), Image.Resampling.BILINEAR).convert("L")
    bordes = gris.filter(ImageFilter.FIND_EDGES)
    px = list(bordes.getdata())
    grilla = []
    for gy in range(4):
        for gx in range(4):
            suma = 0.0
            for y in range(gy * 16, (gy + 1) * 16):
                fila = y * 64
                for x in range(gx * 16, (gx + 1) * 16):
                    suma += px[fila + x]
            grilla.append(round((suma / 256.0) / 255.0, 4))
    media = sum(grilla) / 16.0
    desv = math.sqrt(sum((v - media) ** 2 for v in grilla) / 16.0)
    contraste_pct = min(100, round((media * 2.2 + desv * 3.0) * 100))
    norm = math.sqrt(sum(v * v for v in grilla)) or 1.0
    return [round(v / norm, 4) for v in grilla], contraste_pct


def calcular_firma(archivo_o_ruta, incluir_clip=True):
    """Extrae la firma visual completa (CLIP neural + histograma HSV + textura)."""
    if hasattr(archivo_o_ruta, "seek"):
        archivo_o_ruta.seek(0)
    with Image.open(archivo_o_ruta) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        clip_vec = _embedding_clip_imagen(im) if incluir_clip else None
        completa = im.resize((DIM, DIM), Image.Resampling.BILINEAR)
        w, h = im.size
        mx, my = int(w * 0.14), int(h * 0.14)
        if w - 2 * mx >= 16 and h - 2 * my >= 16:
            centro = im.crop((mx, my, w - mx, h - my)).resize((DIM, DIM), Image.Resampling.BILINEAR)
        else:
            centro = completa
    if hasattr(archivo_o_ruta, "seek"):
        archivo_o_ruta.seek(0)

    hist_centro, sintomas = _histograma_hsv_y_rasgos(centro)
    hist_full, _ = _histograma_hsv_y_rasgos(completa)
    bordes, contraste_pct = _firma_bordes_4x4(centro)
    sintomas["contraste_pct"] = contraste_pct

    suma_s = max(5.0, sintomas["oscuro_pct"] + sintomas["amarillo_pct"] + sintomas["blanco_pct"] + sintomas["oxido_pct"])
    vec_sintomas = [
        round(min(1.0, sintomas["oscuro_pct"] / suma_s), 4),
        round(min(1.0, sintomas["amarillo_pct"] / suma_s), 4),
        round(min(1.0, sintomas["blanco_pct"] / suma_s), 4),
        round(min(1.0, sintomas["oxido_pct"] / suma_s), 4),
        round(contraste_pct / 100.0, 4),
    ]
    firma = {
        "hist_centro": [round(x, 5) for x in hist_centro],
        "hist_full": [round(x, 5) for x in hist_full],
        "bordes": bordes,
        "vec_sintomas": vec_sintomas,
        "metricas": sintomas,
    }
    if clip_vec is not None:
        firma["clip"] = clip_vec
    return firma


def _bhattacharyya(h1, h2):
    if not h1 or not h2 or len(h1) != len(h2):
        return 0.0
    return sum(math.sqrt(max(0.0, a) * max(0.0, b)) for a, b in zip(h1, h2))


def _coseno(v1, v2):
    if not v1 or not v2 or len(v1) != len(v2):
        return 0.0
    num = sum(a * b for a, b in zip(v1, v2))
    d1 = math.sqrt(sum(a * a for a in v1))
    d2 = math.sqrt(sum(b * b for b in v2))
    return (num / (d1 * d2)) if d1 and d2 else 0.0


def _firma_referencia(ref):
    """Obtiene o calcula (con caché en memoria y disco) la firma visual + CLIP de una referencia."""
    necesita_clip = clip_disponible()
    obj = ref.get("obj")
    if obj is not None and isinstance(obj.firma, dict) and "hist_centro" in obj.firma:
        if not necesita_clip or "clip" in obj.firma:
            return obj.firma

    ruta = ref.get("ruta", "")
    if not ruta or not os.path.exists(ruta):
        return None
    _cargar_cache_disco()
    mtime = os.path.getmtime(ruta)
    clave = f"{ruta}|{mtime}"
    en_cache = _CACHE_ESTATICAS.get(clave)
    if en_cache and (not necesita_clip or "clip" in en_cache):
        return en_cache

    firma = calcular_firma(ruta, incluir_clip=necesita_clip)
    if obj is not None:
        obj.firma = firma
        obj.save(update_fields=["firma"])
    else:
        _CACHE_ESTATICAS[clave] = firma
    return firma


def _similitud_color_textura(firma_foto, firma_ref):
    s_centro = _bhattacharyya(firma_foto["hist_centro"], firma_ref["hist_centro"])
    s_full = _bhattacharyya(firma_foto["hist_full"], firma_ref["hist_full"])
    s_bordes = _coseno(firma_foto["bordes"], firma_ref["bordes"])
    s_sint = _coseno(firma_foto["vec_sintomas"], firma_ref["vec_sintomas"])
    return 0.48 * s_centro + 0.22 * s_full + 0.16 * s_bordes + 0.14 * s_sint


def _similitud_visual(firma_foto, firma_ref):
    """Similitud compuesta 0..1; si CLIP está activo domina la semántica visual."""
    s_ct = _similitud_color_textura(firma_foto, firma_ref)
    emb1 = firma_foto.get("clip")
    emb2 = firma_ref.get("clip")
    if emb1 and emb2:
        # Coseno CLIP para imágenes suele moverse en 0.45..0.98; reescalado suave a 0..1
        cos_clip = max(0.0, min(1.0, _coseno(emb1, emb2)))
        s_clip = max(0.0, min(1.0, (cos_clip - 0.35) / 0.60))
        return 0.82 * s_clip + 0.18 * s_ct, s_clip
    return s_ct, None


def _similitud_cultivo_foto(firma_foto, cultivo):
    """Compara la foto contra la imagen oficial del cultivo si existe y CLIP está activo."""
    emb1 = firma_foto.get("clip")
    if not emb1 or not cultivo:
        return None
    ruta = ""
    if cultivo.imagen:
        try:
            ruta = cultivo.imagen.path
        except Exception:
            ruta = ""
    if not ruta and cultivo.slug:
        ruta = finders.find(f"img/cultivos/fotos/{cultivo.slug}.webp") or ""
    if not ruta or not os.path.exists(ruta):
        return None
    firma_c = _firma_referencia({"ruta": ruta, "obj": None})
    if not firma_c or not firma_c.get("clip"):
        return None
    cos_clip = max(0.0, min(1.0, _coseno(emb1, firma_c["clip"])))
    return max(0.0, min(1.0, (cos_clip - 0.35) / 0.60))


def _razones_comparacion(e, firma_foto, sim_img, sim_clip, n_refs, parte, nota_lower):
    m = firma_foto["metricas"]
    if sim_clip is not None:
        razones = [
            f"Similitud neuronal CLIP de {round(sim_clip * 100)} % frente a {n_refs} foto{'s' if n_refs != 1 else ''} de {e.cultivo.nombre}"
        ]
    else:
        razones = [
            f"Similitud visual de {round(sim_img * 100)} % frente a {n_refs} imagen{'es' if n_refs != 1 else ''} de referencia"
        ]
    p = e.perfil_visual or {}
    if m["oscuro_pct"] >= 10 and p.get("oscuro", 0) >= 0.45:
        razones.append(f"Manchas oscuras o necrosis ({m['oscuro_pct']} % en el centro)")
    if m["amarillo_pct"] >= 8 and p.get("amarillo", 0) >= 0.45:
        razones.append(f"Amarillamiento o halos cloróticos ({m['amarillo_pct']} %)")
    if m["blanco_pct"] >= 10 and p.get("blanco", 0) >= 0.45:
        razones.append(f"Polvo blanco o micelio claro ({m['blanco_pct']} %)")
    if m["oxido_pct"] >= 8 and p.get("oxido", 0) >= 0.45:
        razones.append(f"Tonos óxido o anaranjados ({m['oxido_pct']} %)")
    if parte and e.parte_afectada == parte:
        razones.append(f"Parte afectada coincide ({e.get_parte_afectada_display().lower()})")
    if nota_lower:
        tokens = [t for t in re.findall(r"\w{4,}", nota_lower) if t not in ("para", "esta", "este", "tiene", "sobre")]
        texto_e = f"{e.nombre} {e.descripcion} {e.como_afecta}".lower()
        if any(t in texto_e for t in tokens):
            razones.append("Coincide con los síntomas descritos en tu nota")
    return razones


def _codificar_jpeg_b64(archivo_o_ruta, max_px=900):
    if hasattr(archivo_o_ruta, "seek"):
        archivo_o_ruta.seek(0)
    with Image.open(archivo_o_ruta) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((max_px, max_px))
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=84)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    if hasattr(archivo_o_ruta, "seek"):
        archivo_o_ruta.seek(0)
    return b64


def _analizar_con_gemini(foto, enfermedades, candidatos_locales=(), cultivo=None, parte="", nota=""):
    """Usa Gemini Multimodal enviando la foto del productor + mejores referencias locales."""
    api_key = ConfiguracionIA.clave_activa()
    if not api_key:
        return None
    import requests

    partes = []
    catalogo_txt = "\n".join(
        f"- id={e.pk} | cultivo={e.cultivo.nombre} | nombre={e.nombre} | tipo={e.get_tipo_display()} | "
        f"parte={e.get_parte_afectada_display()} | sintomas={e.descripcion[:220]}"
        for e in enfermedades
    )
    prompt = (
        "Eres un fitopatólogo agrónomo experto en los valles de Bolivia. "
        "La PRIMERA imagen es la foto subida por el productor. "
        "Las siguientes imágenes (si las hay) son referencias visuales candidatas del catálogo para ayudarte a comparar.\n\n"
        f"Catálogo completo disponible:\n{catalogo_txt}\n\n"
        f"Contexto del productor: cultivo={cultivo.nombre if cultivo else 'no especificado (identifícalo primero en la foto!)'}, "
        f"parte={parte or 'no especificada'}, nota='{nota or 'ninguna'}'.\n\n"
        "Identifica primero si la primera foto muestra una planta, hoja, tallo, fruto, raíz o cultivo agrícola. "
        "Si NO es una planta o cultivo (por ejemplo una persona, rostro, objeto, paisaje sin cultivo, pared, texto o animal) o es irreconocible, "
        'responde estado_salud="no_planta", "candidatos":[] y explica claramente en "resumen" qué ves y pide subir una foto enfocada en la planta. '
        "Si sí es una planta/cultivo, identifica primero qué cultivo es y luego qué enfermedad o problema muestra. "
        "Responde SOLO un JSON válido con esta estructura:\n"
        '{"estado_salud":"sana|alerta|enferma|no_planta","resumen":"explicación clara en español de lo que ves en la foto",'
        '"candidatos":[{"id":1,"porcentaje":87,"razon":"qué rasgo visual de la foto coincide"}]}'
    )
    partes.append({"text": prompt})
    partes.append({"inline_data": {"mime_type": "image/jpeg", "data": _codificar_jpeg_b64(foto, 1024)}})

    for cand in candidatos_locales[:3]:
        ruta_ref = cand.get("ref_ruta")
        if ruta_ref and os.path.exists(ruta_ref):
            try:
                partes.append({"text": f"Referencia de comparación id={cand['id']}: {cand['nombre']} ({cand['cultivo']})"})
                partes.append({"inline_data": {"mime_type": "image/jpeg", "data": _codificar_jpeg_b64(ruta_ref, 512)}})
            except Exception:
                pass

    modelos = ("gemini-3.5-flash-lite", "gemini-flash-lite-latest", "gemini-3.8-flash")
    resp = None
    ultimo_error = None
    for modelo in modelos:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"
        try:
            r = requests.post(
                url,
                headers={"x-goog-api-key": api_key},
                json={
                    "contents": [{"parts": partes}],
                    "generationConfig": {"responseMimeType": "application/json", "temperature": 0.15},
                },
                timeout=20,
            )
            if r.status_code in (404, 429, 500, 503):
                ultimo_error = f"{modelo}: HTTP {r.status_code}"
                continue
            r.raise_for_status()
            resp = r
            break
        except Exception as exc:
            ultimo_error = f"{modelo}: {type(exc).__name__}"
            continue
    if resp is None:
        raise RuntimeError(ultimo_error or "Sin respuesta de Gemini")

    partes_resp = resp.json()["candidates"][0]["content"]["parts"]
    texto = next((p["text"] for p in partes_resp if isinstance(p, dict) and p.get("text") and not p.get("thought")), partes_resp[0]["text"])
    texto = re.sub(r"^```json\s*|\s*```$", "", texto.strip())
    datos = json.loads(texto)
    por_id = {e.pk: e for e in enfermedades}
    candidatos = []
    for item in datos.get("candidatos", [])[:3]:
        e = por_id.get(int(item["id"])) if str(item.get("id", "")).isdigit() else None
        if not e:
            continue
        refs = e.referencias_visuales()
        pct = max(1, min(98, int(item.get("porcentaje", 50))))
        candidatos.append(
            {
                "id": e.pk,
                "slug": e.slug,
                "nombre": e.nombre,
                "cultivo": e.cultivo.nombre,
                "porcentaje": pct,
                "gravedad": e.get_gravedad_display(),
                "gravedad_clase": e.gravedad_clase,
                "ref_url": refs[0]["url"] if refs else "",
                "ref_etiqueta": refs[0]["etiqueta"] if refs else "",
                "n_refs": len(refs),
                "razones": [item.get("razon", "Coincidencia visual confirmada por Gemini IA.")],
            }
        )
    estado_ia = str(datos.get("estado_salud", "enferma")).strip().lower()
    resumen_ia = str(datos.get("resumen", "")).strip()
    if estado_ia == "no_planta":
        return {
            "estado_salud": "no_planta",
            "resumen": resumen_ia or "La imagen no parece corresponder a una planta o cultivo agrícola. Sube una foto enfocada en la hoja, tallo, fruto o tubérculo.",
            "candidatos": [],
        }
    if not candidatos:
        if resumen_ia:
            if any(w in resumen_ia.lower() for w in ("no es una planta", "no parece ser una planta", "no corresponde a una planta", "persona", "rostro")):
                estado_sin_candidatos = "no_planta"
            elif estado_ia == "sana":
                estado_sin_candidatos = "sana"
            else:
                estado_sin_candidatos = "alerta"
            return {
                "estado_salud": estado_sin_candidatos,
                "resumen": resumen_ia,
                "candidatos": [],
            }
        return None
    if estado_ia not in ("sana", "alerta", "enferma"):
        estado_ia = "enferma"
    return {
        "estado_salud": estado_ia,
        "resumen": resumen_ia,
        "candidatos": candidatos,
    }


def analizar_imagen_planta(foto, cultivo=None, parte="", nota="", usar_ia_internet=False):
    """Analiza la foto con CLIP Vision ONNX local y opcionalmente Gemini con internet."""
    qs = Enfermedad.objects.visibles().prefetch_related("imagenes")
    if cultivo:
        qs = qs.filter(cultivo=cultivo)
    enfermedades = list(qs)
    if not enfermedades:
        enfermedades = list(Enfermedad.objects.visibles().prefetch_related("imagenes"))

    usa_clip = clip_disponible()
    firma_foto = calcular_firma(foto, incluir_clip=usa_clip)
    metricas = dict(firma_foto["metricas"])

    nota_lower = (nota or "").lower()
    total_imagenes_comparadas = 0
    por_cultivo_sims = defaultdict(list)
    evaluadas_brutas = []

    for e in enfermedades:
        refs = e.referencias_visuales()
        sims = []
        for ref in refs:
            firma_ref = _firma_referencia(ref)
            if firma_ref is None:
                continue
            total_imagenes_comparadas += 1
            sim, sim_clip = _similitud_visual(firma_foto, firma_ref)
            sims.append((sim, sim_clip, ref))

        if sims:
            sims.sort(key=lambda x: x[0], reverse=True)
            mejor_sim, mejor_clip, mejor_ref = sims[0]
            top3 = [s for s, _, _ in sims[:3]]
            top3_media = sum(top3) / len(top3)
            sim_enf = 0.65 * mejor_sim + 0.35 * top3_media
            por_cultivo_sims[e.cultivo_id].extend(top3)
        else:
            mejor_sim, mejor_clip, mejor_ref = 0.35, None, None
            sim_enf = 0.35

        evaluadas_brutas.append((sim_enf, mejor_sim, mejor_clip, mejor_ref, len(sims), e))

    # Consenso por cultivo cuando el usuario no especificó cultivo
    cultivo_scores = {}
    if not cultivo and usa_clip:
        vistos = {}
        for _, _, _, _, _, e in evaluadas_brutas:
            if e.cultivo_id in vistos:
                continue
            vistos[e.cultivo_id] = e.cultivo
            lista_c = sorted(por_cultivo_sims[e.cultivo_id], reverse=True)[:4]
            media_enf = sum(lista_c) / len(lista_c) if lista_c else 0.4
            sim_c_foto = _similitud_cultivo_foto(firma_foto, e.cultivo)
            cultivo_scores[e.cultivo_id] = (0.75 * media_enf + 0.25 * sim_c_foto) if sim_c_foto is not None else media_enf

    evaluadas = []
    for sim_enf, mejor_sim, mejor_clip, mejor_ref, n_refs, e in evaluadas_brutas:
        if not cultivo and e.cultivo_id in cultivo_scores:
            sim_base = 0.78 * sim_enf + 0.22 * cultivo_scores[e.cultivo_id]
        else:
            sim_base = sim_enf

        if not usa_clip:
            p = e.perfil_visual or {}
            vec_p = [
                float(p.get("oscuro", 0.2)),
                float(p.get("amarillo", 0.2)),
                float(p.get("blanco", 0.2)),
                float(p.get("oxido", 0.2)),
                float(p.get("textura", 0.5)),
            ]
            sim_base = 0.86 * sim_base + 0.14 * _coseno(firma_foto["vec_sintomas"], vec_p)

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
            tokens = [t for t in re.findall(r"\w{4,}", nota_lower) if t not in ("para", "esta", "este", "tiene", "sobre")]
            coinc = sum(1 for t in tokens if t in texto_e)
            ajuste += min(0.10, coinc * 0.04)

        score_final = max(0.0, min(1.0, sim_base + ajuste))
        evaluadas.append((score_final, mejor_sim, mejor_clip, mejor_ref, n_refs, e))

    evaluadas.sort(key=lambda x: x[0], reverse=True)
    _guardar_cache_disco()
    top = evaluadas[:3]
    metricas["total_comparadas"] = total_imagenes_comparadas

    candidatos_locales = []
    max_score = top[0][0] if top else 0.0
    for idx, (score, sim_img, sim_clip, mejor_ref, n_refs, e) in enumerate(top):
        if idx == 0:
            pct = round(max(12, min(96, score * 100)))
        else:
            brecha = max(0.0, max_score - score)
            pct = round(max(4, min(88, (score * 100) - brecha * 75)))
        candidatos_locales.append(
            {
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
                "razones": _razones_comparacion(e, firma_foto, sim_img, sim_clip, n_refs, parte, nota_lower),
            }
        )

    # Si el usuario pidió IA con internet y hay clave, enviamos foto + top 3 referencias a Gemini
    aviso_fallback = ""
    if usar_ia_internet:
        if ConfiguracionIA.clave_activa():
            try:
                ia = _analizar_con_gemini(
                    foto,
                    enfermedades,
                    candidatos_locales=candidatos_locales,
                    cultivo=cultivo,
                    parte=parte,
                    nota=nota,
                )
                if ia:
                    metricas["modo"] = f"IA Multimodal (Gemini) + comparación con {total_imagenes_comparadas} fotos"
                    return {
                        "estado_salud": ia["estado_salud"],
                        "resumen": ia["resumen"],
                        "detalles": metricas,
                        "candidatos": ia["candidatos"],
                    }
            except Exception as exc:
                log.warning("Fallback a CLIP local tras fallo de Gemini: %s", exc)
                aviso_fallback = " (sin conexión con Gemini, se usó red neuronal local)"
        else:
            aviso_fallback = " (sin clave Gemini configurada, se usó red neuronal local)"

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
    if top_sim_clip is not None:
        es_no_planta = (
            metricas["verde_pct"] < 12
            and top_sim_img < 0.68
            and top_sim_clip < 0.63
        ) or max_score < 0.36
    else:
        es_no_planta = (
            (metricas["verde_pct"] < 12 and max_score < 0.62)
            or (metricas["verde_pct"] == 0 and metricas["oscuro_pct"] == 0 and metricas["amarillo_pct"] == 0 and max_score < 0.85)
            or max_score < 0.36
        )
    if es_no_planta:
        return {
            "estado_salud": "no_planta",
            "resumen": (
                "La imagen no parece corresponder a una planta o cultivo agrícola "
                f"(sin tejido vegetal claro ni coincidencia suficiente con las {total_imagenes_comparadas} fotos del catálogo). "
                "Sube una foto cercana de la hoja, tallo, fruto o tubérculo con buena luz, o activa «Usar internet con Gemini IA» para mayor precisión."
            ),
            "detalles": metricas,
            "candidatos": [],
        }

    dano_total = metricas["oscuro_pct"] + metricas["amarillo_pct"] + metricas["blanco_pct"] + metricas["oxido_pct"]
    principal = candidatos[0]
    if metricas["verde_pct"] >= 65 and dano_total <= 16 and not nota_lower:
        estado_salud = "sana"
        resumen = (
            f"La parte central se ve mayormente verde y sana ({metricas['verde_pct']} % verde, {dano_total} % de señales de daño). "
            f"La referencia más cercana es {principal['nombre']} ({principal['porcentaje']} %)."
        )
    elif max_score < 0.48:
        estado_salud = "alerta"
        resumen = (
            f"Coincidencia visual baja ({principal['porcentaje']} %). La foto no se parece con claridad a las "
            f"{total_imagenes_comparadas} imágenes del catálogo; acerca la cámara a la hoja o fruto con buena luz, "
            f"o envía la foto directo a tu agrónomo."
        )
    else:
        estado_salud = "enferma"
        resumen = (
            f"Al comparar tu foto contra {total_imagenes_comparadas} imágenes del catálogo, la mayor similitud "
            f"({principal['porcentaje']} %) es con {principal['nombre']} ({principal['cultivo']})."
        )

    return {
        "estado_salud": estado_salud,
        "resumen": resumen,
        "detalles": metricas,
        "candidatos": candidatos,
    }
