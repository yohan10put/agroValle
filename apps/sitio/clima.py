"""Clima actual de Vallegrande desde Open-Meteo (gratis, sin clave).

Se consulta desde el servidor, con tiempo límite corto y caché: la página nunca
espera más de ~2 s, y si el servicio falla simplemente no se muestra el clima
(nunca se inventa un dato).

Se promedian 3 modelos meteorológicos (ECMWF, GFS e ICON) consultados en
paralelo. Un solo modelo puede equivocarse en una zona de montaña como
Vallegrande (p. ej. marcar niebla con 100 % de humedad); el promedio se acerca
más a lo que muestran otros servicios. Aun así es una estimación: puede
diferir 1–2 °C de Google u otras fuentes, que usan sus propios datos.
"""

import json
import logging
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.cache import cache

from config.contenido_sitio import SITIO

log = logging.getLogger(__name__)

URL = "https://api.open-meteo.com/v1/forecast"
CLAVE_CACHE = "sitio:clima"
DURACION_OK = 15 * 60      # 15 minutos
MODELOS = ["ecmwf_ifs025", "gfs_seamless", "icon_seamless"]   # el primero desempata el estado
DURACION_FALLA = 5 * 60    # si falló, reintenta en 5 minutos

# Códigos WMO de Open-Meteo → texto corto
ESTADOS = {
    0: "Despejado", 1: "Mayormente despejado", 2: "Parcialmente nublado", 3: "Nublado",
    45: "Niebla", 48: "Niebla con escarcha",
    51: "Llovizna", 53: "Llovizna", 55: "Llovizna intensa",
    56: "Llovizna helada", 57: "Llovizna helada",
    61: "Lluvia débil", 63: "Lluvia", 65: "Lluvia fuerte",
    66: "Lluvia helada", 67: "Lluvia helada",
    71: "Nevada débil", 73: "Nevada", 75: "Nevada fuerte", 77: "Granizo fino",
    80: "Chubascos", 81: "Chubascos", 82: "Chubascos fuertes",
    85: "Chubascos de nieve", 86: "Chubascos de nieve",
    95: "Tormenta", 96: "Tormenta con granizo", 99: "Tormenta con granizo",
}


def _consultar_modelo(modelo):
    lugar = SITIO["clima"]
    parametros = urlencode(
        {
            "latitude": lugar["latitud"],
            "longitude": lugar["longitud"],
            "current": "temperature_2m,relative_humidity_2m,weather_code",
            "timezone": "America/La_Paz",
            "models": modelo,
        }
    )
    pedido = Request(f"{URL}?{parametros}", headers={"User-Agent": "AgroValle/1.0"})
    with urlopen(pedido, timeout=2) as respuesta:
        actual = json.load(respuesta)["current"]
    if actual.get("temperature_2m") is None or actual.get("relative_humidity_2m") is None:
        raise ValueError(f"{modelo} sin datos")
    return actual


def combinar(lecturas):
    """Promedia temperatura y humedad; el estado es el que más modelos repiten
    (si todos difieren, el del primer modelo de la lista)."""
    codigos = [int(lectura["weather_code"]) for lectura in lecturas if lectura.get("weather_code") is not None]
    conteo = Counter(codigos)
    codigo = max(codigos, key=lambda c: (conteo[c], -codigos.index(c))) if codigos else None
    return {
        "lugar": SITIO["clima"]["lugar"],
        "temperatura": round(sum(lectura["temperature_2m"] for lectura in lecturas) / len(lecturas)),
        "humedad": round(sum(lectura["relative_humidity_2m"] for lectura in lecturas) / len(lecturas)),
        "estado": ESTADOS.get(codigo, ""),
        "modelos": len(lecturas),
    }


def _consultar():
    """Consulta los modelos en paralelo y combina los que respondieron."""
    lecturas = []
    with ThreadPoolExecutor(max_workers=len(MODELOS)) as grupo:
        for futuro in [grupo.submit(_consultar_modelo, m) for m in MODELOS]:
            try:
                lecturas.append(futuro.result(timeout=3))
            except Exception as error:
                log.info("Un modelo del clima no respondió: %s", error)
    if not lecturas:
        raise ConnectionError("ningún modelo del clima respondió")
    return combinar(lecturas)


def clima_actual():
    """Diccionario con lugar, temperatura, humedad y estado, o None si no hay datos."""
    if not getattr(settings, "CLIMA_ACTIVO", True):
        return None
    datos = cache.get(CLAVE_CACHE)
    if datos is not None:
        return datos or None
    try:
        datos = _consultar()
        cache.set(CLAVE_CACHE, datos, DURACION_OK)
    except Exception as error:  # red caída, respuesta rara, etc.
        log.warning("No se pudo obtener el clima: %s", error)
        datos = {}
        cache.set(CLAVE_CACHE, datos, DURACION_FALLA)
    return datos or None
