"""Frontera PyMongo para informes de validación. Fase 1: conexión únicamente.

No recibe consultas ni credenciales de peticiones. Las operaciones de informes
se implementarán en otra fase, exigiendo corredor desde la sesión autorizada.
"""

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from pymongo import MongoClient


class MongoValidationReportRepository:
    def __init__(self):
        config = settings.MONGO
        if not all(config[key] for key in ("HOST", "DATABASE", "USER", "PASSWORD")):
            raise ImproperlyConfigured("Configuración MongoDB incompleta.")
        self._client = MongoClient(
            host=config["HOST"],
            port=config["PORT"],
            username=config["USER"],
            password=config["PASSWORD"],
            authSource=config["DATABASE"],
            serverSelectionTimeoutMS=config["TIMEOUT_MS"],
            connectTimeoutMS=config["TIMEOUT_MS"],
            socketTimeoutMS=config["TIMEOUT_MS"],
            appname="nuam-validaciones",
            connect=False,
        )
        self._database = self._client[config["DATABASE"]]

    def check_connection(self):
        self._database.command("ping")

    def close(self):
        self._client.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
