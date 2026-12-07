"""AuditoriaService (RN05, RN08, HU11).

``registrar`` debe llamarse dentro de la misma transacción que el cambio: si la
inserción del log falla, la excepción revierte también la calificación.
"""

from django.db import transaction

from auditoria.models import LogOperacion


def registrar(*, usuario, operacion, calificacion, metodo_ingreso, valores_anteriores=None, valores_nuevos=None):
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("El log debe registrarse dentro de la transacción del cambio (RN08).")
    return LogOperacion.objects.create(
        corredor=calificacion.corredor,
        usuario=usuario,
        operacion=operacion,
        calificacion=calificacion,
        metodo_ingreso=metodo_ingreso,
        llave=calificacion.llave(),
        instrumento=calificacion.instrumento,
        valores_anteriores=valores_anteriores,
        valores_nuevos=valores_nuevos,
    )
