"""Firmas visuales de las fotos: red neuronal CLIP (ONNX local), color, bordes y su caché en disco.

Las usa analisis.py para comparar la foto del productor con las fotos de referencia del catálogo.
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
from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles import finders
from PIL import Image, ImageFilter, ImageOps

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


def _bin_hsv(h, s, v):
    """Casilla del histograma: 4 neutros (poca saturación) o tono x brillo."""
    if s < 0.16:
        if v < 0.25:
            return HUE_BINS * 2 + 0
        if v < 0.55:
            return HUE_BINS * 2 + 1
        if v < 0.78:
            return HUE_BINS * 2 + 2
        return HUE_BINS * 2 + 3
    hb = min(HUE_BINS - 1, int(h * HUE_BINS))
    vb = 1 if (v >= 0.45 and s >= 0.30) else 0
    return hb * 2 + vb


def _clase_sintoma(h, s, v):
    """Clasifica el píxel como verde, amarillo, oscuro, blanco u óxido (o None)."""
    if 0.20 <= h <= 0.46 and s >= 0.18 and v >= 0.18:
        return "verde"
    if 0.10 <= h < 0.20 and s >= 0.22 and v >= 0.26:
        return "amarillo"
    if v <= 0.26 or (0.03 <= h <= 0.13 and s >= 0.20 and 0.10 <= v <= 0.40):
        return "oscuro"
    if s <= 0.17 and v >= 0.70:
        return "blanco"
    if (h < 0.10 or h >= 0.94) and s >= 0.28 and 0.24 <= v <= 0.88:
        return "oxido"
    return None


def _histograma_hsv_y_rasgos(im_rgb):
    """Calcula histograma de 28 bins (12x2 cromáticos + 4 neutros) y métricas sintomáticas."""
    pixeles = list(im_rgb.getdata())
    total = max(1, len(pixeles))
    hist = [0.0] * (HUE_BINS * 2 + 4)

    conteo = {"verde": 0, "amarillo": 0, "oscuro": 0, "blanco": 0, "oxido": 0}
    for r, g, b in pixeles:
        h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
        hist[_bin_hsv(h, s, v)] += 1
        clase = _clase_sintoma(h, s, v)
        if clase:
            conteo[clase] += 1

    hist = [x / total for x in hist]
    sintomas = {
        "verde_pct": round(100 * conteo["verde"] / total),
        "oscuro_pct": round(100 * conteo["oscuro"] / total),
        "amarillo_pct": round(100 * conteo["amarillo"] / total),
        "blanco_pct": round(100 * conteo["blanco"] / total),
        "oxido_pct": round(100 * conteo["oxido"] / total),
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

    suma_s = max(
        5.0, sintomas["oscuro_pct"] + sintomas["amarillo_pct"] + sintomas["blanco_pct"] + sintomas["oxido_pct"]
    )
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
            f"Similitud neuronal CLIP de {round(sim_clip * 100)} % frente a {n_refs} foto{'s' if n_refs != 1 else ''} "
            f"de {e.cultivo.nombre}"
        ]
    else:
        razones = [
            f"Similitud visual de {round(sim_img * 100)} % frente a {n_refs} imagen{'es' if n_refs != 1 else ''} de "
            "referencia"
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
