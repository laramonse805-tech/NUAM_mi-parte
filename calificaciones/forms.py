"""Formulario de ingreso manual, igual al prototipo (HU02 datos básicos, HU03 montos,
HU04 factores): Ejercicio, Mercado e Instrumento; Monto total / afecto / exento;
Factor afecto / exento.

Toda validación ocurre en el servidor; el navegador solo cambia de pestaña.
"""

from decimal import Decimal

from django import forms
from django.utils import timezone

from calculo import servicios as calculo
from calculo.servicios import (
    CAMPO_FACTOR_AFECTO,
    CAMPO_FACTOR_EXENTO,
    CAMPO_MONTO_AFECTO,
    CAMPO_MONTO_EXENTO,
    CAMPO_MONTO_TOTAL,
    ETIQUETAS,
    ErrorCampo,
)
from calificaciones.formato import ErrorFormato, formatear_factor, parse_factor, parse_monto
from calificaciones.models import Mercado
from calificaciones.servicios import Composicion, DatosBasicos

MODO_MONTOS = "montos"
MODO_FACTORES = "factores"
CAMPO_FIRMA = "montos_calculados"
CAMPOS_MONTO = (CAMPO_MONTO_TOTAL, CAMPO_MONTO_AFECTO, CAMPO_MONTO_EXENTO)
CAMPOS_FACTOR = (CAMPO_FACTOR_AFECTO, CAMPO_FACTOR_EXENTO)
MENSAJE_MONTOS_CAMBIADOS = "Los montos cambiaron después de calcular. Presione «Calcular» nuevamente."

# Ejemplos del prototipo, como texto de ayuda dentro de cada casilla.
PLACEHOLDERS = {
    CAMPO_MONTO_TOTAL: "1.000.000",
    CAMPO_MONTO_AFECTO: "522.774",
    CAMPO_MONTO_EXENTO: "477.226",
    CAMPO_FACTOR_AFECTO: "0,52277400",
    CAMPO_FACTOR_EXENTO: "0,47722600",
}


def ejercicios_ingreso():
    """Ejercicios comerciales que se pueden ingresar: los dos anteriores al año actual."""
    actual = timezone.localdate().year
    return [(a, str(a)) for a in (actual - 1, actual - 2)]


def _requerido(nombre):
    return {"required": f"El campo «{nombre}» es obligatorio."}


def _firma(total: Decimal, afecto: Decimal, exento: Decimal) -> str:
    """Montos usados en el último «Calcular», en forma canónica."""
    return ";".join(format(v.normalize(), "f") for v in (total, afecto, exento))


class IngresoForm(forms.Form):
    ejercicio = forms.TypedChoiceField(
        label="Ejercicio", coerce=int, choices=ejercicios_ingreso, error_messages=_requerido("Ejercicio")
    )
    mercado = forms.ChoiceField(label="Mercado", choices=Mercado.choices, error_messages=_requerido("Mercado"))
    instrumento = forms.CharField(
        label="Instrumento",
        max_length=50,
        error_messages={**_requerido("Instrumento"), "max_length": "El campo «Instrumento» admite hasta 50 caracteres."},
        widget=forms.TextInput(attrs={"placeholder": "Ej. Acción Banco Andino"}),
    )

    # «Calcular» no exige los datos básicos (HU03): sus errores solo se muestran al guardar.
    validar_basicos = True

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.valores: dict[str, str] = {
            campo: ((self.data.get(campo) or "").strip() if self.is_bound else "")
            for campo in CAMPOS_MONTO + CAMPOS_FACTOR
        }
        self.firma = (self.data.get(CAMPO_FIRMA) or "").strip() if self.is_bound else ""
        self.errores_composicion: dict[str, str] = {}
        self.pestana = MODO_MONTOS

    # -- datos básicos -------------------------------------------------------
    def clean_instrumento(self):
        return " ".join(self.cleaned_data["instrumento"].split())

    def datos_basicos(self) -> DatosBasicos:
        d = self.cleaned_data
        return DatosBasicos(ejercicio=d["ejercicio"], mercado=d["mercado"], instrumento=d["instrumento"])

    # -- composición tributaria ---------------------------------------------
    def _anotar(self, errores: list[ErrorCampo]):
        for error in errores:
            self.errores_composicion.setdefault(error.campo, error.mensaje)

    def _leer(self, campos, parser):
        valores, errores = {}, []
        for campo in campos:
            try:
                valores[campo] = parser(self.valores[campo], f"El campo «{ETIQUETAS[campo]}»")
            except ErrorFormato as exc:
                errores.append(ErrorCampo(campo, str(exc)))
        return valores, errores

    def _leer_montos(self):
        """Montos legibles; cada casilla vacía o mal escrita queda con su propio error."""
        valores, errores = self._leer(CAMPOS_MONTO, parse_monto)
        con_error = {e.campo for e in errores}
        errores += [
            ErrorCampo(c, f"El campo «{ETIQUETAS[c]}» es obligatorio.")
            for c in CAMPOS_MONTO
            if c not in con_error and valores.get(c) is None
        ]
        return valores, errores

    def calcular(self) -> bool:
        """Botón «Calcular»: factor = monto / monto total; pasa a «Factores directos»."""
        montos, errores = self._leer_montos()
        resultado = None
        if not errores:
            resultado = calculo.calcular_simple(*(montos[c] for c in CAMPOS_MONTO))
            errores = resultado.errores
        if errores:
            self._anotar(errores)
            self.pestana = MODO_MONTOS
            return False
        self.valores[CAMPO_FACTOR_AFECTO] = formatear_factor(resultado.factor_afecto)
        self.valores[CAMPO_FACTOR_EXENTO] = formatear_factor(resultado.factor_exento)
        self.firma = _firma(*(montos[c] for c in CAMPOS_MONTO))
        self.pestana = MODO_FACTORES
        return True

    def composicion(self) -> Composicion | None:
        """Composición lista para grabar, o None si hay errores."""
        factores, errores = self._leer(CAMPOS_FACTOR, parse_factor)
        montos = {c: None for c in CAMPOS_MONTO}
        desde_calculo = editados = False

        if self.firma:  # los factores provienen de «Calcular»
            leidos, errores_montos = self._leer_montos()
            resultado = None
            if not errores_montos:
                actuales = [leidos[c] for c in CAMPOS_MONTO]
                if _firma(*actuales) != self.firma:
                    errores_montos = [ErrorCampo(CAMPO_MONTO_TOTAL, MENSAJE_MONTOS_CAMBIADOS)]
                else:
                    resultado = calculo.calcular_simple(*actuales)
                    errores_montos = resultado.errores
            if errores_montos:
                errores += errores_montos
            else:
                montos = leidos
                editados = (factores.get(CAMPO_FACTOR_AFECTO), factores.get(CAMPO_FACTOR_EXENTO)) != (
                    resultado.factor_afecto, resultado.factor_exento
                )
                desde_calculo = not editados

        # Reglas de los factores; un campo con error de formato conserva ese mensaje.
        con_error = {e.campo for e in errores}
        errores += [
            e for e in calculo.validar_simple(
                factores.get(CAMPO_FACTOR_AFECTO), factores.get(CAMPO_FACTOR_EXENTO), desde_calculo=desde_calculo
            )
            if e.campo not in con_error
        ]
        self._anotar(errores)
        if errores:
            # Con montos a corregir hay que volver a calcular: se muestra esa pestaña.
            hay_error_montos = any(c in self.errores_composicion for c in CAMPOS_MONTO)
            self.pestana = MODO_MONTOS if hay_error_montos else MODO_FACTORES
            return None
        return Composicion(
            factor_afecto=factores[CAMPO_FACTOR_AFECTO],
            factor_exento=factores[CAMPO_FACTOR_EXENTO],
            monto_total=montos[CAMPO_MONTO_TOTAL],
            monto_afecto=montos[CAMPO_MONTO_AFECTO],
            monto_exento=montos[CAMPO_MONTO_EXENTO],
            editados=editados,
        )

    # -- presentación ---------------------------------------------------------
    def _casillas(self, campos):
        return [
            {
                "campo": c,
                "etiqueta": ETIQUETAS[c],
                "valor": self.valores[c],
                "placeholder": PLACEHOLDERS[c],
                "error": self.errores_composicion.get(c),
            }
            for c in campos
        ]

    def casillas_montos(self):
        return self._casillas(CAMPOS_MONTO)

    def casillas_factores(self):
        return self._casillas(CAMPOS_FACTOR)

    def campos_basicos(self):
        mostrar = self.is_bound and self.validar_basicos
        return [
            {"campo": self[n], "error": (self.errors.get(n) or [None])[0] if mostrar else None}
            for n in ("ejercicio", "mercado", "instrumento")
        ]

    @property
    def total_errores(self) -> int:
        basicos = len(self.errors) if (self.is_bound and self.validar_basicos) else 0
        return basicos + len(self.errores_composicion)
