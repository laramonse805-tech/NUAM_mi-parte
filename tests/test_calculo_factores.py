"""RN01 y RN02 (RF02, RNF02). Casos tomados de los documentos del proyecto:

- Ejemplo de HDU «3.2 Homologacion columnas», fila 8-9, y RN01 del Informe de Diagnóstico.
- Casos límite de RNF02: 0, 1, negativos, vacíos, más de 8 decimales y sumas alrededor de 1.
- PF-02 del Informe Eval 2: Factor_08 = 0.60 y Factor_19 = 0.40000001 (suma 1.00000001).
- Caso adverso de redondeo del análisis de homologación: 6 x 0,16666667 = 1,00000002.
"""

from decimal import Decimal as D

from django.test import SimpleTestCase

from calculo.servicios import (
    CAMPO_BASE,
    CAMPO_SUMA,
    ErrorCampo,
    calcular,
    calcular_simple,
    validar,
    validar_simple,
)
from catalogo.factores import CON_FORMULA, EN_SUMA, FACTORES, NUMEROS, POR_NUMERO, SIN_FORMULA


def montos_base(**valores):
    """Montos 8 a 33 en cero salvo los indicados (m8=..., m25=...)."""
    montos = {n: D(0) for n in CON_FORMULA}
    for clave, valor in valores.items():
        montos[int(clave[1:])] = D(valor)
    return montos


EJEMPLO_HDU = montos_base(m8=192770580, m9=64161878, m11=111812860, m25=71298705, m30=15837333)


def factores_validos(**valores):
    factores = {n: D("0") for n in CON_FORMULA}
    factores.update({n: None for n in SIN_FORMULA})
    for clave, valor in valores.items():
        factores[int(clave[1:])] = None if valor is None else D(valor)
    return factores


class CatalogoTests(SimpleTestCase):
    def test_treinta_factores_del_8_al_37(self):
        self.assertEqual(NUMEROS, tuple(range(8, 38)))
        self.assertEqual(len(FACTORES), 30)

    def test_columnas_excel_de_la_homologacion(self):
        self.assertEqual(POR_NUMERO[8].columna_excel, "B")
        self.assertEqual(POR_NUMERO[19].columna_excel, "M")
        self.assertEqual(POR_NUMERO[26].columna_excel, "T")  # nota N04
        self.assertEqual(POR_NUMERO[33].columna_excel, "AA")
        self.assertEqual(POR_NUMERO[37].columna_excel, "AE")

    def test_grupos_de_calculo(self):
        self.assertEqual(EN_SUMA, tuple(range(8, 20)))
        self.assertEqual(CON_FORMULA, tuple(range(8, 34)))
        self.assertEqual(SIN_FORMULA, (34, 35, 36, 37))


class CalculoRN01Tests(SimpleTestCase):
    def test_ejemplo_del_hdu_coincide_exactamente(self):
        r = calcular(EJEMPLO_HDU)
        self.assertTrue(r.ok)
        self.assertEqual(r.base, D(368745318))
        esperado = {8: "0.52277431", 9: "0.17400052", 10: "0", 11: "0.30322517", 25: "0.19335488", 30: "0.04294924"}
        for n, valor in esperado.items():
            self.assertEqual(r.factores[n], D(valor), f"factor {n}")

    def test_factores_con_ocho_decimales(self):
        for valor in calcular(EJEMPLO_HDU).factores.values():
            self.assertEqual(valor.as_tuple().exponent, -8)

    def test_calcula_8_a_33_y_no_calcula_34_a_37(self):
        r = calcular(EJEMPLO_HDU)
        self.assertEqual(set(r.factores), set(range(8, 34)))

    def test_redondeo_half_up(self):
        # 1 / 200.000.000 = 0,000000005 -> HALF_UP da 0,00000001 (HALF_EVEN daría 0).
        r = calcular(montos_base(m8=1, m9=199999999))
        self.assertEqual(r.factores[8], D("0.00000001"))

    def test_base_cero_no_calcula(self):
        r = calcular(montos_base(m25=1000))
        self.assertFalse(r.ok)
        self.assertEqual(r.errores[0].campo, CAMPO_BASE)
        self.assertIn("Base de cálculo en cero", r.errores[0].mensaje)
        self.assertEqual(r.factores, {})

    def test_monto_vacio_es_obligatorio(self):
        montos = montos_base(m8=100)
        montos[12] = None
        r = calcular(montos)
        self.assertEqual([e.campo for e in r.errores], ["monto_12"])
        self.assertIn("Escriba 0 si no aplica", r.errores[0].mensaje)

    def test_monto_negativo_rechazado(self):
        r = calcular(montos_base(m8=100, m9=-1))
        self.assertEqual([e.campo for e in r.errores], ["monto_09"])

    def test_credito_mayor_que_la_base_da_factor_mayor_que_uno(self):
        r = calcular(montos_base(m8=100, m20=150))
        self.assertEqual(r.factores[20], D("1.50000000"))
        errores = validar({**r.factores, **{n: None for n in SIN_FORMULA}}, exactos_8_19=r.exactos)
        self.assertEqual([e.campo for e in errores], ["factor_20"])


class ValidacionRN02Tests(SimpleTestCase):
    def test_ejemplo_calculado_es_valido_y_suma_uno(self):
        r = calcular(EJEMPLO_HDU)
        self.assertEqual(sum(r.factores[n] for n in EN_SUMA), D("1.00000000"))
        self.assertEqual(validar({**r.factores, 34: None}, exactos_8_19=r.exactos), [])

    def test_cero_y_uno_explicitos_son_validos(self):
        self.assertEqual(validar(factores_validos(f8="1", f20="1", f34="0")), [])

    def test_factor_mayor_que_uno(self):
        errores = validar(factores_validos(f8="1.00000001"))
        self.assertIn("factor_08", [e.campo for e in errores])
        self.assertIn("entre 0 y 1", errores[0].mensaje)

    def test_factor_negativo(self):
        errores = validar(factores_validos(f9="-0.1"))
        self.assertEqual([e.campo for e in errores], ["factor_09"])

    def test_mas_de_ocho_decimales(self):
        errores = validar(factores_validos(f8="0.123456789"))
        self.assertEqual(errores[0].mensaje, "El factor 8 admite hasta 8 decimales.")

    def test_ceros_a_la_derecha_no_cuentan_como_decimales(self):
        self.assertEqual(validar(factores_validos(f8="0.5000000000")), [])

    def test_vacio_en_8_a_33_es_dato_faltante(self):
        errores = validar(factores_validos(f15=None))
        self.assertEqual([e.campo for e in errores], ["factor_15"])
        self.assertIn("obligatorio", errores[0].mensaje)

    def test_34_a_37_opcionales_pero_con_rango(self):
        self.assertEqual(validar(factores_validos()), [])
        errores = validar(factores_validos(f36="1.2"))
        self.assertEqual([e.campo for e in errores], ["factor_36"])

    def test_34_a_37_no_entran_en_la_suma(self):
        self.assertEqual(validar(factores_validos(f8="1", f34="1", f35="1")), [])

    def test_suma_exactamente_uno_aceptada(self):
        self.assertEqual(validar(factores_validos(f8="0.6", f19="0.4")), [])

    def test_pf02_suma_1_00000001_rechazada(self):
        errores = validar(factores_validos(f8="0.60", f19="0.40000001"))
        self.assertEqual([e.campo for e in errores], [CAMPO_SUMA])
        self.assertEqual(
            errores[0].mensaje,
            "La suma de los factores 8 a 19 es 1,00000001 y supera el máximo permitido (1).",
        )

    def test_suma_usa_decimal_no_float(self):
        # En float 0.1 + 0.2 = 0.30000000000000004; con Decimal la suma es exacta.
        self.assertEqual(validar(factores_validos(f8="0.1", f9="0.2", f10="0.7")), [])

    def test_factores_20_a_33_fuera_de_la_suma(self):
        self.assertEqual(validar(factores_validos(f8="1", f20="1", f33="1")), [])


class RedondeoAdversoTests(SimpleTestCase):
    """Decisión del usuario (07-12-2026): con factores calculados la suma usa los
    cocientes exactos; con factores directos, la regla estricta sin tolerancia."""

    def setUp(self):
        self.r = calcular(montos_base(m8=1, m9=1, m10=1, m11=1, m12=1, m13=1))

    def test_seis_tercios_redondeados_suman_1_00000002(self):
        self.assertEqual(sum(self.r.factores[n] for n in EN_SUMA), D("1.00000002"))

    def test_calculados_sin_editar_se_aceptan(self):
        factores = {**self.r.factores, **{n: None for n in SIN_FORMULA}}
        self.assertEqual(validar(factores, exactos_8_19=self.r.exactos), [])

    def test_mismos_valores_ingresados_directamente_se_rechazan(self):
        factores = {**self.r.factores, **{n: None for n in SIN_FORMULA}}
        errores = validar(factores)
        self.assertEqual([e.campo for e in errores], [CAMPO_SUMA])
        self.assertIn("1,00000002", errores[0].mensaje)


class CalculoSimpleTests(SimpleTestCase):
    """Ingreso manual del prototipo (decisión 07-12-2026): factor = monto / monto total,
    8 decimales; afecto + exento = total; factor afecto + factor exento = 1."""

    def test_ejemplo_del_prototipo(self):
        r = calcular_simple(D(1000000), D(522774), D(477226))
        self.assertTrue(r.ok)
        self.assertEqual(r.factor_afecto, D("0.52277400"))
        self.assertEqual(r.factor_exento, D("0.47722600"))
        self.assertEqual(validar_simple(r.factor_afecto, r.factor_exento), [])

    def test_redondeo_half_up_a_8_decimales(self):
        r = calcular_simple(D(3), D(1), D(2))
        self.assertEqual((r.factor_afecto, r.factor_exento), (D("0.33333333"), D("0.66666667")))

    def test_monto_obligatorio(self):
        r = calcular_simple(None, D(1), D(0))
        self.assertEqual(r.errores, [ErrorCampo("monto_total", "El campo «Monto total (CLP)» es obligatorio.")])

    def test_monto_negativo(self):
        r = calcular_simple(D(10), D(-1), D(11))
        self.assertEqual([e.campo for e in r.errores], ["monto_afecto"])

    def test_base_cero_no_se_calcula(self):
        r = calcular_simple(D(0), D(0), D(0))
        self.assertEqual([e.campo for e in r.errores], ["monto_total"])
        self.assertIn("Base de cálculo en cero", r.errores[0].mensaje)
        self.assertIsNone(r.factor_afecto)

    def test_afecto_mas_exento_distinto_del_total(self):
        r = calcular_simple(D(1000000), D(522774), D(477000))
        self.assertEqual(
            r.errores,
            [ErrorCampo("monto_total", "El monto afecto más el monto exento suman 999.774 "
                                       "y deben ser igual al monto total (1.000.000).")],
        )

    def test_redondeo_adverso_se_acepta_si_viene_del_calculo(self):
        r = calcular_simple(D(1000000000), D(123456785), D(876543215))
        self.assertEqual(r.factor_afecto + r.factor_exento, D("1.00000001"))
        self.assertEqual(validar_simple(r.factor_afecto, r.factor_exento, desde_calculo=True), [])
        errores = validar_simple(r.factor_afecto, r.factor_exento)
        self.assertEqual([e.campo for e in errores], ["factor_exento"])
        self.assertIn("1,00000001", errores[0].mensaje)

    def test_factores_directos_deben_sumar_uno(self):
        self.assertEqual(validar_simple(D("0.6"), D("0.4")), [])
        errores = validar_simple(D("0.6"), D("0.39999999"))
        self.assertEqual(
            errores, [ErrorCampo("factor_exento", "El factor afecto más el factor exento suman 0,99999999 y deben sumar 1.")]
        )

    def test_factor_obligatorio_rango_y_decimales(self):
        errores = validar_simple(None, D("1.5"))
        self.assertEqual(
            errores,
            [ErrorCampo("factor_afecto", "El campo «Factor afecto» es obligatorio."),
             ErrorCampo("factor_exento", "El campo «Factor exento» debe estar entre 0 y 1.")],
        )
        errores = validar_simple(D("0.123456789"), D("0.876543211"))
        self.assertEqual([e.campo for e in errores], ["factor_afecto", "factor_exento"])
        self.assertIn("hasta 8 decimales", errores[0].mensaje)

    def test_cero_y_uno_son_validos(self):
        self.assertEqual(validar_simple(D(0), D(1)), [])
