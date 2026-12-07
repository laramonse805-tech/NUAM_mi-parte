"""Solo para ver la aplicación en el equipo propio, sin Oracle.

Uso: manage.py runserver --settings=config.settings_local
Usa un archivo SQLite local (local.sqlite3, excluido de Git). Oracle sigue siendo
la base del proyecto: esta configuración no se usa en pruebas ni en Docker.
"""

from config.settings import *  # noqa: F401,F403
from config.settings import BASE_DIR

DEBUG = True
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "local.sqlite3",
    }
}
