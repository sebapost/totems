# Manual de operación

Para operadores de ventanilla y supervisores. Describe el trabajo diario con
los textos que aparecen en pantalla. Los términos están definidos en el
[glosario](glosario.md).

## Antes de empezar

- Cada persona entra con su propia cuenta. No comparta su clave ni use la de
  otra persona: la bitácora registra quién hizo cada acción.
- La ventanilla se abre en el navegador en `https://<servidor>/ventanilla/`.
  TI informa la dirección del hospital.
- Si aparece **Sin conexión con el servidor.**, la red o el servidor no
  responden. Espere unos segundos y vuelva a intentar; si continúa, avise a TI.
  Las acciones que alcanzaron a confirmarse no se pierden.

## Operador de ventanilla

### Entrar y elegir puesto

1. Escriba su **Usuario** y **Clave** y pulse **Ingresar**. Si aparece
   **Usuario o clave incorrectos.**, revise los datos; si no recuerda su
   clave, el administrador puede asignarle una nueva.
2. En **Elija su puesto** aparecen solo las ventanillas que usted tiene
   autorizadas. Si ve **No tiene puestos autorizados. Consulte al
   administrador.**, el administrador debe autorizarle un puesto.
3. Elija su ventanilla. Si aparece **Otro operador está usando ese puesto.**,
   la ventanilla está ocupada: elija otra o pida al supervisor que lo revise.

Para cambiar de ventanilla use **Cambiar puesto**. Al terminar use **Cerrar
sesión**: el puesto queda cerrado y libre para otra persona. Si tiene un turno
en curso, el sistema no lo deja salir y muestra **Termine o devuelva el turno
en curso antes de dejar el puesto.**; así ningún paciente queda asignado a una
ventanilla vacía. Si cierra el navegador sin salir, el puesto sigue abierto a
su nombre: vuelva a entrar y use **Cerrar sesión**. Si no puede, el supervisor
reasigna su turno en curso y el administrador puede retirar la autorización,
lo que libera el puesto.

### Abrir la jornada

La atención se registra por jornada. Si aparece **No hay una jornada
abierta.**, quien tenga el permiso (el supervisor o un operador autorizado)
pulsa **Abrir jornada**. Si dos personas la abren a la vez, ambas quedan en la
misma jornada.

### Atender un turno

En **Colas de su puesto** se ve cuántos turnos esperan en cada servicio que
atiende su ventanilla y cuánto lleva esperando el más antiguo.

1. Pulse **Solicitar siguiente turno**. El sistema le entrega el que
   corresponde según la regla de la cola; dos ventanillas nunca reciben el
   mismo turno. Si aparece **No hay turnos en espera para su puesto.**, no hay
   pacientes para sus servicios. En colas con asignación automática el turno
   llega solo cuando su puesto está libre, sin pulsar el botón.
2. **Turno en curso** muestra el código (por ejemplo, A012) en estado
   **Asignado, sin llamar**. Pulse **Llamar**: la pantalla de sala muestra el
   código y su ventanilla.
3. Si el paciente no llega, pulse **Repetir llamado**: la pantalla lo vuelve
   a anunciar con el mismo código. Si definitivamente no se presenta, pulse
   **No se presentó**.
4. Cuando el paciente llega, pulse **Iniciar atención**.
5. Al terminar, pulse **Finalizar atención** y solicite el siguiente.

### Devolver un turno a la cola

Si el paciente debe volver más tarde (por ejemplo, le falta un documento),
pulse **Devolver a la cola**, escriba el **Motivo de la devolución** y
**Confirmar devolución**. El turno vuelve a su cola con su mismo código,
prioridad y hora de emisión: no pierde su lugar frente a quienes llegaron
después. El motivo queda en la bitácora y no se muestra en la sala.

### Pausar el puesto

Para ausentarse un momento pulse **Pausar puesto**. Verá **Puesto en pausa: no
recibe turnos nuevos.**; el turno que estaba atendiendo sigue a su cargo. Para
volver pulse **Reanudar puesto**. Los turnos reservados a una ventanilla fija
en pausa siguen la regla que definió el administrador (esperar, suspender la
emisión o redirigir).

### Mensajes frecuentes

| Mensaje | Qué significa | Qué hacer |
|---|---|---|
| Elija un puesto antes de atender. | No hay ventanilla elegida. | Elija su puesto. |
| Su puesto está en pausa. | La ventanilla no recibe turnos. | Pulse **Reanudar puesto**. |
| El estado del turno no permite esa acción. | Otra sesión o el supervisor cambió el turno. | La vista se actualiza; continúe con lo que muestra. |
| El turno no está asignado a su puesto. | El supervisor lo reasignó. | Solicite el siguiente turno. |
| No tiene permiso para realizar esta acción. | Su cuenta no tiene ese permiso. | Pida la acción al supervisor. |

## Supervisor

El supervisor entra a la misma dirección de la ventanilla con su cuenta y ve
la **Supervisión**. La vista se actualiza sola cada pocos segundos.

### Qué muestra

- **Colas:** turnos **En espera** por servicio y la **Espera mayor**.
- **Puestos:** estado de cada ventanilla (**Cerrado**, **Libre**,
  **Atendiendo** o **En pausa**), el operador y el turno que atiende.
- **Turnos activos:** todos los turnos que aún no terminan, con su estado,
  ventanilla y espera. Los preferenciales llevan la marca **Preferencial**.
- **Equipos:** tótems y pantallas con su **Conexión** (**En línea**, **Sin
  comunicación** o **Nunca se ha conectado**) y su **Última comunicación**. Un
  equipo pasa a **Sin comunicación**, destacado, si no se reporta en 3 minutos:
  revise que esté encendido y conectado a la red.
- **Indicadores por jornada:** por servicio, turnos **Emitidos**,
  **Atendidos**, **Ausentes** y **Cancelados**, y los tiempos medios **Hasta el
  llamado**, **Del llamado al inicio** y de **Atención**. Elija la jornada en la
  lista.

### Reasignar un turno

Cuando una ventanilla no puede seguir con un turno asignado o llamado (por
ejemplo, se cayó el equipo de V1):

1. En **Turnos activos**, pulse **Reasignar** en la fila del turno. El botón
   solo aparece si hay ventanillas que pueden recibirlo.
2. Elija el **Nuevo puesto**. La lista ofrece solo ventanillas abiertas, sin
   pausa, libres y que atienden ese servicio.
3. Escriba el **Motivo de la reasignación** y pulse **Confirmar
   reasignación**.

El turno conserva su código y queda asignado, sin llamar, en la nueva
ventanilla. La ventanilla anterior queda libre. Si mientras tanto el turno
cambió (otra persona lo atendió o lo movió), aparece **El turno cambió de
estado o de puesto. Actualice la vista.** y no se modifica nada.

### Cancelar un turno

Pulse **Cancelar turno**, escriba el **Motivo de la cancelación** y **Confirmar
cancelación**. El turno sale de la cola y de la ventanilla; queda en la
bitácora con el motivo.

### Cerrar la jornada

Al final del día pulse **Cerrar jornada**. Si quedan turnos sin terminar
aparece **Resuelva los turnos activos antes de cerrar la jornada.**: atiéndalos,
márquelos como no presentados o cancélelos, y vuelva a cerrar. Cerrada la
jornada, sus indicadores quedan disponibles en **Indicadores por jornada**. Los
turnos que se emitan después cuentan en la jornada siguiente.

## Tótem

El paciente sigue los botones en pantalla. Si un servicio pide RUT, el tótem
lo valida antes de emitir (**El dígito verificador no corresponde.**). Al
confirmar se imprime el ticket con el servicio, el código y la hora, sin datos
del paciente.

| Mensaje en el tótem | Qué hacer |
|---|---|
| El servidor aún no confirma su turno. Reintentando… | Nada: el tótem reintenta solo y nunca emite dos turnos. |
| El servicio no está disponible en este momento. | El servicio está fuera de horario o deshabilitado. Oriente al paciente. |
| **Reimprimir** (tras una falla de papel) | Reponga el papel y pulse **Reimprimir**: sale el mismo turno, no uno nuevo. |
| Sin conexión con el servidor. / El tótem no está disponible. | Revise la red; si persiste, avise a TI. |

Si el paciente no termina, el tótem vuelve solo al inicio y borra lo ingresado.

## Pantalla de sala

Muestra **Llamando** (llamados vigentes con su ventanilla), **Próximos** por
cola y **Últimos llamados**. Si pierde la conexión, muestra **Sin conexión: la
información puede estar desactualizada.**, se reconecta sola y vuelve a la
vista vigente. No requiere intervención salvo que el aviso persista.
