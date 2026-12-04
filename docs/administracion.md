# Manual de administración

Para quien tiene el rol **administrador**. Toda la configuración se hace en
`https://<servidor>/admin/` con una cuenta individual. Los términos están en el
[glosario](glosario.md).

## Quién puede entrar al admin

| Cuenta | Qué puede hacer |
|---|---|
| Grupo `administrador` | Configura colas, servicios, ventanillas, autorizaciones de puesto, equipos, flujos, vistas de sala y cuentas. Consulta turnos, jornadas y la bitácora sin modificarlos. |
| Superusuario | Todo lo anterior, y además crea otros superusuarios y otorga cualquier permiso. Se reserva para TI. |
| Operador y supervisor | No entran al admin: trabajan en la SPA de ventanilla. |

Los permisos de cada grupo los fija el sistema en cada actualización (`migrate`).
Un cambio hecho a mano en un grupo se descarta. Un administrador no puede
otorgar superusuario ni modificar la cuenta de un superusuario.

## Orden de la configuración inicial

1. Colas
2. Servicios
3. Ventanillas
4. Cuentas y autorizaciones de puesto
5. Flujos de tótem
6. Equipos (tótems y pantallas)
7. Vistas de sala

## Colas (Configuración → Colas)

Una cola ordena los turnos de uno o más servicios.

| Campo | Opciones |
|---|---|
| Orden | **Orden de emisión** (el más antiguo primero) o **Alternancia ponderada entre sus servicios** (según el peso de cada servicio). |
| Regla preferencial | Marcada, los turnos preferenciales se atienden antes que los ordinarios. |
| Asignación | **A solicitud del operador** (pulsa *Solicitar siguiente turno*) o **Automática a un puesto libre**. |
| Selección de puesto | Solo en automática: **Puesto libre hace más tiempo** o **Rotación entre puestos**. |

## Servicios (Configuración → Servicios)

| Campo | Para qué |
|---|---|
| Nombre público | Lo que ven el tótem, el ticket y la pantalla. |
| Prefijo | De 1 a 3 mayúsculas; inicia el código del turno (A en A012). |
| Cola | Dónde esperan sus turnos. Varios servicios pueden compartir cola. |
| Habilitado | Desmarcado detiene las nuevas emisiones; los turnos ya emitidos se siguen atendiendo. |
| Hora de apertura y cierre | Fuera de horario el tótem informa que el servicio no está disponible. |
| Política de destino | Si la ventanilla fija de un botón está cerrada o en pausa: **conservar la reserva en espera**, **suspender la emisión con aviso** o **redirigir a otra ventanilla autorizada** (indicar cuál; debe atender el servicio). |
| Peso | Veces que el servicio aparece en el ciclo de alternancia de su cola. |

## Ventanillas (Configuración → Ventanillas)

**Nombre** interno (V1), **rótulo público** que muestra la pantalla
("Ventanilla 1") y **servicios** que atiende. Solo recibe turnos de esos
servicios.

## Cuentas y autorizaciones

1. **Usuarios → Añadir**: nombre de usuario y clave inicial. Luego, en la
   ficha, asignar el grupo (`operador`, `supervisor` o `administrador`).
2. Para que un operador pueda abrir o cerrar la jornada desde su ventanilla,
   asignarle en **Permisos de usuario** *Puede abrir la jornada* o *Puede cerrar
   la jornada*. El supervisor ya puede hacerlo por su rol.
3. **Accesos → Autorizaciones de puesto → Añadir**: usuario y ventanilla. Un
   operador solo puede elegir las ventanillas autorizadas.

Para retirar el acceso de una persona, desmarcar **Activo** en su usuario: no
puede entrar y se conserva su historia en la bitácora. Las cuentas no se
borran. Retirar una autorización de puesto libera esa ventanilla si estaba en
uso.

## Flujos de tótem (Flujos → Flujos)

El flujo define las pantallas y botones del tótem. Se edita un **borrador** en
formato JSON; los tótems siguen viendo la última versión publicada hasta que se
publica la nueva.

```json
{
  "inicio": "inicio",
  "inactividad_segundos": 60,
  "pantallas": [
    {
      "id": "inicio",
      "titulo": "¿Qué necesita?",
      "botones": [
        { "id": "lab", "texto": "Laboratorio", "ir_a": "rut" },
        { "id": "farmacia", "texto": "Farmacia", "emitir": { "servicio": "B" } }
      ]
    },
    {
      "id": "rut",
      "titulo": "Identificación",
      "campos": [{ "id": "rut", "tipo": "rut", "etiqueta": "Ingrese su RUT", "obligatorio": true }],
      "botones": [
        { "id": "general", "texto": "Toma de muestras", "emitir": { "servicio": "A" } },
        { "id": "v1", "texto": "Toma de muestras en Ventanilla 1", "emitir": { "servicio": "A", "ventanilla": "V1" } }
      ]
    }
  ]
}
```

- Un botón lleva a otra pantalla (`ir_a`) o emite un turno (`emitir`, con el
  prefijo del servicio y, si corresponde, la ventanilla fija).
- Un campo `rut` se valida en el tótem y en el servidor. El RUT se guarda solo
  en la ficha del paciente; nunca aparece en el ticket, la pantalla ni la
  bitácora.
- `inactividad_segundos`: tras ese tiempo sin uso el tótem vuelve al inicio y
  borra lo ingresado.

Para publicar:

1. Guardar el borrador. Si tiene errores, el formulario los indica.
2. Revisarlo con **Previsualizar**.
3. En el listado, seleccionar el flujo y la acción **Publicar el borrador de
   los flujos seleccionados**. Se crea una versión nueva.

Los tótems con ese flujo la toman sin reinstalar. Quien ya estaba usando el
tótem termina con la versión anterior.

## Equipos (Dispositivos → Dispositivos)

1. **Añadir dispositivo**: nombre, tipo (**Tótem** o **Pantalla informativa**)
   y, para un tótem, su flujo.
2. Al guardar aparece el **token** del equipo **una sola vez**. Cópielo y
   configúrelo en el equipo: la primera vez que se abre, el tótem o la
   pantalla lo pide. El sistema guarda solo su huella; si se pierde, revoque el
   equipo y registre otro.
3. El listado muestra la **Conexión** de cada equipo (**En línea**, **Sin
   comunicación**, **Nunca se ha conectado**) y su **Última comunicación**.

Para dar de baja un equipo (robo, reemplazo), selecciónelo y use la acción
**Revocar los equipos seleccionados**: deja de funcionar de inmediato.

También puede registrarse desde la consola del servidor:

```bash
cd /opt/turnos/backend && .venv/bin/python manage.py registrar_dispositivo "Tótem hall" totem
```

## Vistas de sala (Pantallas de sala → Vistas de sala)

Para cada pantalla: el equipo, las **colas** que muestra, cuántos **próximos**
turnos por cola y cuántos **llamados recientes**. Al guardar, la pantalla se
reconfigura sola.

## Consultas

- **Turnos → Turnos**: cada turno con su estado. Solo lectura.
- **Atención → Jornadas**: apertura y cierre de cada jornada.
- **Auditoría → Eventos**: la bitácora. Registra emisiones, asignaciones,
  llamados, inicios, fines, inasistencias, devoluciones, reasignaciones,
  cancelaciones, pausas, aperturas y cierres de puesto y de jornada,
  publicaciones de flujo y cambios de configuración, con fecha y hora del servidor y
  el usuario o equipo responsable. No contiene RUT.

Los indicadores por jornada y servicio están en la vista del supervisor (ver
[operación](operacion.md)).
