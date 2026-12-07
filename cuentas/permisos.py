"""Verificación de rol en el servidor (RN07): no basta con ocultar el menú."""

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def requiere_permiso(operacion):
    def decorador(vista):
        @login_required
        @wraps(vista)
        def envoltura(request, *args, **kwargs):
            if not request.user.tiene_permiso(operacion):
                raise PermissionDenied("No tiene permiso para esta operación.")
            return vista(request, *args, **kwargs)

        return envoltura

    return decorador
