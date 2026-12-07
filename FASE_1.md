# Registro de entrega — fase 1

Fecha de revisión: 5 de diciembre de 2026, zona America/Punta_Arenas.

## Archivos creados

| Grupo | Archivos y propósito |
| --- | --- |
| Proyecto | `manage.py`, `config/settings.py`, `environment.py`, `urls.py`, `views.py`, `wsgi.py`. |
| Apps | `apps.py` y `__init__.py` para calificaciones, calculo, cargas, auditoria, cuentas y catalogo. |
| MongoDB | `cargas/repositories/mongo.py`: cliente PyMongo encapsulado, sondeo y cierre. |
| Diagnóstico | `cargas/management/commands/check_connections.py`: comprobación Oracle/MongoDB. |
| Contenedores | `Dockerfile`, `compose.yaml`, `docker/mongo/init-user.js`. |
| Configuración | `.env.example`, `.gitignore`, `.dockerignore`, `.gitattributes`. |
| Dependencias | `requirements.in` y `requirements.txt` con versiones exactas. |
| Herramientas | `scripts/init_env.py` y `scripts/check_compose.py`. |
| Pruebas | `tests/settings.py` y cinco módulos `test_*.py`, con 20 casos. |
| Documentación | `README.md` y este registro. |

Se parte de cero: no se modificaron archivos previos del grupo. Los documentos Word
y el prototipo permanecen sin cambios. El `.env` local generado para comprobaciones
se excluye del ZIP y del contexto de construcción de la imagen.

## Verificaciones realizadas

- Instalación de dependencias en un entorno virtual Python 3.14.7.
- `pip check`: sin incompatibilidades declaradas.
- `manage.py check --settings=tests.settings`: sin incidencias.
- Suite de 20 pruebas: aprobadas; sin crear bases ni acceder a Oracle.
- Validación del modelo Compose mediante `scripts/check_compose.py`: aprobada.
- Petición HTTP real a Django mediante WSGI: `/health/live/` respondió 200 y el JSON esperado.
- Driver Oracle: modo Thin y argumento de timeout disponibles.
- Sondeo Oracle sin credenciales: devuelve `not_configured` y código de error, como corresponde.

También se comprobaron los contenedores reales, con Docker Engine 29.7.2 y Compose 5.3.1:

- Imagen Django construida en Linux usando las dependencias fijadas.
- Las mismas 20 pruebas aprobadas dentro del contenedor; `pip check` sin incidencias.
- Django corre como UID 10001; no existe `/app/.env` en la imagen ni está disponible
  la contraseña administradora de MongoDB en el entorno web.
- Servicios web y MongoDB saludables; MongoDB sin puerto publicado al anfitrión.
- `check_connections --database mongo --json`: `{"mongo": "ok"}` con el usuario de aplicación.
- Petición al contenedor desde el anfitrión: HTTP 200 con el JSON esperado.
- Un documento ficticio persistió al reiniciar MongoDB. Se retiró únicamente ese
  documento después de comprobarlo.
- El usuario de aplicación no puede consultar la administración de usuarios de la base `admin`.

El puerto 8000 estaba ocupado en el equipo. Para esta ejecución se configuró el `.env`
local con `WEB_PORT=18000` y los orígenes CSRF correspondientes, sin detener el proceso
ajeno. La plantilla del ZIP conserva el puerto configurable 8000.

En este equipo, la comprobación puede abrirse en
<http://127.0.0.1:18000/health/live/> mientras los servicios estén iniciados.
Para detenerlos sin borrar volúmenes, ejecutar `docker compose down` desde la carpeta
del proyecto. El `.env` local ya está generado; no hace falta volver a crearlo.

## Cómo repetir las pruebas

Desde esta carpeta, después de generar `.env` y construir los servicios:

```powershell
python scripts/check_compose.py
docker compose exec web python manage.py check
docker compose exec web python manage.py test tests --settings=tests.settings -v 2
docker compose exec web python manage.py check_connections --database mongo
docker compose exec web python manage.py check_connections --database oracle
```

El README describe la alternativa nativa sin Docker, la configuración y la prueba
de persistencia. Los casos unitarios con conexiones simuladas no prueban integración real.

## Pendientes y límites

- Proporcionar una instancia Oracle del grupo, configurar DSN/usuario/contraseña y
  ejecutar la comprobación real. No se conocen esos datos y no se inventaron.
- Ejecutar migraciones de Django sobre un esquema de desarrollo autorizado.
- Pantallas, modelos tributarios, autenticación de usuarios del negocio, roles,
  aislamiento por corredor, cálculo, carga CSV, almacenamiento de informes y auditoría
  se reservan para fases posteriores. Sus reglas están documentadas, no implementadas.
- No se configura nube, HTTPS ni un entorno productivo en esta fase.
