"""Conversión entre texto ingresado en pantalla y Decimal (sin float, RNF02).

En pantalla se usa el formato chileno: miles con punto y decimales con coma
(«1.000.000», «0,52277431»). Los CSV usarán punto decimal (Plantilla Fase 2, D04).
"""

import re
from decimal import Decimal, InvalidOperation

_MILES = re.compile(r"^\d{1,3}(\.\d{3})+(,\d+)?$")
_SIMPLE_COMA = re.compile(r"^\d+(,\d+)?$")
_FACTOR = re.compile(r"^-?\d+([.,]\d+)?$")

# Precisión de montos (D03 pendiente): DecimalField(18, 4) -> 14 enteros y 4 decimales.
MONTO_ENTEROS = 14
MONTO_DECIMALES = 4


class ErrorFormato(ValueError):
    """Mensaje en español listo para mostrar junto al campo."""


def parse_monto(texto: str | None, nombre: str, *, max_enteros: int = MONTO_ENTEROS) -> Decimal | None:
    """«192.770.580», «192770580» o «1.234,5» -> Decimal. Vacío -> None."""
    texto = (texto or "").strip().replace(" ", "")
    if not texto:
        return None
    if texto.startswith("-"):
        raise ErrorFormato(f"{nombre} debe ser un número mayor o igual a 0.")
    if _MILES.match(texto):
        normal = texto.replace(".", "").replace(",", ".")
    elif _SIMPLE_COMA.match(texto):
        normal = texto.replace(",", ".")
    elif re.match(r"^\d+\.\d+$", texto):
        raise ErrorFormato(
            f"{nombre}: use coma para los decimales y punto solo para los miles (ej. 1.234.567,50)."
        )
    else:
        raise ErrorFormato(f"{nombre} debe ser numérico (ej. 1.000.000).")
    valor = Decimal(normal)
    enteros, _, decimales = normal.partition(".")
    if len(enteros.lstrip("0")) > max_enteros:
        raise ErrorFormato(f"{nombre} admite hasta {max_enteros} dígitos enteros.")
    if len(decimales.rstrip("0")) > MONTO_DECIMALES:
        raise ErrorFormato(f"{nombre} admite hasta {MONTO_DECIMALES} decimales.")
    return valor


def parse_factor(texto: str | None, nombre: str) -> Decimal | None:
    """«0,52277431» o «0.52277431» -> Decimal. Vacío -> None (dato faltante, no cero).

    El rango (0 a 1) y los 8 decimales los valida RN02 en ``calculo.servicios``.
    """
    texto = (texto or "").strip().replace(" ", "")
    if not texto:
        return None
    if not _FACTOR.match(texto):
        raise ErrorFormato(f"{nombre} debe ser un número decimal (ej. 0,52277431), sin separador de miles.")
    try:
        return Decimal(texto.replace(",", "."))
    except InvalidOperation as exc:  # pragma: no cover - el patrón ya lo impide
        raise ErrorFormato(f"{nombre} debe ser numérico.") from exc


def formatear_monto(valor: Decimal | None) -> str:
    """1000000 -> «1.000.000»; 1234.5 -> «1.234,5»."""
    if valor is None:
        return ""
    texto = f"{valor:f}"
    enteros, _, decimales = texto.partition(".")
    decimales = decimales.rstrip("0")
    con_miles = f"{int(enteros):,}".replace(",", ".")
    return f"{con_miles},{decimales}" if decimales else con_miles


def formatear_factor(valor: Decimal | None) -> str:
    if valor is None:
        return ""
    return f"{valor:.8f}".replace(".", ",")
