"""Carga el catálogo documental de factores 8 a 37 (D02/D08 pendientes de validar)."""

from django.db import migrations

from catalogo.factores import FACTORES, VERSION_REGLA


def cargar(apps, schema_editor):
    Factor = apps.get_model("catalogo", "Factor")
    for f in FACTORES:
        Factor.objects.update_or_create(
            n_factor=f.numero,
            defaults={
                "columna_excel": f.columna_excel,
                "concepto": f.concepto,
                "grupo": f.grupo,
                "tiene_formula": f.tiene_formula,
                "version_regla": VERSION_REGLA,
            },
        )


def quitar(apps, schema_editor):
    apps.get_model("catalogo", "Factor").objects.filter(n_factor__gte=8, n_factor__lte=37).delete()


class Migration(migrations.Migration):
    dependencies = [("catalogo", "0001_initial")]
    operations = [migrations.RunPython(cargar, quitar)]
