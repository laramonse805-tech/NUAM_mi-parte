import json
from io import StringIO
from unittest.mock import MagicMock, patch

from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import DatabaseError
from django.test import SimpleTestCase
from pymongo.errors import ServerSelectionTimeoutError

from cargas.management.commands.check_connections import check_mongo, check_oracle

MODULE = "cargas.management.commands.check_connections"


class ConnectionCommandTests(SimpleTestCase):
    def test_success_for_both_databases(self):
        output = StringIO()
        with patch(f"{MODULE}.check_oracle"), patch(f"{MODULE}.check_mongo"):
            call_command("check_connections", as_json=True, stdout=output)
        self.assertEqual(json.loads(output.getvalue()), {"oracle": "ok", "mongo": "ok"})

    def test_failure_does_not_hide_other_database_or_leak_details(self):
        output = StringIO()
        with patch(f"{MODULE}.check_oracle", side_effect=DatabaseError("private-dsn")), patch(f"{MODULE}.check_mongo"):
            with self.assertRaises(CommandError) as error:
                call_command("check_connections", as_json=True, stdout=output)
        self.assertEqual(json.loads(output.getvalue()), {"oracle": "unavailable", "mongo": "ok"})
        self.assertNotIn("private-dsn", str(error.exception) + output.getvalue())

    def test_mongo_timeout_produces_nonzero_exit(self):
        with patch(f"{MODULE}.check_mongo", side_effect=ServerSelectionTimeoutError("private-data")):
            output = StringIO()
            with self.assertRaises(CommandError):
                call_command("check_connections", database="mongo", as_json=True, stdout=output)
        self.assertEqual(json.loads(output.getvalue()), {"mongo": "unavailable"})

    def test_selected_database_does_not_connect_to_the_other(self):
        with patch(f"{MODULE}.check_oracle") as oracle, patch(f"{MODULE}.check_mongo") as mongo:
            call_command("check_connections", database="mongo", stdout=StringIO())
            oracle.assert_not_called()
            mongo.assert_called_once()

    def test_reports_unconfigured_oracle(self):
        with patch(f"{MODULE}.check_oracle", side_effect=ImproperlyConfigured):
            output = StringIO()
            with self.assertRaises(CommandError):
                call_command("check_connections", database="oracle", as_json=True, stdout=output)
            self.assertEqual(json.loads(output.getvalue()), {"oracle": "not_configured"})

    def test_oracle_probe_is_read_only_and_closes_connection(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value.__enter__.return_value
        cursor.fetchone.return_value = (1,)
        database = {"NAME": "test-service", "USER": "test_user", "PASSWORD": "unused-test-value"}
        with patch(f"{MODULE}.settings") as settings, patch(f"{MODULE}.connections", {"default": connection}):
            settings.DATABASES = {"default": database}
            check_oracle()
        cursor.execute.assert_called_once_with("SELECT 1 FROM DUAL")
        connection.close.assert_called_once()

    def test_oracle_probe_closes_on_error(self):
        connection = MagicMock()
        connection.cursor.side_effect = DatabaseError("offline")
        database = {"NAME": "test-service", "USER": "test_user", "PASSWORD": "unused-test-value"}
        with patch(f"{MODULE}.settings") as settings, patch(f"{MODULE}.connections", {"default": connection}):
            settings.DATABASES = {"default": database}
            with self.assertRaises(DatabaseError):
                check_oracle()
        connection.close.assert_called_once()

    def test_mongo_probe_uses_repository_context(self):
        with patch(f"{MODULE}.MongoValidationReportRepository") as repository:
            check_mongo()
        repository.return_value.__enter__.return_value.check_connection.assert_called_once()
        repository.return_value.__exit__.assert_called_once()
