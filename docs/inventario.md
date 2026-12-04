# Inventario de equipos y licencias

Entregable de la EETT §9. La sección de equipos la completa el hospital con TI
al instalar; la de licencias corresponde a la versión entregada.

## Equipos

Completar una fila por equipo. El **nombre en el sistema** es el que se registra
en el admin (Dispositivos) o la ventanilla (Configuración → Ventanillas).

| Tipo | Nombre en el sistema | Ubicación | Marca y modelo | N.º de serie | Dirección de red | Responsable |
|---|---|---|---|---|---|---|
| Servidor | — | | | | | TI |
| Tótem | Tótem hall | | | | | |
| Impresora térmica 80 mm (del tótem) | — | | | | | |
| Pantalla de sala | Pantalla laboratorio | | | | | |
| Equipo de ventanilla | V1 | | | | | |

Para cada tótem, anotar además el navegador y su versión, y que corre en modo
quiosco con impresión silenciosa (`--kiosk --kiosk-printing`) con la impresora
térmica como predeterminada.

## Licencias del software

Ninguno de los componentes requiere pago de licencias. Todos se usan sin
modificar.

### Servidor y servicios de apoyo

| Componente | Versión | Licencia |
|---|---|---|
| Python | 3.13 | PSF-2.0 |
| PostgreSQL | 18 | PostgreSQL License (permisiva) |
| Redis | 8 | Elección entre AGPLv3, RSALv2 y SSPLv1. Usado sin modificar en la red interna, la AGPLv3 no impone obligaciones adicionales. Si el hospital prefiere evitarla, Valkey 8 (BSD-3-Clause) es compatible y basta cambiar la imagen en `deploy/compose.yaml`. |
| Caddy | 2 | Apache-2.0 |
| Podman y podman-compose | 5 / 1.5 | Apache-2.0 / GPL-2.0 (herramientas del sistema, no se distribuyen con el código) |
| uv | 0.13 o superior | MIT o Apache-2.0 |

### Bibliotecas de Python (producción)

| Biblioteca | Versión | Licencia |
|---|---|---|
| Django | 5.2.19 | BSD-3-Clause |
| djangorestframework | 3.18.3 | BSD-3-Clause |
| drf-spectacular y drf-spectacular-sidecar | 0.30.0 / 2026.10.1 | BSD-3-Clause / BSD (Swagger UI y ReDoc incluidos: Apache-2.0 y MIT) |
| channels y channels-redis | 4.3.2 / 4.3.0 | BSD-3-Clause |
| uvicorn (con uvloop, httptools, websockets, watchfiles) | 0.55.0 | BSD-3-Clause; dependencias MIT y BSD |
| psycopg y psycopg-binary | 3.3.9 | LGPL-3.0-only (se usa como biblioteca sin modificar) |
| redis (cliente) | 8.2.0 | MIT |
| Otras dependencias indirectas (asgiref, anyio, attrs, click, h11, idna, inflection, jsonschema, msgpack, python-dotenv, pyyaml, referencing, rpds-py, sqlparse, typing-extensions, uritemplate, tzdata) | según `backend/uv.lock` | MIT, BSD, Apache-2.0 o PSF-2.0 |

La lista exacta, con versiones fijas, está en `backend/uv.lock`. Las
dependencias de desarrollo y de la prueba de carga (pytest, mypy, ruff, httpx y
otras) no se instalan en el servidor (`uv sync --no-dev`).

### SPA (tótem, pantalla y ventanilla)

| Biblioteca | Versión | Licencia |
|---|---|---|
| React y React DOM | 19.3.1 | MIT |

Las herramientas de compilación (Vite, TypeScript, Vitest, Playwright) solo se
usan para compilar y probar; no forman parte de lo que se sirve a los equipos.
Las versiones exactas están en `frontend/pnpm-lock.yaml`.

### Equipos cliente

| Software | Licencia |
|---|---|
| Google Chrome o Microsoft Edge (modo quiosco) | Gratuita, del fabricante |
| Sistema operativo de tótems, pantallas y ventanillas | Del hospital |
