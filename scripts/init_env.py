"""Genera secretos locales sin imprimirlos y nunca sobrescribe un .env existente."""

import secrets
from pathlib import Path


def create_env(project_dir):
    template = (project_dir / ".env.example").read_text(encoding="utf-8")
    for name in ("DJANGO_SECRET_KEY", "MONGO_ROOT_PASSWORD", "MONGO_APP_PASSWORD"):
        template = template.replace(f"{name}=\n", f"{name}={secrets.token_urlsafe(48)}\n")
    target = project_dir / ".env"
    with target.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(template)
    # En Windows la protección depende de las ACL de la carpeta del usuario.
    target.chmod(0o600)
    return target


if __name__ == "__main__":
    try:
        create_env(Path(__file__).resolve().parent.parent)
    except FileExistsError:
        raise SystemExit(".env ya existe; se conserva sin cambios.")
    print(".env creado. Configura ORACLE_USER, ORACLE_PASSWORD y ORACLE_DSN localmente.")
