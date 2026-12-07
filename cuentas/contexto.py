"""Menú lateral por rol, igual a la navegación del prototipo (Canva, capturas 1-23)."""

from django.urls import reverse

from cuentas.models import ANULAR, CARGAR, CONSULTAR, HISTORICO, INGRESAR, VER_LOG

_MENU = [
    # (clave, texto, nombre de url, ícono, permiso requerido o None)
    ("inicio", "Inicio", "inicio", "inicio", None),
    ("calificaciones", "Calificaciones", "calificaciones:lista", "filtro", CONSULTAR),
    ("ingreso", "Ingreso manual", "calificaciones:ingreso", "editar", INGRESAR),
    ("carga", "Carga masiva", "pendiente-carga", "subir", CARGAR),
    ("historico", "Histórico", "pendiente-historico", "historial", HISTORICO),
    ("log", "Registro de cambios", "pendiente-log", "registro", VER_LOG),
]


def menu(request):
    usuario = getattr(request, "user", None)
    if usuario is None or not usuario.is_authenticated:
        return {}
    items = [
        {"clave": clave, "texto": texto, "url": reverse(url), "icono": icono}
        for clave, texto, url, icono, permiso in _MENU
        if permiso is None or usuario.tiene_permiso(permiso)
    ]
    return {"menu_items": items, "PERMISO_ANULAR": usuario.tiene_permiso(ANULAR)}
