"""Tipos de gasto y cuentas del cierre del ciclo (sin depender de los modelos).

Lo usa también la migración que ordena los gastos ya guardados.
"""
import unicodedata
from decimal import ROUND_HALF_UP, Decimal

TIPOS = (
    ("mano_obra", "Mano de obra"),
    ("insumos", "Insumos"),
    ("maquinaria", "Maquinaria"),
    ("transporte", "Transporte"),
    ("otro", "Otro"),
)

# Palabras que delatan el tipo cuando el gasto viene de una tarea (no se pregunta).
CLAVES_TIPO = {
    "mano_obra": ("peon", "jornal", "mano de obra", "trabajador", "ayudante", "cosechador"),
    "insumos": (
        "semilla", "abono", "fertiliz", "fungicid", "insecticid", "herbicid", "urea", "guano", "compost",
        "plantin", "veneno", "bolsa", "caja", "agua", "riego", "foliar",
    ),
    "maquinaria": ("tractor", "yunta", "arado", "rastra", "maquina", "motobomba", "fumigadora", "herramienta"),
    "transporte": ("transporte", "flete", "camion", "pasaje", "viaje", "carga"),
}

KG_POR_ARROBA = Decimal("11.5")
KG_POR_QUINTAL = Decimal("46")
MARGEN_SUGERIDO = Decimal("0.30")  # 30 % por encima de lo que costó producir


def _normal(texto):
    texto = unicodedata.normalize("NFD", texto or "").lower()
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def tipo_de_concepto(concepto):
    """Adivina el tipo de gasto por el texto: «Peones» → mano de obra."""
    texto = _normal(concepto)
    for tipo, claves in CLAVES_TIPO.items():
        if any(c in texto for c in claves):
            return tipo
    return "otro"


def _bs(valor):
    return Decimal(valor).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def cuentas_del_ciclo(gasto, cosecha_kg, vendido_kg=None, precio_kg=None):
    """Cuánto costó producir cada kilo, a cuánto conviene vender y cuánto se ganó.

    Devuelve un dict; los valores que no se pueden calcular quedan en None.
    """
    gasto = Decimal(gasto or 0)
    cosecha_kg = Decimal(cosecha_kg or 0)
    r = {"gasto": _bs(gasto), "cosecha_kg": cosecha_kg, "costo_kg": None, "precio_minimo_kg": None,
         "precio_sugerido_kg": None, "precio_sugerido_qq": None, "precio_minimo_qq": None,
         "ingreso": None, "ganancia": None, "ganancia_pct": None, "diferencia_kg": None}
    if cosecha_kg > 0 and gasto > 0:
        costo = gasto / cosecha_kg
        r["costo_kg"] = _bs(costo)
        r["precio_minimo_kg"] = _bs(costo)
        r["precio_minimo_qq"] = _bs(costo * KG_POR_QUINTAL)
        r["precio_sugerido_kg"] = _bs(costo * (1 + MARGEN_SUGERIDO))
        r["precio_sugerido_qq"] = _bs(costo * (1 + MARGEN_SUGERIDO) * KG_POR_QUINTAL)
    if vendido_kg and precio_kg:
        ingreso = Decimal(vendido_kg) * Decimal(precio_kg)
        r["ingreso"] = _bs(ingreso)
        r["ganancia"] = _bs(ingreso - gasto)
        if gasto > 0:
            r["ganancia_pct"] = round((ingreso - gasto) / gasto * 100)
        if cosecha_kg > 0:
            r["diferencia_kg"] = Decimal(vendido_kg) - cosecha_kg
    return r
