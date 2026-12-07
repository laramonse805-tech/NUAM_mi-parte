"""CORREDOR y USUARIO del diagrama ER. Roles preliminares (D05; D11 en el ER)."""

from django.contrib.auth.models import AbstractUser
from django.db import models


class Corredor(models.Model):
    nombre = models.CharField(max_length=100, unique=True)

    class Meta:
        db_table = "corredor"
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class Usuario(AbstractUser):
    class Rol(models.TextChoices):
        OPERADOR = "OPERADOR", "Operador"
        REVISION = "REVISION", "Revisión"
        ADMIN = "ADMIN", "Administrador"

    rol = models.CharField(max_length=10, choices=Rol.choices, default=Rol.OPERADOR)
    # El administrador no pertenece a un corredor; operador y revisión siempre sí.
    corredor = models.ForeignKey(
        Corredor, null=True, blank=True, on_delete=models.PROTECT, related_name="usuarios"
    )

    class Meta:
        db_table = "usuario"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(rol="ADMIN") | models.Q(corredor__isnull=False),
                name="ck_usuario_corredor_por_rol",
            )
        ]

    @property
    def es_operador(self) -> bool:
        return self.rol == self.Rol.OPERADOR

    @property
    def es_revision(self) -> bool:
        return self.rol == self.Rol.REVISION

    @property
    def es_admin(self) -> bool:
        return self.rol == self.Rol.ADMIN

    @property
    def iniciales(self) -> str:
        partes = [p for p in (self.first_name, self.last_name) if p]
        return "".join(p[0] for p in partes).upper() or self.username[:2].upper()

    def tiene_permiso(self, operacion: str) -> bool:
        """Matriz de permisos propuesta (D05), igual a la navegación del prototipo."""
        return operacion in PERMISOS.get(self.rol, frozenset())

    def __str__(self):
        return self.get_full_name() or self.username


INGRESAR = "ingresar"
CONSULTAR = "consultar"
CARGAR = "cargar"
MODIFICAR = "modificar"
ANULAR = "anular"
HISTORICO = "historico"
VER_LOG = "ver_log"
VER_LOG_GLOBAL = "ver_log_global"

PERMISOS = {
    Usuario.Rol.OPERADOR: frozenset({CONSULTAR, INGRESAR, CARGAR}),
    Usuario.Rol.REVISION: frozenset({CONSULTAR, MODIFICAR, ANULAR, HISTORICO, VER_LOG}),
    Usuario.Rol.ADMIN: frozenset({VER_LOG, VER_LOG_GLOBAL}),
}
