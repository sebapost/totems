# Glosario del dominio

Términos usados en el código y en la EETT. Cada término tiene un solo significado;
si el código usa un nombre, es este.

| Término | Significado | En el código |
|---|---|---|
| **Servicio** | Prestación que el paciente elige en el tótem. Tiene nombre público, prefijo, horario de emisión y pertenece a una cola. | `configuracion.Servicio` |
| **Prefijo** | Una a tres letras mayúsculas que inician el código público del turno (`A` en `A012`). Es único entre servicios para que los códigos sean distinguibles en cualquier pantalla. | `Servicio.prefijo` |
| **Horario de emisión** | Intervalo `[apertura, cierre)` del mismo día en que el servicio admite nuevos turnos. No cruza la medianoche (parámetro a revisar con el hospital, sección 14). | `Servicio.hora_apertura`, `hora_cierre` |
| **Servicio habilitado** | Si está deshabilitado no admite nuevas emisiones; los turnos ya emitidos siguen disponibles para gestión. | `Servicio.habilitado` |
| **Cola** | Conjunto ordenado de turnos pendientes. Varios servicios pueden compartir una cola. | `configuracion.Cola` |
| **Ventanilla / puesto** | Lugar físico de atención con nombre interno y rótulo público. Atiende solo los servicios autorizados. La EETT usa ambos términos como sinónimos. | `configuracion.Ventanilla` |
| **Rótulo público** | Nombre de la ventanilla que se muestra en pantallas y llamados. | `Ventanilla.rotulo_publico` |
| **Ventanilla elegible** | Ventanilla autorizada para atender un servicio. En S3/S4 se suma la disponibilidad (abierta, no pausada). | `Ventanilla.atiende(servicio)` |
| **Rol** | Operador, Supervisor o Administrador. Se implementa con grupos de Django. | `accesos.Rol` |
| **Autorización de puesto** | Permiso de un usuario para operar una ventanilla concreta. | `accesos.AutorizacionPuesto` |
| **Puesto en uso** | La autorización que el operador eligió para trabajar. Un operador usa a lo sumo un puesto, y un puesto lo usa a lo sumo un operador. Revocar la autorización libera el puesto. | `AutorizacionPuesto.en_uso` |
| **Revocar acceso (usuario)** | Desactivar la cuenta. Las sesiones abiertas dejan de autenticarse en la siguiente solicitud. | `User.is_active = False` |
| **Dispositivo / equipo** | Tótem o pantalla registrado en el servidor, con identificador y token propios. | `dispositivos.Dispositivo` |
| **Ámbito del dispositivo** | Un dispositivo solo consulta sus propios datos y solo las operaciones de su tipo. Nunca accede a la API de usuarios. | `dispositivos.permisos` |
| **Revocar dispositivo** | Desactivar el equipo. Su token deja de ser aceptado. | `Dispositivo.revocar()` |
| **Jornada** | Período de atención abierto por un supervisor o por un usuario con el permiso `abrir_jornada`. El ámbito inicial es todo el hospital: hay a lo más una jornada activa, y abrirla de nuevo, aun en paralelo, recupera la misma. Sin jornada activa no se asignan turnos. | `atencion.Jornada` |
| **Turno elegible** | Turno pendiente de un servicio que el puesto atiende, sin reserva o reservado a ese mismo puesto. | `atencion.operacion.elegibles` |
| **Orden de cola (cronológico)** | Orden de emisión; a igual hora de emisión gana el turno registrado primero (identificador interno menor). | `atencion.motor` |
| **Turno preferencial** | Turno que se atiende antes que los ordinarios en las colas con **regla preferencial**; entre preferenciales rige el orden de emisión. Nunca se muestra en pantalla ni en el ticket. En S4 se marca desde el botón del flujo; la marca manual en ventanilla (TD-19) espera la confirmación del hospital. | `Turno.preferencial`, `Cola.regla_preferencial` |
| **Alternancia ponderada** | Orden de una cola compartida por varios servicios: un ciclo con cada servicio repetido según su **peso**, en orden de prefijo (A=2, R=1 → A, A, R). Se salta el servicio sin turnos; la posición se guarda en la cola y sigue al lugar usado. La regla preferencial va antes y no avanza el ciclo. | `OrdenCola.ALTERNANCIA`, `Servicio.peso`, `Cola.posicion_ciclo` |
| **Desempate entre colas** | Si un puesto atiende servicios de varias colas, se compara la cabeza de cada una: primero la elegida por regla preferencial, luego la de emisión más antigua y, a igual hora, la registrada primero. | `atencion.motor.elegir` |
| **Asignación** | Entrega de un turno a un puesto. Es un evento distinto del llamado. En S3 la pide el operador ("solicitar siguiente"); la regla aplicada queda en la bitácora. | `TipoEvento.ASIGNACION` |
| **Turno en curso** | El turno asignado, llamado o en atención de un puesto. Cada puesto tiene a lo más uno; la base lo impone. | `turnos.models.EN_CURSO` |
| **Llamado / repetir llamado** | Publicar en la sala el código y el destino. Repetirlo conserva el código y registra otro evento; la hora del último llamado queda en el turno. | `Turno.llamado_en` |
| **Inasistencia (ausente)** | El paciente llamado no se presentó. | `EstadoTurno.AUSENTE` |
| **Vista de sala** | Configuración de una pantalla: colas visibles, cuántos próximos turnos mostrar por cola y cuántos llamados recientes. | `sala.VistaSala` |
| **Llamados vigentes / próximos / historial** | Vigentes: turnos en estado llamado, el más reciente primero. Próximos: pendientes de cada cola en orden de cola. Historial: últimos llamados (incluye los vigentes) en orden inverso. Solo código, rótulo del destino y hora. | `sala.estado` |
| **Aviso a la sala** | Mensaje sin datos que se envía por WebSocket después de confirmar un cambio en una cola; la pantalla vuelve a consultar su estado por REST. | `sala.avisos` |
| **Puesto en pausa** | Puesto abierto que no recibe asignaciones nuevas; su turno en curso se puede terminar. Pausar y reanudar no afectan la jornada. | `Ventanilla.pausada` |
| **Cerrar puesto** | Dejar el puesto en uso. Exige no tener un turno en curso para no dejarlo asignado a un puesto vacío. Cerrar sesión cierra primero el puesto, con la misma exigencia. | `atencion.puesto.cerrar`, `accesos.api.LogoutView` |
| **Puesto libre** | Puesto en uso, sin pausa y sin turno en curso. Lleva la hora desde que espera un turno. | `atencion.asignacion.puestos_libres`, `Ventanilla.libre_desde` |
| **Asignación automática** | Modo de una cola: el servidor entrega cada turno elegible a un puesto libre, al emitir, al terminar un turno, al abrir o reanudar un puesto y al abrir la jornada. El operador igual puede solicitar a mano. | `AsignacionCola.AUTOMATICA`, `repartir` |
| **Mayor tiempo disponible / rotación** | Selección del puesto en la asignación automática. Mayor tiempo: el libre hace más tiempo; a igual hora, por nombre. Rotación: por nombre, desde el siguiente al último que recibió un turno de esa cola. | `SeleccionPuesto`, `atencion.motor.ordenar_puestos` |
| **Cambio de configuración** | Alta o modificación de colas, servicios o ventanillas desde el admin; queda en la bitácora con los campos cambiados. No altera asignaciones vigentes. | `TipoEvento.CAMBIO_CONFIGURACION` |
| **Ventanilla atendiendo** | Abierta por un operador y sin pausa. | `Ventanilla.esta_atendiendo` |
| **Política de destino fijo** | Qué hace la emisión si la ventanilla fija del botón no está atendiendo. Esperar: se conserva la reserva. Suspender: el tótem rechaza con aviso. Redirigir: se reserva para la ventanilla de redirección, que debe atender el servicio. La política aplicada queda en el evento de emisión. | `Servicio.politica_destino`, `ventanilla_redireccion` |
| **Devolver a la cola** | El operador devuelve un turno asignado, llamado o en atención, con un motivo obligatorio. Vuelve pendiente a su cola con su código, prioridad, reserva y hora de emisión original, así que se ubica según esa hora. La hora y el motivo de la devolución quedan solo en la bitácora. | `Accion.DEVOLVER`, `TipoEvento.DEVOLUCION` |
| **Última comunicación / latido** | Hora de la última solicitud o conexión de un equipo, registrada al autenticarlo (a lo más cada 30 s). Tótem y pantalla laten cada minuto consultando su identidad. En línea: se comunicó en los últimos 3 minutos; sin comunicación: después; nunca: no tiene registro. | `Dispositivo.ultima_comunicacion`, `dispositivos.conexion` |
| **Estado del puesto** | Para supervisión: cerrado (sin operador), en pausa, atendiendo (con turno en curso) o libre. | `atencion.supervision.estado_puesto` |
| **Turno activo** | Turno pendiente, asignado, llamado o en atención. Mientras haya alguno, la jornada no se cierra. | `atencion.supervision.ACTIVOS` |
| **Reasignación** | El supervisor mueve un turno asignado o llamado de su puesto a otro libre que atienda el servicio, con motivo. Se rechaza si el turno ya no está en el puesto de origen o cambió de estado. Queda asignado sin llamado; el origen se libera. | `supervision.reasignar`, `TipoEvento.REASIGNACION` |
| **Cancelación** | El supervisor resuelve un turno activo sin atenderlo, con motivo. Si estaba en un puesto, lo libera. | `EstadoTurno.CANCELADO`, `TipoEvento.CANCELACION` |
| **Cierre de jornada** | Lo hace un supervisor o quien tenga el permiso `cerrar_jornada`. Exige que no queden turnos activos; repetirlo sobre una jornada cerrada la devuelve. Cerrada, no se asignan turnos; el tótem sigue emitiendo para la siguiente. | `atencion.cierre`, `TipoEvento.CIERRE_JORNADA` |
| **Turnos de una jornada** | Los emitidos después del cierre de la jornada anterior y hasta el cierre de esta (o hasta ahora si está abierta). Como el cierre exige resolverlos, cada turno pertenece a una sola jornada. | `atencion.indicadores.turnos_de` |
| **Indicadores** | Por jornada y servicio: emitidos, atendidos (finalizados), ausentes y cancelados, y los promedios de emisión → primer llamado, primer llamado → primer inicio y primer inicio → primer fin, solo entre turnos con ambos eventos. | `atencion.indicadores` |
| **Respaldo** | Copia completa de la base (configuración, turnos, fichas y bitácora) con `pg_dump`. Se restaura en una base distinta para verificarla o, con el servidor detenido, sobre la base en uso para recuperar. | `respaldar`, `restaurar` |
| **Permisos por rol** | Lo que cada grupo puede hacer en el admin, declarado en el código y aplicado a los grupos en cada `migrate`. El administrador configura catálogos, equipos, flujos, vistas de sala y cuentas, y consulta turnos, jornadas y bitácora sin modificarlos. | `accesos.permisos.PERMISOS` |
| **Acceso al admin** | Lo tiene un usuario activo que es superusuario o tiene el rol administrador; no depende de *Es staff*. Un administrador no otorga superusuario ni modifica a un superusuario. | `accesos.permisos.puede_administrar`, `config.sitio_admin` |
| **Prueba de carga** | Tótems, operadores y pantallas simulados que usan la API como sus SPA contra un servidor sin DEBUG. Termina drenando la cola y exige que cada turno emitido se atienda una sola vez. | `carga`, `preparar_carga` |
| **Llamado visible** | Tiempo desde que el operador pide el llamado hasta que el código aparece, vigente o en el historial, en cada pantalla que muestra su cola. | `carga.simulador.pantalla` |
