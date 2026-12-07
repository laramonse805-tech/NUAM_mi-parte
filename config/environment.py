"""Lectura estricta de configuración, sin secretos predeterminados."""

import os

from django.core.exceptions import ImproperlyConfigured


def env_bool(name, default=False):
    value = os.getenv(name, str(default)).strip().lower()
    if value in {"true", "1"}:
        return True
    if value in {"false", "0"}:
        return False
    raise ImproperlyConfigured(f"{name} debe ser true o false.")


def env_positive_int(name, default):
    try:
        value = int(os.getenv(name, str(default)))
    except ValueError as exc:
        raise ImproperlyConfigured(f"{name} debe ser un entero positivo.") from exc
    if value <= 0:
        raise ImproperlyConfigured(f"{name} debe ser un entero positivo.")
    return value


def env_list(name, default=""):
    return [item.strip() for item in os.getenv(name, default).split(",") if item.strip()]


def secret_key():
    value = os.getenv("DJANGO_SECRET_KEY", "")
    if len(value) < 50:
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY debe contener al menos 50 caracteres; "
            "ejecuta python scripts/init_env.py."
        )
    return value
