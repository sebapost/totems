# Sistema hospitalario de gestión de turnos

Monolito modular en Django que emite, ordena, asigna y llama turnos para tótems,
pantallas de sala y ventanillas. La especificación completa está en
[EETT-sistema-turnos-hospital.md](EETT-sistema-turnos-hospital.md) y los términos del
dominio en [docs/glosario.md](docs/glosario.md).

```text
backend/       Django 5.2 LTS + DRF: configuracion, accesos, dispositivos, flujos, turnos, atencion, sala, auditoria, respaldo
frontend/      SPA de tótem, pantalla y ventanilla (React + Vite, desde S2)
tests/e2e/     Recorridos entre aplicaciones con Playwright (desde S2)
deploy/        compose.yaml (PostgreSQL, Redis, Caddy) y Caddyfile
docs/          Manuales, glosario, requisitos, inventario y regresión
```

## Documentación

| Documento | Para |
|---|---|
| [Manual de instalación](docs/instalacion.md) | TI: servidor, HTTPS, servicios y actualización |
| [Manual de administración](docs/administracion.md) | Administradores: catálogos, cuentas, equipos, flujos y bitácora |
| [Manual de operación](docs/operacion.md) | Operadores y supervisores: el trabajo diario |
| [Manual de mantenimiento](docs/mantenimiento.md) | TI: respaldo, recuperación, registros y problemas frecuentes |
| [Plan de capacitación](docs/capacitacion.md) | Sesiones y ejercicios por rol |
| [Requisitos y capacidad](docs/requisitos.md) | Servidor, red, navegadores, capacidad y latencia medidas |
| [Inventario](docs/inventario.md) | Equipos y licencias |
| [Regresión y recepción](docs/regresion.md) | Estado de CP-01 a CP-18 y PR exigidas |

## Requisitos del equipo de desarrollo

| Herramienta | Versión |
|---|---|
| uv | 0.13 o superior (instala Python 3.13) |
| Node.js | 24 LTS (`frontend/.nvmrc`), con pnpm vía `corepack enable` |
| podman + podman-compose | 5.x / 1.5 |
| Cliente de PostgreSQL (`psql`, `pg_dump`) | 18 |

## Puesta en marcha local

```bash
podman-compose -f deploy/compose.yaml up -d
```

```bash
cd backend && uv sync && uv run python manage.py migrate
```

```bash
cd backend && uv run python manage.py createsuperuser
```

Servidor de desarrollo con recarga automática (HTTP, solo para programar). Se usa
Uvicorn y no `runserver`, porque las pantallas necesitan WebSocket; Redis debe estar
levantado con `podman-compose`:

```bash
cd backend && uv run uvicorn config.asgi:application --reload --host 127.0.0.1 --port 8000
```

Servidor como en el despliegue (Uvicorn detrás del proxy HTTPS):

```bash
cd backend && uv run python manage.py collectstatic --noinput && uv run uvicorn config.asgi:application --host 127.0.0.1 --port 8000
```

Luego abrir <https://localhost:8443/admin/>. El certificado lo emite la autoridad
interna de Caddy; el navegador lo marcará como no confiable hasta instalar su raíz
(`podman exec turnos_caddy_1 cat /data/caddy/pki/authorities/local/root.crt`).

| Ruta | Uso |
|---|---|
| `/admin/` | Administración de servicios, colas, ventanillas, autorizaciones y equipos |
| `/api/docs/` | Contrato OpenAPI navegable |
| `/api/esquema/` | Contrato OpenAPI en YAML |

## Datos de demostración

Para recorrer el sistema en desarrollo, cargar el escenario de la sección 16 de la
EETT (V1 y V2 atienden A y R de la cola Laboratorio; V3 atiende B de Farmacia),
cuentas `operador1`, `operador2`, `operador3`, `supervisor1` y `admin-demo`
(superusuario), y un tótem y una pantalla:

```bash
cd backend && uv run python manage.py cargar_demo
```

La clave de las cuentas está en `CLAVE_DEMO`, en
`backend/configuracion/management/commands/cargar_demo.py`. Los tokens de los
equipos se imprimen solo la primera vez. El comando se puede repetir sin
duplicar datos y se niega a correr sin `DEBUG`.

## Tótem (SPA)

Instalar dependencias una vez (Node 24 con `corepack enable`):

```bash
cd frontend && pnpm install
```

Desarrollo con recarga automática en <http://localhost:5173/totem/>; las llamadas a
`/api` se redirigen a Django en el puerto 8000:

```bash
cd frontend/totem && pnpm dev
```

La primera vez el tótem pide su token (el de `registrar_dispositivo` o el que imprime
`cargar_demo`). Para el despliegue se compila y Caddy lo sirve en
<https://localhost:8443/totem/>:

```bash
cd frontend && pnpm build
```

En el equipo real, el navegador se abre en modo quiosco con impresión silenciosa
(Chrome o Edge con `--kiosk --kiosk-printing`) y la impresora térmica como
predeterminada. El ticket se imprime a 80 mm.

## Pantalla de sala y ventanilla (SPA)

| SPA | Desarrollo | Despliegue | Acceso |
|---|---|---|---|
| Pantalla de sala | `cd frontend/pantalla && pnpm dev --port 5174` → <http://localhost:5174/pantalla/> | <https://localhost:8443/pantalla/> | Token del equipo (tipo pantalla) |
| Ventanilla | `cd frontend/ventanilla && pnpm dev --port 5175` → <http://localhost:5175/ventanilla/> | <https://localhost:8443/ventanilla/> | Cuenta de operador |

Cada pantalla muestra las colas de su **vista de sala** (admin → *Pantallas de sala*),
con la cantidad de próximos turnos y de llamados recientes. Se actualiza por WebSocket
(`/ws/pantalla/`) y, si pierde la conexión, avisa que la información puede estar
desactualizada, se reconecta sola y vuelve a pedir el estado completo.

Un **supervisor** (`supervisor1` en la demo) que entra a la SPA de ventanilla ve la
supervisión: colas y esperas, estado de cada puesto, turnos activos (con
reasignación y cancelación, ambas con motivo), estado de conexión de tótems y
pantallas, cierre de la jornada e indicadores por jornada y servicio.

Circuito de la demo: `operador1` (que tiene el permiso `abrir_jornada`) entra a la
ventanilla, elige V1 y abre la jornada; emite un turno en el tótem, lo solicita, lo
llama y registra la atención; la pantalla del laboratorio muestra el llamado.

## Configuración inicial

1. En el admin, crear colas, servicios (prefijo de 1 a 3 mayúsculas y horario) y
   ventanillas con los servicios que atienden.
2. Crear las cuentas individuales, asignarles su grupo (`operador`, `supervisor` o
   `administrador`) y crear las autorizaciones de puesto de cada operador. El grupo
   `administrador` basta para entrar al admin (no hace falta marcar *Es staff*): configura
   catálogos, equipos, flujos, vistas de sala y cuentas, y consulta turnos, jornadas y la
   bitácora. No puede crear superusuarios ni modificarlos. Los permisos de cada grupo
   los fija el sistema en cada `migrate`; los cambios hechos a mano en un grupo se
   descartan.
3. Registrar cada tótem y pantalla en el admin (*Dispositivos → Añadir*) o con el
   comando. El token se muestra una sola vez al guardar y se configura en el equipo;
   solo se guarda su huella, así que si se pierde hay que revocar y registrar de nuevo:

   ```bash
   cd backend && uv run python manage.py registrar_dispositivo "Tótem hall" totem
   ```

4. Para revocar un equipo, usar la acción *Revocar* del listado de dispositivos.
   Para revocar una cuenta, desmarcar *Activo* en el usuario.

## Reinicio del servidor

Los turnos y la configuración viven en PostgreSQL (volumen `turnos_postgres-data`),
así que un reinicio no pierde estado confirmado.

```bash
podman-compose -f deploy/compose.yaml restart
```

Después, volver a iniciar Uvicorn. En el servidor del hospital, Uvicorn corre como
servicio de systemd (`deploy/systemd/turnos.service`, ver el
[manual de instalación](docs/instalacion.md)). Las pantallas avisan que perdieron la
conexión, se reconectan solas y vuelven a pedir su estado.

## Respaldo y restauración

El respaldo es la base completa (configuración, turnos, fichas y bitácora) en el
formato de `pg_dump`. Cada archivo lleva la fecha y hora; uno interrumpido no
queda con ese nombre. `--conservar` borra los más antiguos:

```bash
cd backend && uv run python manage.py respaldar --directorio /var/backups/turnos --conservar 14
```

En el servidor se automatiza con `deploy/systemd/turnos-respaldo.timer` (todos los
días a las 02:30, y al encender si el equipo estaba apagado a esa hora). Copiar los
respaldos fuera del servidor es responsabilidad de TI.

Para comprobar un respaldo, restaurarlo en otra base. La base indicada se reemplaza
completa:

```bash
cd backend && uv run python manage.py restaurar /var/backups/turnos/turnos-20261202-023000.dump --base turnos_restaurada
```

```bash
cd backend && POSTGRES_DB=turnos_restaurada uv run python manage.py shell -c "from turnos.models import Turno; print(Turno.objects.count())"
```

Para recuperar el servidor real:

1. Detener Uvicorn.
2. Restaurar sobre la base en uso:

   ```bash
   cd backend && uv run python manage.py restaurar ARCHIVO --base turnos --sobre-la-base-en-uso
   ```

3. Volver a iniciar Uvicorn.

Sin esa opción, el comando se niega a tocar la base en uso.

## Pruebas y calidad

Las pruebas usan PostgreSQL (el contenedor debe estar arriba) y crean su propia base.

```bash
cd backend && uv run pytest
```

```bash
cd backend && uv run ruff check . && uv run ruff format --check . && uv run mypy .
```

Frontend (pruebas y tipos de todas las SPA):

```bash
cd frontend && pnpm test && pnpm typecheck
```

Recorridos extremo a extremo con Playwright entre el tótem, la ventanilla y la
pantalla, en un ambiente aislado (base `turnos_e2e`, puertos 8100 y 6173-6175); la
preparación está en [tests/e2e/README.md](tests/e2e/README.md):

```bash
cd tests/e2e && pnpm test
```

Los casos del RUT viven en `tests/contratos/rut.json` y los usan las pruebas de
ambos lados, para que la SPA y el servidor acepten exactamente lo mismo.

Prueba de carga (PR-22) contra un servidor sin DEBUG en otra base; el
procedimiento y los resultados están en [docs/requisitos.md](docs/requisitos.md):

```bash
cd backend && uv run --group carga python -m carga --help
```

Pruebas de mutación (lentas; un solo proceso porque comparten la base de pruebas):

```bash
cd backend && uv run mutmut run --max-children 1 && uv run mutmut results
```
