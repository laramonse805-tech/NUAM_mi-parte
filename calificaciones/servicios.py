"""CalificacionService: operaciones sobre calificaciones (RN03, RN04, RN06, RN07).

El corredor se toma siempre del usuario autenticado, nunca de datos del formulario.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Max
from django.utils import timezone

from auditoria import servicios as auditoria
from auditoria.models import LogOperacion
from catalogo.factores import NUMEROS
from catalogo.models import Factor
from cuentas.models import INGRESAR
from calificaciones.models import (
    Calificacion,
    CalificacionValor,
    Estado,
    MetodoIngreso,
    Origen,
)

SECUENCIA_MANUAL_MINIMA = 10001  # HU02 escenario 3: secuencia superior a 10.000
REINTENTOS_SECUENCIA = 3


@dataclass
class DatosBasicos:
    """Datos básicos. El ingreso manual (prototipo) solo pide ejercicio, mercado e
    instrumento; el resto toma valores por defecto (decisión 2026-12-07):
    fecha de pago = hoy, descripción = instrumento, valor histórico = 0."""

    ejercicio: int
    mercado: str
    instrumento: str
    fecha_pago: date | None = None
    numero_dividendo: int = 0
    valor_historico: Decimal = Decimal(0)
    descripcion: str = ""
    isfut: bool = False
    factor_actualizacion: Decimal = Decimal(0)
    no_inscrito: bool = False

    def __post_init__(self):
        if self.fecha_pago is None:
            self.fecha_pago = timezone.localdate()
        if not self.descripcion:
            self.descripcion = self.instrumento


@dataclass
class Composicion:
    """Composición tributaria del ingreso manual."""

    factor_afecto: Decimal
    factor_exento: Decimal
    # Montos None cuando se ingresaron factores directos (D12: ausentes).
    monto_total: Decimal | None = None
    monto_afecto: Decimal | None = None
    monto_exento: Decimal | None = None
    editados: bool = False  # factores calculados y luego modificados a mano


def _siguiente_secuencia(corredor, datos: DatosBasicos) -> int:
    maxima = (
        Calificacion.objects.filter(
            corredor=corredor,
            ejercicio=datos.ejercicio,
            mercado=datos.mercado,
            instrumento=datos.instrumento,
            fecha_pago=datos.fecha_pago,
        ).aggregate(m=Max("secuencia"))["m"]
    )
    return max(SECUENCIA_MANUAL_MINIMA, (maxima or 0) + 1)


def _texto(valor):
    return None if valor is None else f"{valor:f}"


def _factor(valor):
    """Factor con sus 8 decimales, igual que en la base de datos."""
    return None if valor is None else f"{Decimal(valor):.8f}"


def instantanea(calificacion: Calificacion, valores) -> dict:
    """Valores serializables para el log (HU11 escenario 1)."""
    return {
        "llave": calificacion.llave(),
        "ejercicio": calificacion.ejercicio,
        "mercado": calificacion.mercado,
        "instrumento": calificacion.instrumento,
        "fecha_pago": calificacion.fecha_pago.isoformat(),
        "secuencia": calificacion.secuencia,
        "numero_dividendo": calificacion.numero_dividendo,
        "valor_historico": _texto(calificacion.valor_historico),
        "descripcion": calificacion.descripcion,
        "isfut": calificacion.isfut,
        "factor_actualizacion": _texto(calificacion.factor_actualizacion),
        "no_inscrito": calificacion.no_inscrito,
        "estado": calificacion.estado,
        "version": calificacion.version,
        "base_calculo": _texto(calificacion.base_calculo),
        "monto_total": _texto(calificacion.monto_total),
        "monto_afecto": _texto(calificacion.monto_afecto),
        "monto_exento": _texto(calificacion.monto_exento),
        "factor_afecto": _factor(calificacion.factor_afecto),
        "factor_exento": _factor(calificacion.factor_exento),
        "factores_editados": calificacion.factores_editados,
        "factores": {str(v.factor_id): _factor(v.valor_factor) for v in valores},
        "montos": {str(v.factor_id): _texto(v.monto) for v in valores if v.monto is not None},
        "editados": sorted(v.factor_id for v in valores if v.editado_manual),
    }


def ingresar(usuario, datos: DatosBasicos, composicion: Composicion) -> Calificacion:
    """Graba la calificación completa y su log en una sola transacción (RN05, RN06)."""
    if not usuario.is_authenticated or not usuario.tiene_permiso(INGRESAR) or usuario.corredor_id is None:
        raise PermissionDenied("No tiene permiso para ingresar calificaciones.")

    catalogo = {f.n_factor: f for f in Factor.objects.filter(n_factor__in=NUMEROS)}
    for intento in range(REINTENTOS_SECUENCIA):
        try:
            with transaction.atomic():
                calificacion = Calificacion.objects.create(
                    corredor=usuario.corredor,
                    origen=Origen.CORREDOR,
                    metodo_ingreso=MetodoIngreso.MANUAL,
                    ejercicio=datos.ejercicio,
                    mercado=datos.mercado,
                    instrumento=datos.instrumento,
                    fecha_pago=datos.fecha_pago,
                    secuencia=_siguiente_secuencia(usuario.corredor, datos),
                    numero_dividendo=datos.numero_dividendo,
                    valor_historico=datos.valor_historico,
                    descripcion=datos.descripcion,
                    isfut=datos.isfut,
                    factor_actualizacion=datos.factor_actualizacion,
                    no_inscrito=datos.no_inscrito,
                    estado=Estado.VIGENTE,
                    version=1,
                    base_calculo=composicion.monto_total,
                    monto_total=composicion.monto_total,
                    monto_afecto=composicion.monto_afecto,
                    monto_exento=composicion.monto_exento,
                    factor_afecto=composicion.factor_afecto,
                    factor_exento=composicion.factor_exento,
                    factores_editados=composicion.editados,
                )
                # Factores 8 a 37 del ER: se guardan por detrás, sin dato (NULL),
                # hasta que nuam defina cómo se reparten afecto y exento (D02, D08).
                valores = [CalificacionValor(calificacion=calificacion, factor=catalogo[n]) for n in NUMEROS]
                CalificacionValor.objects.bulk_create(valores)
                auditoria.registrar(
                    usuario=usuario,
                    operacion=LogOperacion.Operacion.CREAR,
                    calificacion=calificacion,
                    metodo_ingreso=MetodoIngreso.MANUAL,
                    valores_nuevos=instantanea(calificacion, valores),
                )
                return calificacion
        except IntegrityError:
            # Otro usuario tomó la misma secuencia al mismo tiempo: recalcular.
            if intento == REINTENTOS_SECUENCIA - 1:
                raise
    raise AssertionError("inalcanzable")
