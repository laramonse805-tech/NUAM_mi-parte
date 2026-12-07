"""Sondeos de solo lectura con salida segura para humanos o automatización."""

import json

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, connections
from pymongo.errors import PyMongoError

from cargas.repositories.mongo import MongoValidationReportRepository


def check_oracle():
    config = settings.DATABASES["default"]
    if not all(config[key] for key in ("NAME", "USER", "PASSWORD")):
        raise ImproperlyConfigured("Configuración Oracle incompleta.")
    connection = connections["default"]
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1 FROM DUAL")
            if cursor.fetchone() != (1,):
                raise DatabaseError("Respuesta de sondeo inesperada.")
    finally:
        connection.close()


def check_mongo():
    with MongoValidationReportRepository() as repository:
        repository.check_connection()


class Command(BaseCommand):
    help = "Comprueba Oracle y/o MongoDB sin escribir ni mostrar credenciales."

    def add_arguments(self, parser):
        parser.add_argument("--database", choices=("all", "oracle", "mongo"), default="all")
        parser.add_argument("--json", action="store_true", dest="as_json")

    def handle(self, *args, **options):
        checks = {"oracle": check_oracle, "mongo": check_mongo}
        selected = options["database"]
        if selected != "all":
            checks = {selected: checks[selected]}
        results = {}
        for name, check in checks.items():
            try:
                check()
            except ImproperlyConfigured:
                results[name] = "not_configured"
            except (DatabaseError, PyMongoError, OSError):
                # No volcar excepciones del driver: pueden contener DSN o datos internos.
                results[name] = "unavailable"
            else:
                results[name] = "ok"
        if options["as_json"]:
            self.stdout.write(json.dumps(results, sort_keys=True))
        else:
            for name, status in results.items():
                self.stdout.write(f"{name}: {status}")
        if any(status != "ok" for status in results.values()):
            raise CommandError("Hay conexiones pendientes; revisa .env y los servicios.")
