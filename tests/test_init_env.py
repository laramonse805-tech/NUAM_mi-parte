import tempfile
from pathlib import Path

from django.test import SimpleTestCase

from scripts.init_env import create_env


class InitEnvTests(SimpleTestCase):
    def test_generates_separate_secrets_and_does_not_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            (project / ".env.example").write_text(
                "DJANGO_SECRET_KEY=\nMONGO_ROOT_PASSWORD=\nMONGO_APP_PASSWORD=\nORACLE_PASSWORD=\n",
                encoding="utf-8",
            )
            target = create_env(project)
            original = target.read_text(encoding="utf-8")
            values = dict(line.split("=", 1) for line in original.splitlines())
            secrets = [values[key] for key in ("DJANGO_SECRET_KEY", "MONGO_ROOT_PASSWORD", "MONGO_APP_PASSWORD")]
            self.assertTrue(all(len(value) >= 50 for value in secrets))
            self.assertEqual(len(set(secrets)), 3)
            self.assertEqual(values["ORACLE_PASSWORD"], "")
            with self.assertRaises(FileExistsError):
                create_env(project)
            self.assertEqual(target.read_text(encoding="utf-8"), original)
