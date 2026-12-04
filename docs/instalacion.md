# Manual de instalación

Instala el sistema de turnos en un servidor Linux de la red interna del
hospital. Lo ejecuta TI con acceso de administrador al servidor. Los requisitos
de hardware, red y navegadores están en [requisitos.md](requisitos.md).

## Componentes

```text
Equipos (tótems, pantallas, ventanillas) ──HTTPS──▶ Caddy :443 ──▶ Uvicorn 127.0.0.1:8000 (Django)
                                                                     ├─▶ PostgreSQL 127.0.0.1:5432
                                                                     └─▶ Redis 127.0.0.1:6379
```

| Componente | Cómo corre | Archivo |
|---|---|---|
| PostgreSQL 18, Redis 8 y Caddy 2 | Contenedores de podman, `restart: always` | `deploy/compose.yaml`, `deploy/Caddyfile` |
| Django bajo Uvicorn | Servicio de systemd `turnos.service` | `deploy/systemd/turnos.service` |
| Respaldo diario | Temporizador de systemd | `deploy/systemd/turnos-respaldo.{service,timer}` |
| SPA de tótem, pantalla y ventanilla | Archivos estáticos servidos por Caddy | `frontend/*/dist` |

Solo Caddy escucha en la red. PostgreSQL, Redis y Uvicorn escuchan en
`127.0.0.1`. El sistema no necesita Internet para operar.

## 1. Preparar el servidor

Como `root`:

```bash
useradd --system --create-home --home-dir /opt/turnos --shell /bin/bash turnos
```

```bash
loginctl enable-linger turnos
```

```bash
sysctl -w net.ipv4.ip_unprivileged_port_start=80 && echo "net.ipv4.ip_unprivileged_port_start=80" > /etc/sysctl.d/90-turnos.conf
```

`enable-linger` mantiene los contenedores del usuario `turnos` sin sesión
abierta. El `sysctl` permite que Caddy, sin privilegios, use los puertos 80 y
443.

Instalar podman 5 con podman-compose, el cliente de PostgreSQL 18 (`pg_dump`,
`pg_restore`, `psql`) y [uv](https://docs.astral.sh/uv/). Para compilar las
SPA se necesita Node.js 24 con `corepack enable`; puede hacerse en otro equipo
y copiar las carpetas `dist`.

Abrir en el cortafuegos los puertos 80 y 443/TCP solo hacia la red interna.

## 2. Copiar el sistema

`uv sync` y `pnpm install` descargan dependencias: la instalación necesita
acceso a los repositorios de paquetes (o hacerse en otro equipo y copiar el
resultado). La operación posterior no usa Internet.

Como `turnos`, copiar la versión entregada en `/opt/turnos` (la raíz del
repositorio: `backend/`, `frontend/`, `deploy/`, `docs/`).

```bash
cd /opt/turnos/backend && uv sync --frozen --no-dev
```

```bash
cd /opt/turnos/frontend && pnpm install --frozen-lockfile && pnpm build
```

## 3. Configurar el entorno

Como `root`:

```bash
install -d -m 750 -o root -g turnos /etc/turnos && install -m 640 -o root -g turnos /opt/turnos/deploy/turnos.env.ejemplo /etc/turnos/entorno
```

Editar `/etc/turnos/entorno` y completar:

- `TURNOS_SECRET_KEY`: generarla con el comando indicado en el archivo. Sin
  ella el servidor no arranca.
- `POSTGRES_PASSWORD`: una clave larga. Solo se aplica al crear la base por
  primera vez; para cambiarla después hay que cambiarla también en PostgreSQL.
- `TURNOS_ALLOWED_HOSTS`, `TURNOS_CSRF_TRUSTED_ORIGINS` y `TURNOS_SITIO`: el
  nombre con que los equipos llegan al servidor, el mismo del certificado.
- `TURNOS_PROCESOS`: según la capacidad medida en [requisitos.md](requisitos.md).

## 4. Certificado

Por omisión Caddy emite un certificado con su propia autoridad interna
(`tls internal`). Cada equipo debe confiar en esa autoridad; su raíz se obtiene
con:

```bash
podman exec turnos_caddy_1 cat /data/caddy/pki/authorities/local/root.crt
```

Para usar el certificado institucional:

1. Copiar el certificado y su clave en `/etc/turnos/tls/` (legibles por el
   usuario `turnos`).
2. En `deploy/compose.yaml`, agregar al servicio `caddy` el volumen
   `- /etc/turnos/tls:/etc/caddy/tls:ro,Z`.
3. En `deploy/Caddyfile`, reemplazar `tls internal` por
   `tls /etc/caddy/tls/certificado.pem /etc/caddy/tls/clave.pem`.

No se envía HSTS: con una autoridad interna, un certificado vencido dejaría a
los equipos sin forma de continuar. Caddy redirige HTTP a HTTPS.

## 5. Levantar los servicios de apoyo

Como `turnos`:

```bash
cd /opt/turnos && podman-compose --env-file /etc/turnos/entorno -f deploy/compose.yaml up -d
```

```bash
systemctl --user enable podman-restart.service
```

`podman-restart.service` vuelve a levantar los contenedores con
`restart: always` al encender el servidor; ante una caída, podman los reinicia
solos.

## 6. Preparar la base

Como `turnos`, con el entorno cargado:

```bash
cd /opt/turnos/backend && set -a && . /etc/turnos/entorno && set +a && .venv/bin/python manage.py migrate && .venv/bin/python manage.py collectstatic --noinput
```

```bash
cd /opt/turnos/backend && set -a && . /etc/turnos/entorno && set +a && .venv/bin/python manage.py createsuperuser
```

`migrate` también crea los grupos `operador`, `supervisor` y `administrador` y
fija sus permisos.

## 7. Instalar los servicios de systemd

Como `root`:

```bash
cp /opt/turnos/deploy/systemd/turnos.service /opt/turnos/deploy/systemd/turnos-respaldo.service /opt/turnos/deploy/systemd/turnos-respaldo.timer /etc/systemd/system/
```

```bash
install -d -m 750 -o turnos -g turnos /var/backups/turnos && systemctl daemon-reload && systemctl enable --now turnos.service turnos-respaldo.timer
```

## 8. Verificar

| Comprobación | Resultado esperado |
|---|---|
| `systemctl status turnos.service` | `active (running)` |
| `podman ps` (como `turnos`) | `turnos_postgres_1`, `turnos_redis_1` y `turnos_caddy_1` en `Up` |
| `curl -sk -o /dev/null -w "%{http_code}" https://<sitio>/api/auth/csrf/` | `204` |
| `https://<sitio>/admin/` en un navegador | Formulario de ingreso, sin aviso de certificado |
| `https://<sitio>/api/docs/` con Internet desconectado | Documentación de la API visible |
| `systemctl list-timers turnos-respaldo.timer` | Próxima ejecución a las 02:30 |

Luego seguir el [manual de administración](administracion.md) para cargar la
configuración, y ejecutar una vez el respaldo a mano para comprobarlo:

```bash
systemctl start turnos-respaldo.service && ls -l /var/backups/turnos
```

## Actualizar a una versión nueva

1. Respaldar: `systemctl start turnos-respaldo.service`.
2. Copiar la nueva versión en `/opt/turnos`.
3. Repetir los pasos 2 y 6 (`uv sync`, `pnpm build`, `migrate`,
   `collectstatic`).
4. `systemctl restart turnos.service`.

Las pantallas y tótems se reconectan solos. Para recuperar el servidor desde un
respaldo, ver [mantenimiento.md](mantenimiento.md).
