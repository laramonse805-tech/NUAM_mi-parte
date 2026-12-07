"""Catálogo documental de los factores 8 a 37.

Fuente: HDU_Inacap.xlsx, hoja «3.2 Homologacion columnas», y tabla de homologación
del Informe de Diagnóstico (sección «Homologación de factores 8 a 37»).
Los nombres y el significado tributario siguen pendientes de validación por nuam
(D02 y D08); los factores 34 a 37 no tienen fórmula en el HDU (nota N05).
"""

from dataclasses import dataclass

VERSION_REGLA = "RN01-RN02 v1 (propuesta 2026-12-07)"

GRUPO_AFECTOS = "Afectos a IGC y/o impuesto adicional"
GRUPO_CUMPLIDA = "Rentas con tributación cumplida"
GRUPO_EXENTAS = "Rentas exentas"
GRUPO_INR = "Ingresos no constitutivos de renta"
GRUPO_CRED_2017 = "Créditos acumulados desde el 01.01.2017"
GRUPO_CRED_2016 = "Créditos acumulados hasta el 31.12.2016"
GRUPO_SIN_FORMULA = "Campos sin fórmula definida (ingreso directo, opcional)"


@dataclass(frozen=True)
class DefFactor:
    numero: int
    concepto: str
    grupo: str

    @property
    def columna_excel(self) -> str:
        # Factor 8 está en la columna B (2.ª columna); 37 en AE.
        indice = self.numero - 6
        letras = ""
        while indice:
            indice, resto = divmod(indice - 1, 26)
            letras = chr(65 + resto) + letras
        return letras

    @property
    def tiene_formula(self) -> bool:
        """Del 8 al 33 el HDU divide por la base; del 34 al 37 no hay fórmula (N05)."""
        return self.numero <= 33

    @property
    def en_suma(self) -> bool:
        """Componen la base D y la suma máxima de 1 (D01, propuesta 8 a 19)."""
        return 8 <= self.numero <= 19

    @property
    def obligatorio(self) -> bool:
        return self.tiene_formula

    @property
    def clave(self) -> str:
        return f"{self.numero:02d}"


_DEFINICIONES = [
    (8, "Con crédito por IDPC generados a contar del 01.01.2017", GRUPO_AFECTOS),
    (9, "Con crédito por IDPC acumulados hasta el 31.12.2016", GRUPO_AFECTOS),
    (10, "Con derecho a crédito por pago de IDPC voluntario", GRUPO_AFECTOS),
    (11, "Sin derecho a crédito", GRUPO_AFECTOS),
    (12, "Rentas provenientes del registro RAP y diferencia inicial de sociedad acogida al ex Art. 14 TER A) LIR", GRUPO_CUMPLIDA),
    (13, "Otras rentas percibidas sin prioridad en su orden de imputación", GRUPO_CUMPLIDA),
    (14, "Exceso de distribuciones desproporcionadas (N.º 9 Art. 14 A)", GRUPO_CUMPLIDA),
    (15, "Utilidades afectadas con impuesto sustitutivo al FUT (ISFUT), Ley N.º 20.780", GRUPO_CUMPLIDA),
    (16, "Rentas generadas hasta el 31.12.1983 y/o utilidades afectadas con ISFUT, Ley N.º 21.210", GRUPO_CUMPLIDA),
    (17, "Rentas exentas de IGC (Art. 11, Ley 18.401), afectas a impuesto adicional", GRUPO_EXENTAS),
    (18, "Rentas exentas de IGC y/o impuesto adicional", GRUPO_EXENTAS),
    (19, "Ingresos no constitutivos de renta", GRUPO_INR),
    (20, "Asociados a rentas afectas; no sujetos a restitución generados hasta el 31.12.2019; sin derecho a devolución", GRUPO_CRED_2017),
    (21, "Asociados a rentas afectas; no sujetos a restitución generados hasta el 31.12.2019; con derecho a devolución", GRUPO_CRED_2017),
    (22, "Asociados a rentas afectas; no sujetos a restitución generados desde el 01.01.2020; sin derecho a devolución", GRUPO_CRED_2017),
    (23, "Asociados a rentas afectas; no sujetos a restitución generados desde el 01.01.2020; con derecho a devolución", GRUPO_CRED_2017),
    (24, "Asociados a rentas afectas; sujetos a restitución; sin derecho a devolución", GRUPO_CRED_2017),
    (25, "Asociados a rentas afectas; sujetos a restitución; con derecho a devolución", GRUPO_CRED_2017),
    (26, "Asociados a rentas exentas; sujetos a restitución; sin derecho a devolución", GRUPO_CRED_2017),
    (27, "Asociados a rentas exentas; sujetos a restitución; con derecho a devolución", GRUPO_CRED_2017),
    (28, "Crédito por impuestos pagados en el exterior (IPE)", GRUPO_CRED_2017),
    (29, "Asociados a rentas afectas; sin derecho a devolución", GRUPO_CRED_2016),
    (30, "Asociados a rentas afectas; con derecho a devolución", GRUPO_CRED_2016),
    (31, "Asociados a rentas exentas (Art. 11, Ley 18.401); sin derecho a devolución", GRUPO_CRED_2016),
    (32, "Asociados a rentas exentas (Art. 11, Ley 18.401); con derecho a devolución", GRUPO_CRED_2016),
    (33, "Crédito por impuestos pagados en el exterior (IPE)", GRUPO_CRED_2016),
    (34, "Crédito por impuesto tasa adicional, ex Art. 21 LIR", GRUPO_SIN_FORMULA),
    (35, "Tasa efectiva del crédito del FUT (TEF)", GRUPO_SIN_FORMULA),
    (36, "Tasa efectiva del crédito del FUNT (TEX)", GRUPO_SIN_FORMULA),
    (37, "Devolución de capital, Art. 17 N.º 7 LIR", GRUPO_SIN_FORMULA),
]

FACTORES = tuple(DefFactor(n, concepto, grupo) for n, concepto, grupo in _DEFINICIONES)
POR_NUMERO = {f.numero: f for f in FACTORES}
NUMEROS = tuple(POR_NUMERO)
CON_FORMULA = tuple(f.numero for f in FACTORES if f.tiene_formula)  # 8 a 33
SIN_FORMULA = tuple(f.numero for f in FACTORES if not f.tiene_formula)  # 34 a 37
EN_SUMA = tuple(f.numero for f in FACTORES if f.en_suma)  # 8 a 19


def agrupados(numeros=NUMEROS):
    """Lista ordenada de (grupo, [DefFactor]) para pintar formularios y grillas."""
    grupos: list[tuple[str, list[DefFactor]]] = []
    for numero in numeros:
        definicion = POR_NUMERO[numero]
        if not grupos or grupos[-1][0] != definicion.grupo:
            grupos.append((definicion.grupo, []))
        grupos[-1][1].append(definicion)
    return grupos
