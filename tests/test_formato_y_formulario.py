"""Formato chileno de números y validación del formulario de ingreso (HU02-HU04, RNF05).

No usa base de datos: el formulario solo valida; grabar se prueba en tests/integracion.
"""

from decimal import Decimal as D
from unittest import mock

from django.test import SimpleTestCase

from calificaciones.formato import ErrorFormato, formatear_factor, formatear_monto, parse_factor, parse_monto
from calificaciones.forms import IngresoForm


class FormatoTests(SimpleTestCase):
    def test_montos_con_y_sin_miles(self):
        self.assertEqual(parse_monto("192.770.580", "El monto 8"), D(192770580))
        self.assertEqual(parse_monto("192770580", "El monto 8"), D(192770580))
        self.assertEqual(parse_monto("1.234,5", "El monto 8"), D("1234.5"))
        self.assertEqual(parse_monto("0", "El monto 8"), D(0))
        self.assertIsNone(parse_monto("  ", "El monto 8"))

    def test_monto_con_punto_decimal_se_explica(self):
        with self.assertRaisesMessage(ErrorFormato, "use coma para los decimales"):
            parse_monto("1.5", "El monto 8")

    def test_monto_no_numerico_o_negativo(self):
        with self.assertRaisesMessage(ErrorFormato, "debe ser numérico"):
            parse_monto("abc", "El monto 8")
        with self.assertRaisesMessage(ErrorFormato, "mayor o igual a 0"):
            parse_monto("-5", "El monto 8")

    def test_monto_demasiados_decimales_o_digitos(self):
        with self.assertRaisesMessage(ErrorFormato, "hasta 4 decimales"):
            parse_monto("1,12345", "El monto 8")
        with self.assertRaisesMessage(ErrorFormato, "hasta 10 dígitos enteros"):
            parse_monto("12345678901", "El valor histórico", max_enteros=10)

    def test_factor_con_coma_o_punto(self):
        self.assertEqual(parse_factor("0,52277431", "El factor 8"), D("0.52277431"))
        self.assertEqual(parse_factor("0.52277431", "El factor 8"), D("0.52277431"))
        self.assertIsNone(parse_factor("", "El factor 34"))

    def test_factor_con_miles_rechazado(self):
        with self.assertRaises(ErrorFormato):
            parse_factor("1.000,5", "El factor 8")

    def test_formatos_de_salida(self):
        self.assertEqual(formatear_monto(D(368745318)), "368.745.318")
        self.assertEqual(formatear_monto(D("1234.5000")), "1.234,5")
        self.assertEqual(formatear_factor(D("0.5227743100")), "0,52277431")
        self.assertEqual(formatear_factor(D(0)), "0,00000000")


BASICOS = {"ejercicio": "2025", "mercado": "RV", "instrumento": "Acción Banco Andino"}
MONTOS = {"monto_total": "1.000.000", "monto_afecto": "522.774", "monto_exento": "477.226"}


def con_montos(**extra):
    return {**BASICOS, **MONTOS, **extra}


def con_factores(**extra):
    return {**BASICOS, "factor_afecto": "0,6", "factor_exento": "0,4", **extra}


@mock.patch("calificaciones.forms.timezone.localdate", return_value=__import__("datetime").date(2026, 12, 7))
class FormularioIngresoTests(SimpleTestCase):
    """Formulario igual al prototipo: solo ejercicio, mercado, instrumento,
    tres montos y dos factores."""

    def test_campos_y_opciones_del_prototipo(self, _):
        form = IngresoForm()
        self.assertEqual(list(form.fields), ["ejercicio", "mercado", "instrumento"])
        self.assertEqual([c[0] for c in form.fields["ejercicio"].choices], [2025, 2024])
        self.assertEqual([c[1] for c in form.fields["mercado"].choices], ["Renta variable", "Fondos"])
        self.assertEqual(form.fields["instrumento"].widget.attrs["placeholder"], "Ej. Acción Banco Andino")
        self.assertEqual([c["etiqueta"] for c in form.casillas_montos()],
                         ["Monto total (CLP)", "Monto afecto (CLP)", "Monto exento (CLP)"])
        self.assertEqual([c["etiqueta"] for c in form.casillas_factores()], ["Factor afecto", "Factor exento"])

    def test_calcular_pasa_a_factores_directos(self, _):
        form = IngresoForm(con_montos())
        self.assertTrue(form.calcular())
        self.assertEqual(form.valores["factor_afecto"], "0,52277400")
        self.assertEqual(form.valores["factor_exento"], "0,47722600")
        self.assertEqual(form.pestana, "factores")
        self.assertEqual(form.total_errores, 0)

    def test_calcular_no_exige_datos_basicos(self, _):
        form = IngresoForm({**MONTOS})
        form.validar_basicos = False
        self.assertTrue(form.calcular())
        self.assertEqual(form.total_errores, 0)

    def test_calcular_base_cero_queda_bajo_el_monto_total(self, _):
        form = IngresoForm(con_montos(monto_total="0", monto_afecto="0", monto_exento="0"))
        self.assertFalse(form.calcular())
        self.assertEqual(form.pestana, "montos")
        self.assertIn("Base de cálculo en cero", form.errores_composicion["monto_total"])

    def test_calcular_marca_cada_monto_invalido(self, _):
        form = IngresoForm(con_montos(monto_afecto="doce", monto_exento=""))
        self.assertFalse(form.calcular())
        self.assertEqual(
            form.errores_composicion,
            {"monto_afecto": "El campo «Monto afecto (CLP)» debe ser numérico (ej. 1.000.000).",
             "monto_exento": "El campo «Monto exento (CLP)» es obligatorio."},
        )

    def test_calcular_exige_afecto_mas_exento_igual_al_total(self, _):
        form = IngresoForm(con_montos(monto_exento="477.000"))
        self.assertFalse(form.calcular())
        self.assertIn("deben ser igual al monto total", form.errores_composicion["monto_total"])

    def _guardar_tras_calcular(self, **cambios):
        form = IngresoForm(con_montos())
        form.calcular()
        data = con_montos(**{**form.valores, "montos_calculados": form.firma, **cambios})
        form = IngresoForm(data)
        return form, form.is_valid(), form.composicion()

    def test_guardar_tras_calcular_conserva_montos(self, _):
        form, ok, comp = self._guardar_tras_calcular()
        self.assertTrue(ok, form.errors)
        self.assertEqual(comp.monto_total, D(1000000))
        self.assertEqual(comp.monto_afecto, D(522774))
        self.assertEqual(comp.monto_exento, D(477226))
        self.assertEqual((comp.factor_afecto, comp.factor_exento), (D("0.52277400"), D("0.47722600")))
        self.assertFalse(comp.editados)

    def test_factores_editados_quedan_marcados(self, _):
        _, _, comp = self._guardar_tras_calcular(factor_afecto="0,5", factor_exento="0,5")
        self.assertTrue(comp.editados)
        self.assertEqual(comp.monto_total, D(1000000))

    def test_factores_editados_que_no_suman_uno(self, _):
        form, _, comp = self._guardar_tras_calcular(factor_afecto="0,5")
        self.assertIsNone(comp)
        self.assertIn("deben sumar 1", form.errores_composicion["factor_exento"])
        self.assertEqual(form.pestana, "factores")

    def test_montos_cambiados_sin_recalcular(self, _):
        form, _, comp = self._guardar_tras_calcular(monto_total="2.000.000")
        self.assertIsNone(comp)
        self.assertEqual(form.errores_composicion["monto_total"],
                         "Los montos cambiaron después de calcular. Presione «Calcular» nuevamente.")
        self.assertEqual(form.pestana, "montos")

    def test_factores_directos_validos_sin_montos(self, _):
        form = IngresoForm(con_factores())
        self.assertTrue(form.is_valid(), form.errors)
        comp = form.composicion()
        self.assertEqual((comp.factor_afecto, comp.factor_exento), (D("0.6"), D("0.4")))
        self.assertIsNone(comp.monto_total)  # D12: monto ausente
        self.assertFalse(comp.editados)

    def test_factores_directos_deben_sumar_uno(self, _):
        form = IngresoForm(con_factores(factor_exento="0,40000001"))
        self.assertIsNone(form.composicion())
        self.assertEqual(
            form.errores_composicion,
            {"factor_exento": "El factor afecto más el factor exento suman 1,00000001 y deben sumar 1."},
        )

    def test_factor_vacio_fuera_de_rango_y_formato(self, _):
        form = IngresoForm(con_factores(factor_afecto="", factor_exento="1,5"))
        self.assertIsNone(form.composicion())
        self.assertEqual(form.errores_composicion["factor_afecto"], "El campo «Factor afecto» es obligatorio.")
        self.assertEqual(form.errores_composicion["factor_exento"], "El campo «Factor exento» debe estar entre 0 y 1.")
        form = IngresoForm(con_factores(factor_afecto="x", factor_exento="0,1234567891"))
        self.assertIsNone(form.composicion())
        self.assertIn("debe ser un número decimal", form.errores_composicion["factor_afecto"])
        self.assertIn("hasta 8 decimales", form.errores_composicion["factor_exento"])

    def test_datos_basicos_obligatorios_con_mensaje_claro(self, _):
        form = IngresoForm(con_factores(instrumento="", mercado=""))
        self.assertFalse(form.is_valid())
        self.assertEqual(form.errors["instrumento"], ["El campo «Instrumento» es obligatorio."])
        self.assertEqual(form.errors["mercado"], ["El campo «Mercado» es obligatorio."])

    def test_ejercicio_y_mercado_fuera_de_lista(self, _):
        form = IngresoForm(con_factores(ejercicio="2030", mercado="ACC"))
        self.assertFalse(form.is_valid())
        self.assertIn("ejercicio", form.errors)
        self.assertIn("mercado", form.errors)

    def test_datos_basicos_por_defecto(self, _):
        form = IngresoForm(con_factores(instrumento="  Acción   Banco Andino "))
        self.assertTrue(form.is_valid())
        datos = form.datos_basicos()
        self.assertEqual(datos.instrumento, "Acción Banco Andino")
        self.assertEqual(datos.descripcion, "Acción Banco Andino")
        self.assertEqual(datos.valor_historico, D(0))
        self.assertEqual(datos.numero_dividendo, 0)
        self.assertIsNotNone(datos.fecha_pago)
