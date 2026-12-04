# Manual de mantenimiento

Para TI. Supone la instalación del [manual de instalación](instalacion.md):
sistema en `/opt/turnos`, entorno en `/etc/turnos/entorno`, usuario `turnos`.

En los comandos de `manage.py`, cargar antes el entorno:

```bash
cd /opt/turnos/backend && set -a && . /etc/turnos/entorno && set +a
```

## Tareas periódicas

| Frecuencia | Tarea |
|---|---|
| Diaria (automática, 02:30) | Respaldo completo con `turnos-respaldo.timer`; conserva los 14 más recientes. |
| Diaria | Copiar `/var/backups/turnos` fuera del servidor (responsabilidad de TI). |
| Semanal | Revisar `journalctl -u turnos.service -p warning --since -7d` y el espacio en disco. |
| Semanal | En la supervisión, revisar equipos **Sin comunicación**. |
| Mensual | Restaurar el último respaldo en una base de prueba (abajo). |
| Según aviso de seguridad | Actualizar el sistema operativo, las imágenes de contenedores y la versión del sistema. |

## Respaldo

El respaldo es la base completa: configuración, turnos, fichas y bitácora. Un
respaldo interrumpido nunca queda con nombre de respaldo válido.

```bash
systemctl start turnos-respaldo.service && ls -lt /var/backups/turnos | head
```

```bash
journalctl -u turnos-respaldo.service --since today
```

## Comprobar un respaldo

Restaurar en una base aparte. La base indicada se reemplaza completa; el
comando se niega a usar la base en uso:

```bash
.venv/bin/python manage.py restaurar /var/backups/turnos/turnos-AAAAMMDD-HHMMSS.dump --base turnos_prueba
```

```bash
POSTGRES_DB=turnos_prueba .venv/bin/python manage.py shell -c "from turnos.models import Turno; from auditoria.models import Evento; print(Turno.objects.count(), Evento.objects.count())"
```

Al terminar, borrar la base de prueba:

```bash
PGPASSWORD="$POSTGRES_PASSWORD" dropdb -h 127.0.0.1 -U turnos turnos_prueba
```

## Recuperar el servidor desde un respaldo

1. `systemctl stop turnos.service`
2. Restaurar sobre la base en uso:

   ```bash
   .venv/bin/python manage.py restaurar ARCHIVO --base turnos --sobre-la-base-en-uso
   ```

3. `systemctl start turnos.service`

Se pierde lo ocurrido después del respaldo. Las pantallas y tótems se
reconectan solos.

## Reinicio

Los turnos confirmados y su estado viven en PostgreSQL: un reinicio no los
pierde. Al encender el equipo, `podman-restart.service` levanta los
contenedores y systemd levanta `turnos.service`. Para reiniciar solo la
aplicación:

```bash
systemctl restart turnos.service
```

Durante el reinicio las pantallas muestran **Sin conexión: la información puede
estar desactualizada.** y se recuperan solas; la ventanilla muestra **Sin
conexión con el servidor.** hasta que vuelve. El tótem reintenta una emisión
pendiente sin duplicarla.

## Registros

| Qué | Dónde |
|---|---|
| Aplicación (errores de Django, Uvicorn) | `journalctl -u turnos.service` |
| Proxy HTTPS | `podman logs turnos_caddy_1` (como `turnos`) |
| Base de datos | `podman logs turnos_postgres_1` |
| Respaldo | `journalctl -u turnos-respaldo.service` |
| Acciones del personal y los equipos | Admin → Auditoría → Eventos |

## Seguridad

- **Clave secreta.** Si `TURNOS_SECRET_KEY` se expone, generar otra, ponerla en
  `/etc/turnos/entorno` y reiniciar `turnos.service`. Se cierran todas las
  sesiones: el personal vuelve a entrar. Los tokens de los equipos no cambian.
- **Equipo perdido o reemplazado.** Revocarlo en el admin (acción **Revocar los
  equipos seleccionados**) y registrar el nuevo.
- **Persona que deja el hospital.** Desmarcar **Activo** en su usuario.
- **Certificado.** Con `tls internal`, Caddy renueva solo el certificado del
  sitio. Con el certificado institucional, renovarlo antes de su vencimiento,
  reemplazar los archivos en `/etc/turnos/tls/` y reiniciar Caddy con
  `podman restart turnos_caddy_1`.

## Actualizar componentes

- **Sistema de turnos:** ver *Actualizar a una versión nueva* en el manual de
  instalación. Respaldar antes.
- **Imágenes de PostgreSQL, Redis y Caddy:** `podman-compose --env-file
  /etc/turnos/entorno -f deploy/compose.yaml pull` y luego `up -d`. Una versión
  mayor de PostgreSQL (19, por ejemplo) exige respaldar y restaurar; no cambiar
  la etiqueta `postgres:18` sin ese procedimiento.

## Problemas frecuentes

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| Todos los equipos muestran **Sin conexión** | `turnos.service` detenido o Caddy caído | `systemctl status turnos.service`; `podman ps`. El navegador recibe 502 si Caddy no alcanza a Uvicorn. |
| Una pantalla queda en **Sin conexión** | Red del equipo o token revocado | Revisar la red. Si dice **La pantalla no está disponible.**, el equipo fue revocado o no tiene vista de sala. |
| El tótem dice **Sin flujo publicado.** | Tótem sin flujo o flujo sin publicar | Asignar el flujo al tótem y publicarlo. |
| El tótem dice **El tótem no está disponible.** | Token revocado o desconocido | Registrar el equipo de nuevo y configurar su token. |
| El ticket no se imprime | Papel, impresora o modo quiosco | El turno ya existe; reponer papel y pulsar **Reimprimir**. Revisar que el navegador corra con `--kiosk --kiosk-printing` y la impresora térmica como predeterminada. |
| El servidor no arranca: *Defina TURNOS_SECRET_KEY…* | Falta la clave secreta en el entorno | Completarla en `/etc/turnos/entorno`. |
| Un operador no puede salir: *Termine o devuelva el turno en curso…* | Tiene un turno sin terminar | Que lo termine o lo devuelva; si no puede, el supervisor lo reasigna o lo cancela. |
| Un puesto aparece abierto sin nadie | El operador cerró el navegador sin salir | Que vuelva a entrar y use **Cerrar sesión**, o retirar su autorización de puesto. |
