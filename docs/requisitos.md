# Requisitos y capacidad declarada

Declaración del proveedor exigida por la EETT §9: requisitos del servidor y de
la red, capacidad simultánea, latencia de actualización y navegadores
compatibles. La recepción la comprueba bajo la carga que defina el hospital
(EETT §14 y §17); las cifras de abajo son las medidas en desarrollo durante S6.

## Servidor

| Recurso | Mínimo | Recomendado |
|---|---|---|
| CPU | 2 vCPU | 4 vCPU o más |
| Memoria | 4 GB | 8 GB |
| Disco | 40 GB SSD | 100 GB SSD (base, 14 respaldos diarios y registros) |
| Sistema operativo | Linux con systemd y podman 5 (por ejemplo, RHEL 9 o Debian 13) | |
| Procesos de Uvicorn (`TURNOS_PROCESOS`) | 2 | 4 |

La base crece poco: un turno y sus eventos ocupan unos pocos kilobytes.

## Red

- Red interna del hospital. **No se requiere Internet** para operar: las SPA,
  la documentación de la API y todos los servicios se sirven desde el
  servidor.
- Los equipos llegan al servidor por HTTPS (443/TCP); el puerto 80 solo
  redirige a HTTPS. Ningún otro puerto se expone.
- Las pantallas usan WebSocket sobre HTTPS (`/ws/pantalla/`). Un proxy o
  filtro intermedio debe permitirlo.
- Un nombre DNS interno para el servidor, el mismo del certificado.
- Las pantallas avisan si dejan de recibir avisos y se reconectan solas; un
  equipo que no se reporta en 3 minutos aparece **Sin comunicación** en la
  supervisión.

## Navegadores compatibles

| Equipo | Navegador |
|---|---|
| Tótem | Google Chrome o Microsoft Edge, versión vigente, en modo quiosco con impresión silenciosa (`--kiosk --kiosk-printing`). La impresión sin diálogo requiere Chromium. |
| Pantalla de sala | Chrome o Edge vigentes en modo quiosco; Firefox vigente también funciona. |
| Ventanilla, supervisión y administración | Chrome, Edge o Firefox vigentes. |

Las SPA se compilan para Chrome y Edge 111, Firefox 114 y Safari 16.4 o
posteriores (objetivo por omisión de Vite 8).

## Capacidad y latencia medidas

Medidas con la herramienta de carga (`python -m carga`, ver abajo) contra el
sistema configurado como en producción (sin DEBUG, cookies seguras, Uvicorn con
Redis y PostgreSQL 18). Cada corrida dura 2 minutos y luego drena la cola:
todos los turnos emitidos se atienden.

| Escenario | Procesos | Emisiones por minuto | Turnos emitidos / atendidos | Errores | Llamado visible en cada pantalla (p50 / p95 / máx.) | Peor operación (p95 / máx.) |
|---|---|---|---|---|---|---|
| Base: 4 tótems, 12 puestos, 6 pantallas, atención de 20 s | 2 | 28,5 | 57 / 57 | 0 | 83 / 154 / 227 ms | 131 / 215 ms |
| Cuádruple: misma instalación, atención inmediata | 2 | 91,5 | 183 / 183 | 0 | 139 / 251 / 370 ms | 270 / 401 ms |
| Doble: 8 tótems, 24 puestos, 12 pantallas, atención inmediata | 1 | 81,5 | 163 / 163 | 0 | 924 / 1230 / 1662 ms | 1296 / 1663 ms |
| Doble | 2 | 80,5 | 161 / 161 | 0 | 474 / 837 / 1215 ms | 899 / 1094 ms |
| Doble | 4 | 89,0 | 178 / 178 | 0 | 255 / 476 / 787 ms | 535 / 862 ms |

- **Llamado visible:** desde que el operador pide el llamado hasta que el
  código aparece en cada pantalla que muestra su cola.
- **Peor operación:** la más lenta entre emitir, solicitar el siguiente,
  llamar, iniciar, finalizar y consultar el estado de la pantalla.
- En todas las corridas ningún turno se emitió ni se atendió dos veces,
  ninguno quedó sin atender y el servidor registró exactamente los turnos
  que vieron los actores.
- El generador de carga corrió en el mismo equipo que el servidor (8 núcleos,
  30 GB), así que las cifras son conservadoras.
- La atención inmediata es una carga muy superior a la real: con atenciones
  de varios minutos, los operadores generan muchas menos solicitudes.

Los resultados completos de cada corrida están en
[evidencia/carga/](evidencia/carga/).

### Capacidad declarada

Con 4 procesos y un servidor de 4 vCPU, el sistema atiende al menos **8
tótems, 24 ventanillas y 12 pantallas** con hasta **90 emisiones por minuto**,
con un llamado visible en las pantallas en **menos de 1 segundo** (p95 menor
a 500 ms). Para la instalación base del hospital (4 tótems, 12 ventanillas y 6
pantallas) el llamado aparece en menos de 300 ms con 2 procesos.

Estas cifras se confirman en la recepción, en el servidor y la red del
hospital, con la carga y la latencia máxima que el hospital fije.

## Repetir la medición

En el ambiente de prueba, nunca sobre la base en uso:

1. Crear una base aparte y prepararla (requiere DEBUG):

   ```bash
   cd backend && createdb -h 127.0.0.1 -U turnos turnos_carga && POSTGRES_DB=turnos_carga uv run python manage.py migrate && POSTGRES_DB=turnos_carga uv run python manage.py preparar_carga --ventanillas 12 --totems 4 --pantallas 6 --salida /tmp/escenario.json
   ```

2. Levantar el servidor como en producción, en otro puerto y con otra base de
   Redis:

   ```bash
   cd backend && TURNOS_DEBUG=0 TURNOS_SECRET_KEY="$(python3 -c 'import secrets;print(secrets.token_urlsafe(50))')" TURNOS_ALLOWED_HOSTS=127.0.0.1 POSTGRES_DB=turnos_carga TURNOS_REDIS_URL=redis://127.0.0.1:6379/2 .venv/bin/uvicorn config.asgi:application --host 127.0.0.1 --port 8200 --workers 4 --proxy-headers --forwarded-allow-ips 127.0.0.1 --no-access-log
   ```

3. Correr la carga (2 minutos, una emisión cada 10 s por tótem, atención de
   20 s):

   ```bash
   cd backend && uv run --group carga python -m carga --escenario /tmp/escenario.json --url http://127.0.0.1:8200 --duracion 120 --emision 10 --atencion 20 --salida resultado.json
   ```

El comando termina con código 1 si encontró problemas de consistencia y los
lista en `problemas`. Cada operación informa sus errores y su motivo.
`preparar_carga` renueva los tokens: usar siempre el último archivo de
escenario.
