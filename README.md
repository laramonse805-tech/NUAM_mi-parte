#Para que otra persona lo use después de clonarlo:

1. Crear .venv e instalar requirements.txt.
2. Ejecutar python scripts/init_env.py.
3. Ejecutar manage.py migrate --settings=config.settings_local.
4. Ejecutar manage.py cargar_demo --settings=config.settings_local y luego runserver --settings=config.settings_local.

# Mantenedor de Calificaciones Tributarias — nuam

Base ejecutable de la **fase 1** para Proyecto Integrado, Analista Programador, INACAP.
Referencia funcional: [prototipo del grupo](https://giant-weta-skjd52.my.canva.site/).

## Alcance de esta entrega

Se crean el proyecto Django, las seis apps, Docker Compose, configuración de Oracle,
conexión MongoDB mediante un repositorio PyMongo, comprobaciones y pruebas básicas.
La única ruta HTTP implementada es `GET /health/live/`.

**Todavía no existen** pantallas del prototipo, modelos de negocio, roles, aislamiento
por corredor, cálculo tributario, importación CSV ni auditoría de operaciones.
Las apps están preparadas para construirlos en fases posteriores. No se reemplazó
ninguna tabla existente: el grupo partió de informes y prototipo, sin código previo.

## Arquitectura y decisiones

| Parte | Responsabilidad |
| --- | --- |
| Django | Monolito con apps `calificaciones`, `calculo`, `cargas`, `auditoria`, `cuentas`, `catalogo`. |
| Oracle externo | Única base del ORM; será la fuente de verdad de usuarios, calificaciones, factores, cabecera CARGA y auditoría. |
| MongoDB | Conexión preparada para informes de validación; almacenamiento y consultas de informes todavía pendientes. |
| Compose | Ejecuta Django y MongoDB; publica solo la aplicación en `127.0.0.1:8000`. |

Oracle se configura como servicio externo porque el grupo no proporcionó una instancia
ni credenciales. No se instala Oracle ni se crea automáticamente un esquema. Esto evita
elegir una distribución de Oracle sin acuerdo del grupo. No hay sustitución por SQLite.

MongoDB está en una red interna y no publica puertos al host. Django está además
en una red con salida para conectarse al Oracle configurado. La aplicación usa un usuario
MongoDB `readWrite` limitado a su base; no recibe las credenciales del administrador.
El driver Oracle funciona en modo Thin, sin instalar Oracle Instant Client.

Las versiones directas están en `requirements.in`; `requirements.txt` fija también
las dependencias transitivas. Las imágenes de Python y MongoDB incluyen versión y digest.
La imagen de aplicación se construye localmente como `nuam-web:0.1.0`.

## Requisitos

- Docker Desktop iniciado con motor de contenedores **Linux** y Docker Compose.
- Python 3.14 para generar `.env` y, opcionalmente, ejecutar las pruebas nativas.
- Acceso a una instancia Oracle 19c o superior compatible con Django 5.2, con un
  esquema de desarrollo y su usuario asignados. No usar cuentas SYS/SYSTEM.
- Acceso a Internet para descargar las imágenes y dependencias durante la construcción.

No hace falta instalar Python en el host si se prepara `.env` manualmente con secretos
aleatorios propios. El script incluido es el procedimiento recomendado.

## Inicio en PowerShell

Ejecutar estos comandos desde la carpeta que contiene este README:

```powershell
python scripts/init_env.py
notepad .env
```

El generador crea secretos diferentes para Django y ambos usuarios MongoDB. No imprime
los valores y se niega a sobrescribir `.env`. Completar localmente:

- `ORACLE_DSN`: `host:puerto/nombre_servicio` indicado por quien administra Oracle.
- `ORACLE_USER`: usuario del esquema de desarrollo.
- `ORACLE_PASSWORD`: contraseña de ese usuario.

Desde Docker Desktop, `host.docker.internal` permite alcanzar un Oracle que ya esté
instalado en el equipo anfitrión. Si Oracle está en otro servidor, utilizar su nombre
o IP autorizada. El puerto 1521 de ese servicio externo debe ser accesible desde Docker;
Compose no publica ni modifica el puerto de Oracle.

Los demás valores predeterminados sirven para la instalación local. Si se cambia
`WEB_PORT`, ajustar también los puertos de `DJANGO_CSRF_TRUSTED_ORIGINS`.
Mantener iguales `MONGO_DATABASE`, `MONGO_APP_USER` y sus contraseñas tras inicializar
el volumen, salvo que se realice una rotación explícita en MongoDB.

```powershell
docker compose config --quiet
python scripts/check_compose.py
docker compose up -d --build --wait --wait-timeout 180
docker compose ps
Invoke-RestMethod http://127.0.0.1:8000/health/live/
docker compose exec web python manage.py check_connections --database mongo
docker compose exec web python manage.py check_connections --database oracle
```

La ruta de salud devuelve `{"status":"ok","phase":1}`. **Solo comprueba Django**:
no representa que Oracle esté disponible ni que las funciones tributarias existan.
El arranque permite comprobar Django y MongoDB aunque todavía no se haya configurado
Oracle. `check_connections` informará `not_configured` para Oracle en ese caso.

Para verificar ambos servicios y obtener salida apta para registro:

```powershell
docker compose exec web python manage.py check_connections --json
```

Resultados posibles: `ok`, `not_configured`, `unavailable`. Si cualquiera falla, el
comando termina con código distinto de cero. No imprime contraseñas, DSN ni excepciones
del driver. Realiza solo `SELECT 1 FROM DUAL` y `ping`, sin escrituras.

## Pruebas de fase 1

Dentro del contenedor:

```powershell
docker compose exec web python manage.py check
docker compose exec web python manage.py test tests --settings=tests.settings -v 2
```

O usando únicamente Python, sin Docker ni conexiones reales:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe manage.py check --settings=tests.settings
.\.venv\Scripts\python.exe manage.py test tests --settings=tests.settings -v 2
```

Las pruebas son `SimpleTestCase`: no crean bases ni ejecutan SQL real. Verifican
la ruta de salud, configuración estricta, cierre de conexiones, errores de sondeos,
ausencia de detalles sensibles y generación de secretos sin sobrescritura.
Las conexiones simuladas **no sustituyen** las comprobaciones reales anteriores.
`python scripts/check_compose.py` puede ejecutarse con Docker CLI instalado aunque el
motor no esté iniciado; valida la configuración usando secretos efímeros en memoria.

Para comprobar persistencia en un entorno de desarrollo, usar un documento ficticio
con identificador propio mediante el comando de infraestructura siguiente. No es una
función de negocio y no debe utilizar datos tributarios:

```powershell
docker compose exec -T mongo mongosh --quiet --eval 'const d=db.getSiblingDB(process.env.MONGO_INITDB_DATABASE); d.auth(process.env.MONGO_APP_USER,process.env.MONGO_APP_PASSWORD); d.fase1_sondeo.updateOne({_id:"persistencia-fase1"},{$set:{tipo:"dato-ficticio"}},{upsert:true}); print(d.fase1_sondeo.countDocuments({_id:"persistencia-fase1"}));'
docker compose restart mongo
docker compose exec web python manage.py check_connections --database mongo
docker compose exec -T mongo mongosh --quiet --eval 'const d=db.getSiblingDB(process.env.MONGO_INITDB_DATABASE); d.auth(process.env.MONGO_APP_USER,process.env.MONGO_APP_PASSWORD); print(d.fase1_sondeo.countDocuments({_id:"persistencia-fase1"}));'
```

Se espera `1` antes y después del reinicio. Esperar que MongoDB esté saludable si el
sondeo se ejecuta inmediatamente después de reiniciar. Los volúmenes proporcionan
persistencia, pero no sustituyen respaldos.

## Migraciones de Django

Una vez comprobada la conexión Oracle y con autorización sobre un **esquema de desarrollo**:

```powershell
docker compose exec web python manage.py migrate --plan
docker compose exec web python manage.py migrate
```

Esta fase solo tiene las migraciones incorporadas de autenticación, sesiones y tipos
de contenido de Django. El arranque no ejecuta migraciones automáticamente.
Los privilegios requeridos para migrar deben acordarse con el administrador de Oracle.

## Detener y diagnosticar

```powershell
docker compose logs --tail 50 web mongo
docker compose down
```

`down` conserva los volúmenes. No usar `down -v` si se necesitan los datos.
Los scripts de inicialización de MongoDB solo se ejecutan con un volumen nuevo;
editar `.env` no cambia las contraseñas de una base ya inicializada.
Si `docker version` no muestra servidor o no existe el pipe de Docker Desktop,
abrir Docker Desktop y esperar a que el motor Linux esté iniciado. Si informa que
falta WSL/virtualización o requiere instalación, resolverlo antes de levantar Compose.

`.env` se excluye de Git, del contexto Docker y del ZIP entregable. El contenedor web
solo recibe sus variables necesarias; no recibe `MONGO_ROOT_PASSWORD`.
No compartir la salida completa de `docker compose config`, ya que expande secretos;
utilizar `config --quiet` para comprobar sintaxis.

Esta configuración está destinada al trabajo local del grupo. HTTPS, respaldos,
monitoreo, despliegue remoto y endurecimiento de producción se definen en otra fase.

## Reglas que deben respetar las siguientes fases

- El corredor se obtiene siempre de la sesión autenticada, nunca de parámetros enviados.
- Los roles serán OPERADOR, REVISION y ADMIN; falta resolver permisos de actualización CSV.
- Calificación y LogOperacion se confirman en una misma transacción Oracle; si falla
  la auditoría, se revierte también la modificación. El log será de solo inserción.
- Cada fila confirmada de una carga tendrá su propia transacción Oracle.
- Oracle conserva CARGA, totales y hash; MongoDB reemplazará el detalle diseñado como
  CARGA_FILA/CARGA_ERROR. No habrá una transacción compartida entre ambas bases.
- Los informes requerirán filtro obligatorio por corredor, tratamiento de fallos de
  MongoDB, límites de tamaño y conversión decimal sin usar `float`.
- Las reglas de redondeo, factores obligatorios, reintentos y estados deben validarse
  antes de programar cargas. Esta fase no decide esas reglas.

## Fase 2 — Primera parte: ingreso con cálculo de factores

| Pantalla / función | Archivo | Requisitos |
| --- | --- | --- |
El ingreso manual es igual al prototipo (`NUAM/NUAM/7.png` a `10.png`).

| Pantalla / función | Archivo | Requisitos |
| --- | --- | --- |
| Ingreso manual: Ejercicio, Mercado, Instrumento | `calificaciones/forms.py`, `templates/calificaciones/ingreso.html` | RF01, HU02 |
| Pestaña «Por montos» (total, afecto, exento) + «Calcular» | `calculo/servicios.py` (`calcular_simple`) | RF02, HU03, RN01 |
| Pestaña «Factores directos» (afecto, exento) + «Guardar calificación» | `calculo/servicios.py` (`validar_simple`) | RF01, HU04, RN02 |
| Grabado en una transacción con su log | `calificaciones/servicios.py`, `auditoria/servicios.py` | RN05, RN06, RN08 |
| Calificaciones (grilla factor afecto/exento, filtros, origen) | `calificaciones/views.py` | HU01, HU10, RN03 |
| Catálogo de factores 8–37 (se guardan sin dato por ahora) | `catalogo/factores.py`, migración `catalogo/0002` | D02, D08, N01–N07 |

Reglas: factor afecto = monto afecto / monto total y factor exento = monto exento / monto total,
HALF_UP a 8 decimales (1.000.000 / 522.774 / 477.226 → 0,52277400 / 0,47722600); monto afecto +
monto exento = monto total; factor afecto + factor exento = 1 (con factores calculados se coteja con
los cocientes exactos); monto total en cero bloquea el guardado; solo el rol OPERADOR ingresa.
Mercado usa las opciones del prototipo: «Renta variable» (RV) y «Fondos» (FON). Fecha de pago,
descripción y valor histórico no se piden: toman hoy, el instrumento y 0.

Para ver solo la página sin Oracle (SQLite local, no para pruebas):

```powershell
.\.venv\Scripts\python.exe manage.py migrate --settings=config.settings_local
.\.venv\Scripts\python.exe manage.py runserver --settings=config.settings_local
```

```powershell
# Pruebas sin base de datos (cálculo, validaciones, formato, formulario)
.\.venv\Scripts\python.exe manage.py test tests --settings=tests.settings --exclude-tag=oracle
# Con Oracle configurado en .env:
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py cargar_demo        # muestra contraseñas aleatorias una vez
.\.venv\Scripts\python.exe manage.py test tests.integracion --settings=tests.settings --tag=oracle
.\.venv\Scripts\python.exe manage.py runserver           # http://127.0.0.1:8000/ (requiere DJANGO_DEBUG=true para servir CSS)
```

La fuente DM Sans (licencia OFL, `static/fonts/OFL-DMSans.txt`) se sirve localmente.

## Glosario breve

| Término | Explicación para la exposición |
| --- | --- |
| Imagen | Plantilla versionada para ejecutar un servicio. |
| Contenedor | Instancia en ejecución de una imagen. |
| Compose | Define cómo arrancan y se conectan los servicios. |
| Volumen | Almacenamiento que persiste al recrear contenedores. |
| DSN | Dirección y nombre de servicio para conectarse a Oracle. |
| Repositorio | Clase que concentra el acceso a una fuente de datos. |
| Liveness | Señal de que el proceso web responde. |
| Fuente de verdad | Almacenamiento definitivo que prevalece ante discrepancias. |

## Referencias técnicas

- [Django 5.2: Oracle](https://docs.djangoproject.com/en/5.2/ref/databases/#oracle-notes).
- [Docker Compose: modelo de aplicación](https://docs.docker.com/compose/intro/compose-application-model).
- [PyMongo: compatibilidad](https://www.mongodb.com/docs/drivers/compatibility/?driver-language=python&python-driver-framework=pymongo).
- [python-oracledb](https://python-oracledb.readthedocs.io/en/latest/user_guide/introduction.html).
