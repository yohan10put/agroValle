"""Análisis opcional con Gemini (IA multimodal con internet).

Envía la foto del productor y las referencias más cercanas encontradas por CLIP;
devuelve el diagnóstico en el mismo formato que el análisis local.
"""
import json
import os
import re

from .firmas import _codificar_jpeg_b64
from .models import ConfiguracionIA

MODELOS_GEMINI = ("gemini-3.5-flash-lite", "gemini-flash-lite-latest", "gemini-3.8-flash")
_PALABRAS_NO_PLANTA = (
    "no es una planta",
    "no parece ser una planta",
    "no corresponde a una planta",
    "persona",
    "rostro",
)
RESUMEN_NO_PLANTA_GEMINI = (
    "La imagen no parece corresponder a una planta o cultivo agrícola. Sube una foto enfocada en la hoja, "
    "tallo, fruto o tubérculo."
)


def _prompt_gemini(enfermedades, cultivo, parte, nota):
    """Texto con el catálogo, el contexto del productor y el formato de respuesta pedido."""
    catalogo_txt = "\n".join(
        f"- id={e.pk} | cultivo={e.cultivo.nombre} | nombre={e.nombre} | tipo={e.get_tipo_display()} | "
        f"parte={e.get_parte_afectada_display()} | sintomas={e.descripcion[:220]}"
        for e in enfermedades
    )
    return (
        "Eres un fitopatólogo agrónomo experto en los valles de Bolivia. "
        "La PRIMERA imagen es la foto subida por el productor. "
        "Las siguientes imágenes (si las hay) son referencias visuales candidatas del catálogo para ayudarte a "
        "comparar.\n\n"
        f"Catálogo completo disponible:\n{catalogo_txt}\n\n"
        "Contexto del productor: "
        f"cultivo={cultivo.nombre if cultivo else 'no especificado (identifícalo primero en la foto!)'}, "
        f"parte={parte or 'no especificada'}, nota='{nota or 'ninguna'}'.\n\n"
        "Identifica primero si la primera foto muestra una planta, hoja, tallo, fruto, raíz o cultivo agrícola. "
        "Si NO es una planta o cultivo (por ejemplo una persona, rostro, objeto, paisaje sin cultivo, pared, texto o "
        "animal) o es irreconocible, "
        'responde estado_salud="no_planta", "candidatos":[] y explica claramente en "resumen" qué ves y pide subir '
        'una foto enfocada en la planta. '
        "Si sí es una planta/cultivo, identifica primero qué cultivo es y luego qué enfermedad o problema muestra. "
        "Responde SOLO un JSON válido con esta estructura:\n"
        '{"estado_salud":"sana|alerta|enferma|no_planta","resumen":"explicación clara en español de lo que ves en la '
        'foto",'
        '"candidatos":[{"id":1,"porcentaje":87,"razon":"qué rasgo visual de la foto coincide"}]}'
    )


def _partes_gemini(foto, prompt, candidatos_locales):
    """Arma el mensaje: prompt, foto del productor y hasta 3 fotos de referencia."""
    partes = [
        {"text": prompt},
        {"inline_data": {"mime_type": "image/jpeg", "data": _codificar_jpeg_b64(foto, 1024)}},
    ]
    for cand in candidatos_locales[:3]:
        ruta_ref = cand.get("ref_ruta")
        if not (ruta_ref and os.path.exists(ruta_ref)):
            continue
        try:
            partes.append({"text": f"Referencia de comparación id={cand['id']}: {cand['nombre']} ({cand['cultivo']})"})
            partes.append({"inline_data": {"mime_type": "image/jpeg", "data": _codificar_jpeg_b64(ruta_ref, 512)}})
        except Exception:
            pass
    return partes


def _llamar_gemini(api_key, partes):
    """Prueba los modelos en orden y devuelve la primera respuesta válida."""
    import requests

    ultimo_error = None
    for modelo in MODELOS_GEMINI:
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
            return r
        except Exception as exc:
            ultimo_error = f"{modelo}: {type(exc).__name__}"
    raise RuntimeError(ultimo_error or "Sin respuesta de Gemini")


def _json_de_respuesta(resp):
    """Extrae el JSON del texto que devuelve Gemini (sin la parte de "pensamiento")."""
    partes_resp = resp.json()["candidates"][0]["content"]["parts"]
    texto = next(
        (p["text"] for p in partes_resp if isinstance(p, dict) and p.get("text") and not p.get("thought")),
        partes_resp[0]["text"],
    )
    texto = re.sub(r"^```json\s*|\s*```$", "", texto.strip())
    return json.loads(texto)


def _candidatos_gemini(datos, enfermedades):
    """Convierte los candidatos de Gemini en enfermedades del catálogo (máximo 3)."""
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
    return candidatos


def _estado_sin_candidatos(estado_ia, resumen_ia):
    """Estado cuando Gemini explica la foto pero no nombra ninguna enfermedad del catálogo."""
    if any(w in resumen_ia.lower() for w in _PALABRAS_NO_PLANTA):
        return "no_planta"
    if estado_ia == "sana":
        return "sana"
    return "alerta"


def _resultado_gemini(datos, candidatos):
    estado_ia = str(datos.get("estado_salud", "enferma")).strip().lower()
    resumen_ia = str(datos.get("resumen", "")).strip()
    if estado_ia == "no_planta":
        return {"estado_salud": "no_planta", "resumen": resumen_ia or RESUMEN_NO_PLANTA_GEMINI, "candidatos": []}
    if not candidatos:
        if not resumen_ia:
            return None
        return {
            "estado_salud": _estado_sin_candidatos(estado_ia, resumen_ia),
            "resumen": resumen_ia,
            "candidatos": [],
        }
    if estado_ia not in ("sana", "alerta", "enferma"):
        estado_ia = "enferma"
    return {"estado_salud": estado_ia, "resumen": resumen_ia, "candidatos": candidatos}


def _analizar_con_gemini(foto, enfermedades, candidatos_locales=(), cultivo=None, parte="", nota=""):
    """Usa Gemini Multimodal enviando la foto del productor + mejores referencias locales."""
    api_key = ConfiguracionIA.clave_activa()
    if not api_key:
        return None
    partes = _partes_gemini(foto, _prompt_gemini(enfermedades, cultivo, parte, nota), candidatos_locales)
    datos = _json_de_respuesta(_llamar_gemini(api_key, partes))
    return _resultado_gemini(datos, _candidatos_gemini(datos, enfermedades))
