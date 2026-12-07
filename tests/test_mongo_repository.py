import secrets
from unittest.mock import patch

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, override_settings
from pymongo.errors import ServerSelectionTimeoutError

from cargas.repositories.mongo import MongoValidationReportRepository


def mongo_config():
    return {
        "HOST": "mongo",
        "PORT": 27017,
        "DATABASE": "test_validaciones",
        "USER": "test_app",
        "PASSWORD": secrets.token_urlsafe(32),
        "TIMEOUT_MS": 1000,
    }


class MongoRepositoryTests(SimpleTestCase):
    def test_uses_app_user_and_database_authentication(self):
        config = mongo_config()
        with override_settings(MONGO=config), patch("cargas.repositories.mongo.MongoClient") as client:
            with MongoValidationReportRepository() as repository:
                repository.check_connection()
            kwargs = client.call_args.kwargs
            self.assertEqual(kwargs["username"], config["USER"])
            self.assertEqual(kwargs["password"], config["PASSWORD"])
            self.assertEqual(kwargs["authSource"], config["DATABASE"])
            self.assertEqual(kwargs["serverSelectionTimeoutMS"], 1000)
            self.assertFalse(kwargs["connect"])
            client.return_value.__getitem__.return_value.command.assert_called_once_with("ping")
            client.return_value.close.assert_called_once()

    def test_closes_connection_on_error(self):
        with override_settings(MONGO=mongo_config()), patch("cargas.repositories.mongo.MongoClient") as client:
            client.return_value.__getitem__.return_value.command.side_effect = ServerSelectionTimeoutError("offline")
            with self.assertRaises(ServerSelectionTimeoutError):
                with MongoValidationReportRepository() as repository:
                    repository.check_connection()
            client.return_value.close.assert_called_once()

    def test_missing_password_fails_before_creating_client(self):
        config = mongo_config()
        config["PASSWORD"] = ""
        with override_settings(MONGO=config), patch("cargas.repositories.mongo.MongoClient") as client:
            with self.assertRaises(ImproperlyConfigured):
                MongoValidationReportRepository()
            client.assert_not_called()
