"""CALIFICACION y CALIFICACION_VALOR del diagrama ER (Informe Eval 2, sección 4)."""

from django.db import models
from django.db.models import Exists, OuterRef, Q

from cuentas.models import Corredor


class Mercado(models.TextChoices):
    # Opciones del prototipo (mockup). Reemplazan ACC/CFI/FMU de los documentos
    # por decisión del equipo (2026-12-07); D05 sigue pendiente con nuam.
    RENTA_VARIABLE = "RV", "Renta variable"
    FONDOS = "FON", "Fondos"


class Origen(models.TextChoices):
    BOLSA = "BOLSA", "Bolsa"
    CORREDOR = "CORREDOR", "Corredor"


class MetodoIngreso(models.TextChoices):
    MANUAL = "MANUAL", "Manual"
    ARCHIVO = "ARCHIVO", "Archivo"
    SISTEMA = "SISTEMA", "Sistema"


class Estado(models.TextChoices):
    VIGENTE = "VIGENTE", "Vigente"
    ANULADA = "ANULADA", "Anulada"


class CalificacionQuerySet(models.QuerySet):
    def vigentes_para(self, corredor: Corredor):
        """Lo que ve un corredor (RN03, RN04, HU10): sus versiones locales vigentes
        y las de Bolsa que no tengan una versión local vigente con la misma llave.
        Nunca incluye datos de otro corredor."""
        local_misma_llave = Calificacion.objects.filter(
            corredor=corredor,
            estado=Estado.VIGENTE,
            ejercicio=OuterRef("ejercicio"),
            mercado=OuterRef("mercado"),
            instrumento=OuterRef("instrumento"),
            fecha_pago=OuterRef("fecha_pago"),
            secuencia=OuterRef("secuencia"),
        )
        return self.filter(estado=Estado.VIGENTE).filter(
            Q(corredor=corredor) | (Q(corredor__isnull=True) & ~Exists(local_misma_llave))
        )


class Calificacion(models.Model):
    # NULL = calificación de Bolsa (origen Sistema); la aplicación no la modifica.
    corredor = models.ForeignKey(
        Corredor, null=True, blank=True, on_delete=models.PROTECT, related_name="calificaciones"
    )
    origen = models.CharField(max_length=10, choices=Origen.choices)
    metodo_ingreso = models.CharField(max_length=10, choices=MetodoIngreso.choices)

    ejercicio = models.PositiveSmallIntegerField()
    mercado = models.CharField(max_length=3, choices=Mercado.choices)
    instrumento = models.CharField(max_length=50)
    fecha_pago = models.DateField()
    secuencia = models.BigIntegerField()
    numero_dividendo = models.BigIntegerField(default=0)
    tipo_sociedad = models.CharField(
        max_length=1, null=True, blank=True, choices=[("A", "Abierta"), ("C", "Cerrada")]
    )
    valor_historico = models.DecimalField(max_digits=14, decimal_places=4)
    # Largo pendiente (D07); 200 es una propuesta.
    descripcion = models.CharField(max_length=200)
    isfut = models.BooleanField(default=False)
    factor_actualizacion = models.DecimalField(max_digits=9, decimal_places=8, default=0)
    no_inscrito = models.BooleanField(default=False)

    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.VIGENTE)
    version = models.PositiveIntegerField(default=1)
    # Base del cálculo (monto total en el ingreso manual); NULL con factores directos.
    base_calculo = models.DecimalField(max_digits=20, decimal_places=4, null=True, blank=True)

    # Composición simple del ingreso manual (prototipo): montos en CLP y factores.
    # Montos NULL = ausentes (D12): se ingresaron factores directos.
    # Factores NULL solo en registros que no vienen del ingreso manual.
    monto_total = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    monto_afecto = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    monto_exento = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    factor_afecto = models.DecimalField(max_digits=9, decimal_places=8, null=True, blank=True)
    factor_exento = models.DecimalField(max_digits=9, decimal_places=8, null=True, blank=True)
    factores_editados = models.BooleanField(default=False)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    objects = CalificacionQuerySet.as_manager()

    class Meta:
        db_table = "calificacion"
        ordering = ["-actualizado_en", "instrumento"]
        constraints = [
            # Llave de HU09: corredor + ejercicio + mercado + instrumento + fecha de pago + secuencia.
            models.UniqueConstraint(
                fields=["corredor", "ejercicio", "mercado", "instrumento", "fecha_pago", "secuencia"],
                name="uq_calificacion_llave",
            ),
            models.CheckConstraint(
                condition=(Q(origen="BOLSA") & Q(corredor__isnull=True))
                | (Q(origen="CORREDOR") & Q(corredor__isnull=False)),
                name="ck_calif_origen_corredor",  # <= 30 caracteres por compatibilidad Oracle
            ),
            models.CheckConstraint(
                condition=Q(factor_actualizacion__gte=0, factor_actualizacion__lte=1),
                name="ck_calificacion_factor_act",
            ),
            models.CheckConstraint(
                condition=Q(factor_afecto__isnull=True) | Q(factor_afecto__gte=0, factor_afecto__lte=1),
                name="ck_calif_factor_afecto",
            ),
            models.CheckConstraint(
                condition=Q(factor_exento__isnull=True) | Q(factor_exento__gte=0, factor_exento__lte=1),
                name="ck_calif_factor_exento",
            ),
            models.CheckConstraint(
                condition=(Q(monto_total__isnull=True) | Q(monto_total__gt=0))
                & (Q(monto_afecto__isnull=True) | Q(monto_afecto__gte=0))
                & (Q(monto_exento__isnull=True) | Q(monto_exento__gte=0)),
                name="ck_calif_montos",
            ),
        ]
        indexes = [models.Index(fields=["corredor", "ejercicio", "mercado"], name="ix_calif_corredor_ej")]

    def __str__(self):
        return f"{self.instrumento} · {self.ejercicio} · {self.secuencia}"

    @property
    def es_local(self) -> bool:
        return self.corredor_id is not None

    @property
    def origen_texto(self) -> str:
        """Etiqueta del glosario: «Corredor – manual», «Corredor – archivo» o «Sistema»."""
        if self.origen == Origen.BOLSA:
            return "Sistema"
        return f"Corredor – {self.get_metodo_ingreso_display().lower()}"

    def llave(self) -> str:
        return (
            f"{self.ejercicio}|{self.mercado}|{self.instrumento}|"
            f"{self.fecha_pago:%d-%m-%Y}|{self.secuencia}"
        )


class CalificacionValor(models.Model):
    calificacion = models.ForeignKey(Calificacion, on_delete=models.CASCADE, related_name="valores")
    factor = models.ForeignKey("catalogo.Factor", on_delete=models.PROTECT, db_column="n_factor")
    # NULL = monto ausente (D12 del ER): factores directos o campos 34 a 37.
    monto = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    # NULL = sin dato (solo admitido en 34 a 37).
    valor_factor = models.DecimalField(max_digits=9, decimal_places=8, null=True, blank=True)
    editado_manual = models.BooleanField(default=False)

    class Meta:
        db_table = "calificacion_valor"
        ordering = ["factor_id"]
        constraints = [
            models.UniqueConstraint(fields=["calificacion", "factor"], name="uq_calif_valor_factor"),
            models.CheckConstraint(
                condition=Q(valor_factor__isnull=True) | Q(valor_factor__gte=0, valor_factor__lte=1),
                name="ck_calif_valor_rango",
            ),
            models.CheckConstraint(
                condition=Q(monto__isnull=True) | Q(monto__gte=0), name="ck_calif_valor_monto"
            ),
        ]
