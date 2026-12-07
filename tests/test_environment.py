import os
from unittest.mock import patch

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase

from config.environment import env_bool, env_list, env_positive_int, secret_key


class EnvironmentTests(SimpleTestCase):
    def test_rejects_missing_secret(self):
        with patch.dict(os.environ, {"DJANGO_SECRET_KEY": ""}):
            with self.assertRaises(ImproperlyConfigured):
                secret_key()

    def test_rejects_invalid_boolean_instead_of_enabling_debug(self):
        with patch.dict(os.environ, {"DJANGO_DEBUG": "tru"}):
            with self.assertRaises(ImproperlyConfigured):
                env_bool("DJANGO_DEBUG")

    def test_false_does_not_enable_debug(self):
        with patch.dict(os.environ, {"DJANGO_DEBUG": "false"}):
            self.assertFalse(env_bool("DJANGO_DEBUG"))

    def test_rejects_invalid_timeout(self):
        for value in ("0", "-1", "abc"):
            with self.subTest(value=value), patch.dict(os.environ, {"TIMEOUT": value}):
                with self.assertRaises(ImproperlyConfigured):
                    env_positive_int("TIMEOUT", 3000)

    def test_host_lists_ignore_empty_values(self):
        with patch.dict(os.environ, {"HOSTS": " localhost, ,127.0.0.1 "}):
            self.assertEqual(env_list("HOSTS"), ["localhost", "127.0.0.1"])
