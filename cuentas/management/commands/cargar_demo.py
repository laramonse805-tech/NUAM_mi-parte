"""Crea corredores y usuarios ficticios del prototipo. Solo para desarrollo local.

Las contraseñas se generan al azar y se muestran una sola vez; nunca se guardan
en el repositorio. Volver a ejecutarlo no duplica registros ni cambia contraseñas,
salvo con --restablecer.
"""

import secrets

from django.core.management.base import BaseCommand
from django.db import transaction

from cuentas.models import Corredor, Usuario

USUARIOS = [
    ("camila", "Camila", "Rojas", Usuario.Rol.OPERADOR, "Andes Capital"),
    ("tomas", "Tomás", "Herrera", Usuario.Rol.REVISION, "Andes Capital"),
    ("francisca", "Francisca", "Soto", Usuario.Rol.OPERADOR, "Patagonia Valores"),
    ("diego", "Diego", "Fuentes", Usuario.Rol.REVISION, "Litoral Corredores"),
    ("valentina", "Valentina", "Muñoz", Usuario.Rol.ADMIN, None),
]


class Command(BaseCommand):
    help = "Crea corredores y usuarios de demostración (datos ficticios)."

    def add_arguments(self, parser):
        parser.add_argument("--restablecer", action="store_true", help="Genera contraseñas nuevas.")

    @transaction.atomic
    def handle(self, *args, restablecer=False, **options):
        corredores = {
            nombre: Corredor.objects.get_or_create(nombre=nombre)[0]
            for nombre in {u[4] for u in USUARIOS if u[4]}
        }
        for username, nombre, apellido, rol, corredor in USUARIOS:
            usuario, creado = Usuario.objects.get_or_create(
                username=username,
                defaults={"first_name": nombre, "last_name": apellido, "rol": rol,
                          "corredor": corredores.get(corredor)},
            )
            if creado or restablecer:
                clave = secrets.token_urlsafe(9)
                usuario.set_password(clave)
                usuario.save(update_fields=["password"])
                self.stdout.write(f"{username:<10} {rol:<9} {corredor or '-':<20} contraseña: {clave}")
            else:
                self.stdout.write(f"{username:<10} ya existe (use --restablecer para nueva contraseña)")
