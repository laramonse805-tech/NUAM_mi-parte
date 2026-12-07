"""FACTOR del diagrama ER: catálogo de los factores 8 a 37."""

from django.db import models


class Factor(models.Model):
    n_factor = models.PositiveSmallIntegerField(primary_key=True)
    columna_excel = models.CharField(max_length=3)
    concepto = models.CharField(max_length=200)
    grupo = models.CharField(max_length=80)
    tiene_formula = models.BooleanField()
    version_regla = models.CharField(max_length=60)

    class Meta:
        db_table = "factor"
        ordering = ["n_factor"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(n_factor__gte=8, n_factor__lte=37), name="ck_factor_rango_8_37"
            )
        ]

    def __str__(self):
        return f"{self.n_factor} · {self.concepto}"
