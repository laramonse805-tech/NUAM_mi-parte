"""Ingreso manual contra Oracle: grabado, log en la misma transacción y permisos.

Requiere Oracle configurado en .env. Ejecutar con:
    manage.py test tests.integracion --settings=tests.settings --tag=oracle
"""

from datetime import date
from decimal import Decimal as D
from unittest import mock

from django.core.exceptions import PermissionDenied
from django.test import TestCase, tag
from django.urls import reverse
from django.utils import timezone

from auditoria.models import LogInmutableError, LogOperacion
from calificaciones import servicios
from calificaciones.models import Calificacion, CalificacionValor
from calificaciones.servicios import Composicion, DatosBasicos
from cuentas.models import Corredor, Usuario


def datos(**cambios):
    base = dict(ejercicio=2025, mercado="RV", instrumento="Acción Banco Andino", fecha_pago=date(2025, 4, 15))
    base.update(cambios)
    return DatosBasicos(**base)


def composicion_directa():
    return Composicion(factor_afecto=D("0.6"), factor_exento=D("0.4"))


@tag("oracle")
class IngresoServicioTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.andes = Corredor.objects.create(nombre="Andes Capital")
        cls.operador = Usuario.objects.create_user("camila", password="x", rol="OPERADOR", corredor=cls.andes)
        cls.revision = Usuario.objects.create_user("tomas", password="x", rol="REVISION", corredor=cls.andes)
        cls.admin = Usuario.objects.create_user("valentina", password="x", rol="ADMIN")

    def test_graba_calificacion_factores_y_log(self):
        cal = servicios.ingresar(self.operador, datos(), composicion_directa())
        cal.refresh_from_db()
        self.assertEqual(cal.corredor, self.andes)
        self.assertEqual(cal.origen_texto, "Corredor – manual")
        self.assertEqual(cal.secuencia, 10001)
        self.assertEqual((cal.factor_afecto, cal.factor_exento), (D("0.6"), D("0.4")))
        self.assertIsNone(cal.monto_total)  # factores directos: montos ausentes (D12)
        self.assertEqual(cal.descripcion, "Acción Banco Andino")
        self.assertEqual(cal.valor_historico, D(0))
        # Factores 8 a 37 del ER guardados por detrás, sin dato.
        self.assertEqual(CalificacionValor.objects.filter(calificacion=cal, valor_factor__isnull=True).count(), 30)
        log = LogOperacion.objects.get(calificacion=cal)
        self.assertEqual((log.operacion, log.usuario, log.corredor), ("CREAR", self.operador, self.andes))
        self.assertIsNone(log.valores_anteriores)
        self.assertEqual(log.valores_nuevos["factor_afecto"], "0.60000000")

    def test_graba_montos_desde_el_calculo(self):
        comp = Composicion(factor_afecto=D("0.522774"), factor_exento=D("0.477226"),
                           monto_total=D(1000000), monto_afecto=D(522774), monto_exento=D(477226))
        cal = servicios.ingresar(self.operador, datos(), comp)
        cal.refresh_from_db()
        self.assertEqual((cal.monto_total, cal.base_calculo), (D(1000000), D(1000000)))
        self.assertFalse(cal.factores_editados)

    def test_fecha_de_pago_por_defecto_hoy(self):
        cal = servicios.ingresar(self.operador, datos(fecha_pago=None), composicion_directa())
        self.assertEqual(cal.fecha_pago, timezone.localdate())

    def test_secuencia_incremental_mayor_a_10000(self):
        primera = servicios.ingresar(self.operador, datos(), composicion_directa())
        segunda = servicios.ingresar(self.operador, datos(), composicion_directa())
        self.assertEqual((primera.secuencia, segunda.secuencia), (10001, 10002))

    def test_si_falla_el_log_no_se_graba_la_calificacion(self):
        with mock.patch("calificaciones.servicios.auditoria.registrar", side_effect=RuntimeError("falla")):
            with self.assertRaises(RuntimeError):
                servicios.ingresar(self.operador, datos(), composicion_directa())
        self.assertFalse(Calificacion.objects.exists())
        self.assertFalse(CalificacionValor.objects.exists())

    def test_solo_el_operador_ingresa(self):
        for usuario in (self.revision, self.admin):
            with self.assertRaises(PermissionDenied):
                servicios.ingresar(usuario, datos(), composicion_directa())

    def test_log_no_se_modifica_ni_elimina(self):
        cal = servicios.ingresar(self.operador, datos(), composicion_directa())
        log = LogOperacion.objects.get(calificacion=cal)
        log.instrumento = "otro"
        with self.assertRaises(LogInmutableError):
            log.save()
        with self.assertRaises(LogInmutableError):
            log.delete()


@tag("oracle")
class IngresoVistaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.andes = Corredor.objects.create(nombre="Andes Capital")
        cls.operador = Usuario.objects.create_user(
            "camila", password="x", rol="OPERADOR", corredor=cls.andes, first_name="Camila", last_name="Rojas"
        )
        cls.revision = Usuario.objects.create_user("tomas", password="x", rol="REVISION", corredor=cls.andes)

    def _post(self, **extra):
        data = {
            "ejercicio": "2025", "mercado": "RV", "instrumento": "Acción Banco Andino",
            "monto_total": "1.000.000", "monto_afecto": "522.774", "monto_exento": "477.226",
        }
        data.update(extra)
        return self.client.post(reverse("calificaciones:ingreso"), data)

    def test_requiere_sesion(self):
        resp = self.client.get(reverse("calificaciones:ingreso"))
        self.assertEqual(resp.status_code, 302)

    def test_revision_no_accede_al_ingreso(self):
        self.client.force_login(self.revision)
        self.assertEqual(self.client.get(reverse("calificaciones:ingreso")).status_code, 403)

    def test_calcular_y_guardar(self):
        self.client.force_login(self.operador)
        resp = self._post(accion="calcular")
        self.assertContains(resp, 'value="0,52277400"')
        form = resp.context["form"]
        resp = self._post(accion="guardar", **form.valores, montos_calculados=form.firma)
        self.assertRedirects(resp, reverse("calificaciones:lista"))
        cal = Calificacion.objects.get()
        self.assertEqual((cal.monto_total, cal.factor_afecto), (D(1000000), D("0.522774")))
        resp = self.client.get(reverse("calificaciones:lista"))
        self.assertContains(resp, "Acción Banco Andino")
        self.assertContains(resp, "0,52277400")
        self.assertContains(resp, "0,47722600")

    def test_errores_se_muestran_y_no_graba(self):
        self.client.force_login(self.operador)
        resp = self._post(accion="guardar", instrumento="", factor_afecto="0,6", factor_exento="0,40000001")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "El campo «Instrumento» es obligatorio.")
        self.assertContains(resp, "deben sumar 1")
        self.assertFalse(Calificacion.objects.exists())
