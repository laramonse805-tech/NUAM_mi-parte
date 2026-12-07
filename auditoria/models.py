"""LOG_OPERACION del diagrama ER. Solo inserción (HU11 escenario 3, RNF07).

La consulta con filtros y el refuerzo con privilegios Oracle se completan en la
Segunda Parte. Aquí se garantiza que la aplicación no puede editar ni borrar filas.
"""

from django.conf import settings
from django.db import models


class LogInmutableError(Exception):
    pass


class LogOperacion(models.Model):
    class Operacion(models.TextChoices):
        CREAR = "CREAR", "Ingreso"
        MODIFICAR = "MODIFICAR", "Modificación"
        ANULAR = "ANULAR", "Anulación"
        CARGAR = "CARGAR", "Carga de archivo"

    corredor = models.ForeignKey(
        "cuentas.Corredor", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    fecha_hora = models.DateTimeField(auto_now_add=True)
    operacion = models.CharField(max_length=10, choices=Operacion.choices)
    calificacion = models.ForeignKey(
        "calificaciones.Calificacion", null=True, blank=True, on_delete=models.PROTECT, related_name="logs"
    )
    metodo_ingreso = models.CharField(max_length=10)
    llave = models.CharField(max_length=120, blank=True, default="")
    instrumento = models.CharField(max_length=50, blank=True, default="")
    valores_anteriores = models.JSONField(null=True, blank=True)
    valores_nuevos = models.JSONField(null=True, blank=True)

    class Meta:
        db_table = "log_operacion"
        ordering = ["-fecha_hora", "-id"]
        indexes = [models.Index(fields=["corredor", "fecha_hora"], name="ix_log_corredor_fecha")]

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise LogInmutableError("El log de operaciones no se puede modificar.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise LogInmutableError("El log de operaciones no se puede eliminar.")
