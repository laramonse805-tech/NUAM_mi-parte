"""CalculoFactoresService: reglas RN01 (cálculo) y RN02 (validación).

Aritmética decimal exacta (RNF02); nunca se usa float.

Decisiones aplicadas (propuestas pendientes de validar con nuam, D01 y D03):
- Base D = suma de los montos 8 a 19. Factores 8 a 33 = monto / D.
- Redondeo ROUND_HALF_UP a 8 decimales (propuesta del grupo, Eval 2).
- Base cero: no se calcula y no se puede grabar (HU03 escenario 4).
- Suma de factores 8 a 19 <= 1, sin tolerancia. Si los factores 8 a 19 provienen
  del cálculo sin editar, la suma se comprueba con los cocientes exactos (siempre 1),
  para no rechazar montos válidos por el redondeo (6 x 0,16666667 = 1,00000002).
  Si se ingresan o editan a mano, se comprueba con los valores ingresados.
- Factores 34 a 37: no se calculan (N05); opcionales, 0 a 1, fuera de la suma.
"""

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import Mapping, NamedTuple

from catalogo.factores import CON_FORMULA, EN_SUMA, NUMEROS

OCHO_DECIMALES = Decimal("0.00000001")
CERO = Decimal(0)
UNO = Decimal(1)
CAMPO_SUMA = "suma_8_19"
CAMPO_BASE = "base_calculo"


class ErrorCampo(NamedTuple):
    campo: str
    mensaje: str


@dataclass
class ResultadoCalculo:
    base: Decimal | None = None
    factores: dict[int, Decimal] = field(default_factory=dict)
    exactos: dict[int, Decimal] = field(default_factory=dict)
    errores: list[ErrorCampo] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errores


def campo_monto(numero: int) -> str:
    return f"monto_{numero:02d}"


def campo_factor(numero: int) -> str:
    return f"factor_{numero:02d}"


def formatear_decimal(valor: Decimal, decimales: int = 8) -> str:
    """0.52277431 -> «0,52277431» (formato chileno, sin separador de miles)."""
    return f"{valor:.{decimales}f}".replace(".", ",")


def calcular(montos: Mapping[int, Decimal | None]) -> ResultadoCalculo:
    """RN01: factor n = monto n / suma de montos 8 a 19, redondeado a 8 decimales."""
    resultado = ResultadoCalculo()
    for numero in CON_FORMULA:
        monto = montos.get(numero)
        if monto is None:
            resultado.errores.append(
                ErrorCampo(campo_monto(numero), f"El monto {numero} es obligatorio. Escriba 0 si no aplica.")
            )
        elif monto < 0:
            resultado.errores.append(
                ErrorCampo(campo_monto(numero), f"El monto {numero} debe ser un número mayor o igual a 0.")
            )
    if resultado.errores:
        return resultado

    base = sum((montos[n] for n in EN_SUMA), CERO)
    if base == 0:
        resultado.errores.append(
            ErrorCampo(
                CAMPO_BASE,
                "Base de cálculo en cero: la suma de los montos 8 a 19 es 0. "
                "Corrija los montos o cancele el ingreso.",
            )
        )
        return resultado

    resultado.base = base
    with localcontext() as contexto:
        contexto.prec = 50  # holgura suficiente para no perder dígitos antes de redondear
        for numero in CON_FORMULA:
            exacto = montos[numero] / base
            resultado.exactos[numero] = exacto
            resultado.factores[numero] = exacto.quantize(OCHO_DECIMALES, rounding=ROUND_HALF_UP)
    return resultado


def validar(
    factores: Mapping[int, Decimal | None],
    *,
    exactos_8_19: Mapping[int, Decimal] | None = None,
) -> list[ErrorCampo]:
    """RN02: cada factor entre 0 y 1 con hasta 8 decimales; suma de 8 a 19 <= 1.

    ``exactos_8_19`` se entrega solo cuando los factores 8 a 19 son los calculados
    desde montos y no fueron editados; entonces la suma usa los cocientes exactos.
    """
    errores: list[ErrorCampo] = []
    for numero in NUMEROS:
        valor = factores.get(numero)
        campo = campo_factor(numero)
        if valor is None:
            if numero in CON_FORMULA:
                errores.append(
                    ErrorCampo(campo, f"El factor {numero} es obligatorio. Un cero ingresado expresamente es válido.")
                )
            continue
        if valor < CERO or valor > UNO:
            errores.append(ErrorCampo(campo, f"El factor {numero} debe estar entre 0 y 1."))
        elif valor != valor.quantize(OCHO_DECIMALES):
            errores.append(ErrorCampo(campo, f"El factor {numero} admite hasta 8 decimales."))

    if exactos_8_19 is not None:
        suma = sum((exactos_8_19[n] for n in EN_SUMA), CERO)
    else:
        suma = sum((factores[n] for n in EN_SUMA if factores.get(n) is not None), CERO)
    if suma > UNO:
        # Con factores de más de 8 decimales, mostrar la suma completa para no
        # presentar «1,00000000» cuando en realidad supera 1.
        texto = formatear_decimal(suma) if suma == suma.quantize(OCHO_DECIMALES) else f"{suma:f}".replace(".", ",")
        errores.append(
            ErrorCampo(
                CAMPO_SUMA,
                f"La suma de los factores 8 a 19 es {texto} "
                "y supera el máximo permitido (1).",
            )
        )
    return errores


# ---------------------------------------------------------------------------
# Ingreso manual simple (prototipo): monto total, afecto y exento.
#
# Decisiones del equipo (2026-12-07):
# - Factor afecto = monto afecto / monto total; factor exento = monto exento / monto
#   total; ROUND_HALF_UP a 8 decimales (522.774 / 1.000.000 = 0,52277400).
# - Se exige monto afecto + monto exento = monto total, y monto total > 0 (base cero).
# - Factor afecto + factor exento = 1. Si vienen del cálculo sin editar se coteja con
#   los cocientes exactos (el redondeo puede dejar 1,00000001); si se ingresan o
#   editan a mano, la suma de lo ingresado debe ser exactamente 1.
# ---------------------------------------------------------------------------

CAMPO_MONTO_TOTAL = "monto_total"
CAMPO_MONTO_AFECTO = "monto_afecto"
CAMPO_MONTO_EXENTO = "monto_exento"
CAMPO_FACTOR_AFECTO = "factor_afecto"
CAMPO_FACTOR_EXENTO = "factor_exento"

ETIQUETAS = {
    CAMPO_MONTO_TOTAL: "Monto total (CLP)",
    CAMPO_MONTO_AFECTO: "Monto afecto (CLP)",
    CAMPO_MONTO_EXENTO: "Monto exento (CLP)",
    CAMPO_FACTOR_AFECTO: "Factor afecto",
    CAMPO_FACTOR_EXENTO: "Factor exento",
}


@dataclass
class ResultadoSimple:
    factor_afecto: Decimal | None = None
    factor_exento: Decimal | None = None
    exacto_afecto: Decimal | None = None
    exacto_exento: Decimal | None = None
    errores: list[ErrorCampo] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errores


def _obligatorio(campo: str) -> ErrorCampo:
    return ErrorCampo(campo, f"El campo «{ETIQUETAS[campo]}» es obligatorio.")


def _miles(valor: Decimal) -> str:
    from calificaciones.formato import formatear_monto  # sin dependencia circular al importar

    return formatear_monto(valor)


def calcular_simple(total: Decimal | None, afecto: Decimal | None, exento: Decimal | None) -> ResultadoSimple:
    """Factores afecto y exento a partir de los montos del ingreso manual."""
    resultado = ResultadoSimple()
    montos = {CAMPO_MONTO_TOTAL: total, CAMPO_MONTO_AFECTO: afecto, CAMPO_MONTO_EXENTO: exento}
    for campo, valor in montos.items():
        if valor is None:
            resultado.errores.append(_obligatorio(campo))
        elif valor < 0:
            resultado.errores.append(ErrorCampo(campo, f"El campo «{ETIQUETAS[campo]}» debe ser mayor o igual a 0."))
    if resultado.errores:
        return resultado

    if total == 0:
        resultado.errores.append(ErrorCampo(
            CAMPO_MONTO_TOTAL,
            "Base de cálculo en cero: el monto total debe ser mayor que 0. Corrija el monto o cancele el ingreso.",
        ))
        return resultado
    if afecto + exento != total:
        resultado.errores.append(ErrorCampo(
            CAMPO_MONTO_TOTAL,
            f"El monto afecto más el monto exento suman {_miles(afecto + exento)} "
            f"y deben ser igual al monto total ({_miles(total)}).",
        ))
        return resultado

    with localcontext() as contexto:
        contexto.prec = 50
        resultado.exacto_afecto = afecto / total
        resultado.exacto_exento = exento / total
    resultado.factor_afecto = resultado.exacto_afecto.quantize(OCHO_DECIMALES, rounding=ROUND_HALF_UP)
    resultado.factor_exento = resultado.exacto_exento.quantize(OCHO_DECIMALES, rounding=ROUND_HALF_UP)
    return resultado


def validar_simple(
    factor_afecto: Decimal | None,
    factor_exento: Decimal | None,
    *,
    desde_calculo: bool = False,
) -> list[ErrorCampo]:
    """Cada factor obligatorio, entre 0 y 1, hasta 8 decimales; ambos suman 1.

    ``desde_calculo``: los factores son los de ``calcular_simple`` sin editar. Sus
    cocientes exactos suman 1 (afecto + exento = total ya fue exigido), así que la
    suma no se coteja con los valores redondeados.
    """
    errores: list[ErrorCampo] = []
    for campo, valor in ((CAMPO_FACTOR_AFECTO, factor_afecto), (CAMPO_FACTOR_EXENTO, factor_exento)):
        if valor is None:
            errores.append(_obligatorio(campo))
        elif valor < CERO or valor > UNO:
            errores.append(ErrorCampo(campo, f"El campo «{ETIQUETAS[campo]}» debe estar entre 0 y 1."))
        elif valor != valor.quantize(OCHO_DECIMALES):
            errores.append(ErrorCampo(campo, f"El campo «{ETIQUETAS[campo]}» admite hasta 8 decimales."))
    if errores or desde_calculo:
        return errores

    suma = factor_afecto + factor_exento
    if suma != UNO:
        errores.append(ErrorCampo(
            CAMPO_FACTOR_EXENTO,
            f"El factor afecto más el factor exento suman {formatear_decimal(suma)} y deben sumar 1.",
        ))
    return errores
