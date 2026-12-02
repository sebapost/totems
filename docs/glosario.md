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
| **Orden de cola (cronológico)** | Orden de emisión; a igual hora de emisión gana el turno registrado primero (identificador interno menor). | `ORDEN_DE_COLA` |
| **Asignación** | Entrega de un turno a un puesto. Es un evento distinto del llamado. En S3 la pide el operador ("solicitar siguiente"); la regla aplicada queda en la bitácora. | `TipoEvento.ASIGNACION` |
| **Turno en curso** | El turno asignado, llamado o en atención de un puesto. Cada puesto tiene a lo más uno; la base lo impone. | `turnos.models.EN_CURSO` |
| **Llamado / repetir llamado** | Publicar en la sala el código y el destino. Repetirlo conserva el código y registra otro evento; la hora del último llamado queda en el turno. | `Turno.llamado_en` |
| **Inasistencia (ausente)** | El paciente llamado no se presentó. | `EstadoTurno.AUSENTE` |
| **Vista de sala** | Configuración de una pantalla: colas visibles, cuántos próximos turnos mostrar por cola y cuántos llamados recientes. | `sala.VistaSala` |
| **Llamados vigentes / próximos / historial** | Vigentes: turnos en estado llamado, el más reciente primero. Próximos: pendientes de cada cola en orden de cola. Historial: últimos llamados (incluye los vigentes) en orden inverso. Solo código, rótulo del destino y hora. | `sala.estado` |
| **Aviso a la sala** | Mensaje sin datos que se envía por WebSocket después de confirmar un cambio en una cola; la pantalla vuelve a consultar su estado por REST. | `sala.avisos` |
