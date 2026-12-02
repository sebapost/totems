# Especificaciones técnicas del sistema hospitalario de gestión de turnos

## 1. Objeto y alcance

El sistema deberá gestionar la atención presencial desde la selección del servicio y la emisión del ticket hasta el llamado y el cierre de la atención. El hospital podrá operar varias salas de espera, tótems, pantallas informativas y ventanillas en forma simultánea. Toda la configuración se realizará en un servidor central.

El documento comprende la operación inicial y la futura integración con el maestro de pacientes. En la etapa inicial, el RUT será el único dato del paciente almacenado en su ficha. La tabla se ampliará con los datos provenientes del maestro en la etapa de integración descrita en la sección 8.

## 2. Arquitectura y componentes

| Componente | Requisito |
|---|---|
| Servidor central | Un servidor físico o virtual alojará la administración, la lógica de emisión, colas y asignación, la interfaz con los clientes, el almacenamiento persistente y la bitácora. Será la fuente autorizada del estado de los turnos y aplicará todas las reglas operativas. |
| Tótem | Equipo con pantalla táctil e impresora térmica de comprobantes. Ejecutará una aplicación web de página única (SPA) en modo quiosco, con inicio automático. Cada equipo podrá tener un flujo propio o compartirlo con otros tótems. |
| Pantalla informativa | Pantalla con reproductor integrado o externo que ejecute una SPA a pantalla completa. Cada equipo mostrará las colas y destinos configurados para su sala. |
| Puesto de atención | Computador con navegador y acceso a una SPA autenticada para operar la jornada, la ventanilla y los turnos que correspondan a sus permisos. |

Las aplicaciones cliente deberán comunicarse mediante HTTPS y actualizarse sin recargar la página. Cada tótem y pantalla tendrá un identificador propio. Las funciones esenciales deberán estar disponibles en la red interna durante una interrupción de Internet.

## 3. Tipos y roles de usuario

1. **Usuario de atención.** Paciente o acompañante que navega por los servicios, ingresa los datos solicitados, obtiene el ticket y consulta el llamado. El uso del tótem y la consulta de la pantalla pública no requieren cuenta.
2. **Operador de ventanilla.** Funcionario que inicia sesión en un puesto autorizado, recibe o solicita turnos, efectúa llamados y registra el resultado de la atención. Puede administrar la disponibilidad de su puesto y abrir o cerrar jornadas si cuenta con el permiso correspondiente.
3. **Supervisor de atención.** Funcionario que coordina jornadas, supervisa colas y tiempos de espera, gestiona turnos pendientes al cierre y resuelve excepciones operativas, como la reasignación de un turno.
4. **Administrador del sistema.** Configura servicios, colas, flujos, tótems, pantallas, ventanillas, algoritmos y permisos. Consulta la bitácora y el estado de los dispositivos según sus atribuciones.

## 4. Administración central

| Área | Requisitos |
|---|---|
| Servicios y colas | Crear, editar, habilitar y deshabilitar servicios. Configurar nombre público, prefijo del código, horario, disponibilidad de emisión y cola. Varios servicios podrán compartir una cola. Deshabilitar un servicio impedirá nuevas emisiones y dejará sus turnos existentes disponibles para gestión operativa. |
| Flujos de tótem | Crear, editar, previsualizar y publicar recorridos desde el servidor. Configurar categorías, subcategorías, pantallas, textos, orden de botones y destinos de navegación. Admitir recorridos formados únicamente por botones y recorridos con captura de datos. |
| Captura | Configurar los datos solicitados y su obligatoriedad y validación. Para el RUT, aceptar valores con o sin puntos y guion, normalizarlos y verificar el dígito verificador. La validación comprueba la estructura del dato. El almacenamiento de información de pacientes se regirá por la sección 8. |
| Botón final | Cada recorrido terminará con un botón que identifica el servicio y solicita la emisión del turno. Podrá tener una ventanilla fija autorizada para ese servicio. Distintos botones podrán apuntar al mismo servicio con destinos diferentes. |
| Publicación y perfiles | Permitir flujos compartidos e individuales. Antes de publicar, validar los destinos de navegación, que los recorridos utilizables conduzcan a un botón de servicio y que cada destino fijo pueda atender el servicio. Aplicar los cambios sin reinstalar la SPA. Una sesión en curso conservará la versión con la que comenzó y el servidor validará la disponibilidad vigente al emitir. |
| Pantallas | Definir las colas visibles por pantalla, la cantidad de próximos turnos y llamados recientes y los rótulos públicos de las ventanillas. |
| Ventanillas | Registrar puestos, definir sus nombres públicos y autorizar los servicios que pueden atender. Una cola podrá ser atendida por varias ventanillas. |
| Jornadas y permisos | Gestionar cuentas y roles. Configurar el ámbito de cada jornada y los permisos para abrirla y cerrarla. |
| Supervisión técnica | Consultar el estado y la última comunicación de los equipos. Mostrar las incidencias de impresión, como falta de papel o desconexión, cuando el hardware entregue esa información. |

## 5. Tótem y pantalla de sala

### 5.1 Navegación y emisión

- La pantalla inicial mostrará las opciones del flujo asignado. La interfaz utilizará botones táctiles de tamaño suficiente, texto legible, alto contraste y mensajes claros de disponibilidad y validación.
- La persona podrá retroceder o cancelar antes de emitir. Si un dato obligatorio falta o es inválido, el tótem identificará el campo y permitirá corregirlo.
- Al pulsar el botón final, el servidor validará el flujo, los datos y la disponibilidad del servicio, registrará el turno y confirmará su código. El tótem mostrará el código e imprimirá un comprobante con el servicio público y la fecha y hora de emisión.
- La emisión será idempotente. Una pulsación repetida, un reintento de red y una reimpresión conservarán el mismo turno cuando correspondan a la misma solicitud. Si se pierde la respuesta, el reintento recuperará el resultado de esa solicitud.
- Si la impresión falla después de la confirmación, el tótem mostrará el código confirmado e informará la incidencia. Si el servidor aún no confirma la emisión, el tótem informará esa situación y evitará presentar un código como válido.
- Tras emitir, cancelar o alcanzar el tiempo de inactividad configurable, el tótem limpiará los datos del recorrido y volverá a la pantalla inicial.
- La impresión operará en modo quiosco sin cuadro de diálogo. El proveedor incluirá los controladores o componentes necesarios, documentará la recuperación tras un reinicio y facilitará la reposición de papel y el acceso de mantenimiento.

### 5.2 Pantalla informativa

| Sección | Información |
|---|---|
| Llamados vigentes | Código y destino de cada llamado visible en la sala. Cuando existan llamados paralelos, se distinguirán sus destinos y se destacará el llamado más reciente. |
| Próximos en cola | Códigos pendientes en la secuencia que calcule el servidor. Si se muestran colas independientes, o si el próximo llamado depende de la ventanilla disponible, se presentará la secuencia por cola o servicio. |
| Últimos llamados | Códigos y destinos de los llamados recientes en orden cronológico inverso. |

La pantalla se actualizará automáticamente. Cuando pierda comunicación, indicará que la información puede estar desactualizada y recuperará el estado vigente al reconectar. El comprobante y las vistas públicas omitirán nombres, RUT, otros datos personales capturados y las condiciones que motivan la preferencia.

## 6. Jornada y operación de ventanilla

- El operador iniciará sesión con una cuenta individual, elegirá un puesto autorizado y consultará los servicios, turnos pendientes y tiempos de espera que correspondan a su puesto.
- El supervisor o funcionario autorizado podrá abrir una jornada. Si ya existe una jornada activa para el mismo ámbito, una nueva solicitud recuperará la existente, incluso bajo solicitudes simultáneas. La apertura y el cierre de un puesto serán independientes de los de la jornada.
- El operador podrá solicitar el siguiente turno o recibir una asignación automática según la configuración. La SPA mostrará el turno asignado y permitirá efectuar el llamado. La asignación y el llamado público serán eventos distintos.
- El operador podrá repetir el llamado con el mismo código y destino, registrar el inicio y fin de atención, marcar inasistencia o devolver un turno a la cola con motivo, según sus permisos.
- El puesto podrá habilitarse, pausarse, reanudarse o cerrarse. Un puesto pausado dejará de recibir nuevas asignaciones. Los turnos ya asignados se conservarán hasta que se les dé una resolución conforme a la política aplicable.
- El supervisor podrá consultar colas, puestos, tiempos de espera y estados. Podrá reasignar a un puesto elegible y registrar el motivo. El servidor comprobará que el estado del turno permita la operación al momento de ejecutarla.
- El cierre de jornada mostrará los turnos pendientes y en atención y exigirá que se atiendan o se resuelvan mediante una acción autorizada. La consulta por jornada y servicio incluirá turnos emitidos, atendidos y ausentes, y tiempos entre emisión, primer llamado, inicio y fin de atención cuando existan los eventos necesarios.

## 7. Reglas de turnos, colas y asignación

### 7.1 Identificación y estados

Cada turno tendrá un identificador interno único, un código público y una fecha y hora de emisión registrada por el servidor. Los códigos serán distinguibles entre los turnos que puedan aparecer simultáneamente en una misma pantalla. Los estados mínimos son pendiente, llamado, en atención, finalizado, ausente y cancelado. La asignación de una ventanilla se registrará como un evento independiente. Repetir el llamado registrará un evento adicional para el mismo turno.

### 7.2 Orden de atención y preferencia

El administrador podrá configurar por cola o servicio, según corresponda, el ordenamiento de turnos y la asignación de ventanillas de forma independiente.

| Regla | Modalidades mínimas |
|---|---|
| Ordenamiento | Orden de emisión por defecto, prioridad configurable con orden de emisión entre turnos de igual prioridad, y alternancia ponderada entre servicios atendidos por un conjunto común de ventanillas. |
| Asignación | Reserva para la ventanilla fija indicada en el botón final, asignación a solicitud de un operador elegible y asignación automática a una ventanilla elegible y disponible. |
| Selección automática de puesto | Rotación entre puestos elegibles o selección del puesto que lleve más tiempo disponible, con desempates documentados. |

El sistema admitirá atención preferencial para pacientes con discapacidad, personas mayores, embarazadas y otras condiciones definidas por el hospital. Cuando la regla preferencial esté habilitada, los turnos preferenciales elegibles se seleccionarán antes que los ordinarios elegibles. Entre turnos del mismo nivel sujetos a orden cronológico se utilizará la hora original de emisión. La preferencia aplicará al elegir el siguiente turno y respetará la elegibilidad y la reserva de destino fijo.

Cuando el flujo solicite RUT y la ficha indique una preferencia vigente, el servidor la aplicará al emitir. Durante la etapa inicial se propone permitir que un funcionario autorizado marque como preferencial un turno pendiente desde la SPA de ventanilla. El cambio quedará limitado al turno, actualizará su posición y registrará el usuario y la hora en la bitácora. La ficha continuará almacenando solo el RUT.

### 7.3 Destino y disponibilidad

- **Destino fijo.** Reservar el turno para la ventanilla configurada. Ante indisponibilidad, aplicar la política definida para ese servicio. Las modalidades serán conservar el turno en espera, suspender nuevas emisiones con aviso en el tótem o redirigir a una ventanilla elegible autorizada.
- **Sin destino fijo.** Incorporar el turno a la cola del servicio y asignarlo únicamente a un puesto autorizado, con operador activo y disponibilidad para recibirlo.
- **Concurrencia.** Seleccionar y asignar el turno en una operación indivisible para que se asigne a un único puesto. Los reintentos de la misma operación deberán conservar un único efecto.
- **Cambios.** Registrar la regla aplicada, el destino y el motivo de cada reasignación. Los cambios de configuración conservarán las asignaciones ya efectuadas. El proveedor documentará su efecto sobre los turnos pendientes.

### 7.4 Devolución a la cola

Un turno devuelto volverá por defecto a su cola asignada con estado pendiente. Conservará código, prioridad y **fecha y hora original de emisión del ticket**. Se reincorporará en la posición que determine la regla vigente con esa hora de emisión, y el motivo, responsable y hora de devolución quedarán en la bitácora. Por ejemplo, si A012 se emitió antes de A013 y ambos siguen pendientes en el mismo nivel de prioridad y orden cronológico, A012 se ubicará antes que A013 aunque haya sido devuelto después.

## 8. Registro de pacientes e integración futura

| Etapa | Comportamiento |
|---|---|
| Inicial | Al confirmar el turno en un flujo con RUT, el servidor buscará o creará la ficha usando el RUT normalizado como identificador único y vinculará el turno a ella. El RUT será el único dato del paciente almacenado. Un flujo sin captura de RUT podrá emitir sin crear una ficha. |
| Integración con el maestro de pacientes | El sistema completará o actualizará la ficha por RUT con datos demográficos básicos, previsión e indicador de atención preferencial. Las condiciones preferenciales deberán distinguirse como temporales o de por vida. En las temporales deberá poder determinarse la vigencia. La actualización conservará la ficha existente y sus vínculos con turnos previos. |

La ausencia de información sobre preferencia en la ficha se tratará como dato desconocido. La consulta de la ficha se limitará a perfiles autorizados. Tras la integración, una condición temporal vigente otorgará prioridad en nuevas emisiones. Una condición de por vida otorgará prioridad mientras figure activa en el maestro. El hospital definirá los campos demográficos, la vigencia informada por el maestro y los plazos de conservación de datos.

## 9. Seguridad, continuidad y entrega

- La administración y la ventanilla requerirán cuentas individuales. El servidor validará permisos en cada operación y permitirá revocar los accesos de usuarios y equipos. Las SPA de tótem y pantalla tendrán acceso limitado a las operaciones y datos de cada equipo.
- La bitácora registrará emisiones, llamados, cambios de estado, asignaciones, devoluciones, cambios de prioridad, aperturas y cierres de jornada y cambios de configuración. Cada evento incluirá fecha y hora del servidor, turno cuando corresponda, y usuario o dispositivo responsable. Se utilizará el identificador interno del turno y se excluirá el RUT.
- Los turnos confirmados y su estado persistirán ante reinicios. El proveedor entregará procedimientos de respaldo y restauración de datos y configuración y demostrará la recuperación en un ambiente de prueba.
- El proveedor declarará los requisitos del servidor y de la red, la capacidad simultánea, la latencia de actualización, los navegadores compatibles y las condiciones de instalación y mantenimiento. La recepción comprobará estos valores bajo la carga definida por el hospital.
- La entrega incluirá inventario de equipos y licencias, documentación de instalación y respaldo, manuales de administración, operación y mantenimiento, y capacitación para administradores y operadores.

## 10. Casos de uso

| ID | Caso y actor principal | Flujo esperado y excepciones |
|---|---|---|
| CU-01 | Configurar servicios, colas y ventanillas. Administrador. | Crea el servicio, define horario y prefijo, lo vincula a una cola y habilita los puestos elegibles. Puede compartir la cola con otros servicios. Si deshabilita el servicio, se detienen nuevas emisiones y se conservan los turnos existentes. |
| CU-02 | Diseñar y publicar un flujo. Administrador. | Configura los pasos y botones, vincula cada final a un servicio y, opcionalmente, a un puesto fijo. Previsualiza, publica y asigna el flujo. La publicación rechaza rutas inválidas y destinos sin autorización. |
| CU-03 | Configurar y consultar la pantalla. Administrador y usuario de atención. | El administrador selecciona las colas y cantidades visibles. La SPA presenta llamados, próximos e historial. Si pierde comunicación, informa el estado y se recupera al reconectar. |
| CU-04 | Administrar cuentas y permisos. Administrador. | Asigna roles, ámbitos y puestos, y revoca accesos. Una operación no autorizada se rechaza sin cambios de estado. |
| CU-05 | Abrir jornada y habilitar un puesto. Supervisor u operador autorizado. | Abre o recupera la jornada activa. El operador abre por separado un puesto autorizado. Las solicitudes simultáneas de apertura recuperan la misma jornada. |
| CU-06 | Obtener un turno. Usuario de atención. | Navega, ingresa los datos requeridos y pulsa el botón final. El servidor registra el turno, vincula la ficha si hay RUT y aplica la preferencia vigente cuando corresponda. El tótem muestra e imprime el código. Permite corregir, retroceder o cancelar antes de emitir y recuperar una emisión confirmada ante un reintento. |
| CU-07 | Configurar reglas de atención. Administrador. | Define algoritmos, prioridades, ponderaciones, desempates y política ante indisponibilidad. El servidor registra los cambios y conserva asignaciones existentes. |
| CU-08 | Seleccionar y asignar un turno. Operador o servidor. | Selecciona un turno elegible según la regla y lo asigna a un único puesto, de forma manual o automática. Respeta la reserva fija y aplica la política de indisponibilidad. |
| CU-09 | Llamar, atender o devolver un turno. Operador. | Publica el llamado y registra inicio y fin de atención. Puede repetirlo, marcar inasistencia o devolver el turno con motivo, conservando cola, prioridad y hora de emisión. |
| CU-10 | Gestionar disponibilidad del puesto. Operador. | Pausa, reanuda o cierra su puesto. La elegibilidad para recibir turnos se actualiza. Si un turno ya asignado requiere otro destino, se aplica la política o se solicita una resolución autorizada. |
| CU-11 | Supervisar y resolver excepciones. Supervisor. | Consulta colas y tiempos. Reasigna a un puesto elegible, previa validación del estado vigente y registro del motivo. |
| CU-12 | Cerrar jornada y consultar resultados. Supervisor u operador autorizado. | Revisa y resuelve turnos activos antes de cerrar. El supervisor consulta indicadores por jornada y servicio. El servidor bloquea el cierre si quedan turnos sin resolución. |
| CU-13 | Otorgar preferencia a un turno. Funcionario autorizado. | Marca un turno pendiente como preferencial. Se recalcula su posición y se registra el cambio. En la etapa inicial la ficha conserva únicamente el RUT. |
| CU-14 | Actualizar la ficha desde el maestro. Sistema maestro de pacientes. | En la etapa de integración se actualizan los datos por RUT y se mantienen los vínculos existentes. En nuevas emisiones se considera la vigencia de la preferencia. |

## 11. Historias de usuario y criterios de aceptación

| ID | Historia | Criterios de aceptación | Casos |
|---|---|---|---|
| HU-01 | Como usuario de atención, quiero navegar por categorías para encontrar mi servicio. | Puedo retroceder y cambiar de opción. La emisión se solicita al pulsar el último botón del servicio. | CU-02, CU-06 |
| HU-02 | Como usuario de atención, quiero corregir el RUT si el servicio lo requiere. | El campo obligatorio impide continuar con un RUT inválido. Se admiten formatos con y sin separadores. Un flujo de botones funciona sin identificación. | CU-02, CU-06 |
| HU-03 | Como usuario de atención, quiero obtener un comprobante con mi código. | El código coincide en el tótem, el ticket y la cola. La repetición conserva un único turno. Si falla la impresión, se muestra el código confirmado. | CU-06 |
| HU-04 | Como usuario de atención, quiero saber cuándo me llaman y dónde debo ir. | La pantalla distingue los llamados vigentes, próximos e historial. Al llamar se muestra código y destino. Se excluye el RUT y los demás datos personales de las vistas públicas y el ticket. | CU-03, CU-06, CU-09 |
| HU-05 | Como administrador, quiero publicar flujos por tótem para ajustar la oferta al lugar. | Dos tótems pueden compartir un flujo o usar recorridos distintos sin reinstalación. Una sesión iniciada conserva su versión y el servidor verifica la disponibilidad al emitir. | CU-01, CU-02 |
| HU-06 | Como administrador, quiero definir los servicios y destinos que puede usar cada ventanilla. | Dos botones del mismo servicio pueden tener destinos autorizados distintos. Sin destino fijo, el turno ingresa a la cola del servicio. Se rechazan destinos no autorizados. | CU-01, CU-02, CU-08 |
| HU-07 | Como administrador, quiero configurar el orden y la asignación de forma independiente. | Puedo seleccionar las modalidades aplicables. Con datos de entrada conocidos, cada regla produce el resultado y los desempates documentados. | CU-07, CU-08 |
| HU-08 | Como operador, quiero abrir mi puesto y recibir el turno que me corresponda. | El puesto debe estar disponible y autorizado. Recibo un turno por solicitud o automáticamente según configuración. Dos puestos no reciben el mismo turno. | CU-05, CU-08 |
| HU-09 | Como operador, quiero llamar y registrar el resultado de la atención. | El llamado actualiza la pantalla. Repetirlo conserva el código y registra un evento. Puedo registrar la atención o inasistencia según mis permisos. | CU-09 |
| HU-10 | Como operador, quiero pausar mi puesto cuando no pueda recibir turnos. | En pausa no se asignan nuevos turnos. Al reanudar, se restablece la elegibilidad. Para un destino fijo se aplica la política configurada. | CU-08, CU-10 |
| HU-11 | Como supervisor, quiero revisar la cola y resolver asignaciones que no puedan atenderse. | Puedo consultar tiempo de espera, estado y destino. La reasignación exige un puesto elegible y registra destino anterior, nuevo, motivo y responsable. | CU-11 |
| HU-12 | Como supervisor, quiero cerrar la jornada y consultar sus resultados. | Se exige resolver los turnos activos antes del cierre. La consulta muestra cantidades por servicio y tiempos calculables. | CU-05, CU-12 |
| HU-13 | Como administrador, quiero que cada pantalla muestre las colas de su sala. | Puedo configurar conjuntos de colas y tamaños de historial distintos. Tras reconectar, se recupera la vista vigente. | CU-03 |
| HU-14 | Como administrador, quiero limitar el acceso según el rol y el dispositivo. | Los operadores acceden a sus puestos autorizados y una pantalla consulta solo su vista. La revocación impide operaciones protegidas. | CU-04 |
| HU-15 | Como paciente con atención preferencial, quiero que mi turno reciba la prioridad correspondiente. | Un turno preferencial elegible precede a uno ordinario elegible. En el mismo nivel con orden cronológico se respeta la hora original. Se muestran públicamente el código y el destino. | CU-06, CU-08 |
| HU-16 | Como funcionario autorizado, quiero dar preferencia a un turno pendiente durante la etapa inicial. | Se actualiza el orden y se registra el cambio. Se impide la acción sin permiso. La ficha sigue guardando solo el RUT. | CU-13 |
| HU-17 | Como operador, quiero que un turno devuelto conserve el orden que le corresponde por emisión. | Vuelve a la misma cola como pendiente, con código, prioridad y hora de emisión originales. El motivo y la hora de devolución quedan registrados. | CU-09 |
| HU-18 | Como administrador, quiero una sola ficha por RUT para completarla con el maestro en el futuro. | Dos formatos del mismo RUT vinculan sus turnos a una ficha. Inicialmente la ficha solo guarda el RUT. Los flujos sin captura pueden emitir sin ficha. | CU-06, CU-14 |
| HU-19 | Como supervisor, quiero que la vigencia informada por el maestro se aplique a nuevas emisiones. | Una preferencia temporal vigente y una de por vida activa se aplican. Una temporal vencida deja de aplicarse. Se conservan los vínculos de la ficha y se distingue el dato desconocido. | CU-06, CU-14 |

## 12. Escenarios y pruebas de recepción

Las pruebas de integración con el maestro corresponden a la etapa futura. Las demás se ejecutarán sobre la entrega inicial, según las funciones habilitadas por el hospital.

| ID | Escenario y ejecución | Resultado esperado |
|---|---|---|
| PR-01 | Configurar dos tótems con recorridos distintos y publicar un cambio en uno. | Cada equipo muestra su flujo. Solo el equipo seleccionado recibe el cambio sin reinstalación. Una sesión iniciada conserva su versión. |
| PR-02 | Completar un flujo con categorías y RUT obligatorio y otro formado por botones. | El dato inválido señala el campo y permite corregirlo. El flujo sin RUT emite sin ficha. Ambos recorridos emiten al pulsar el botón final. |
| PR-03 | Retroceder, cancelar y dejar vencer sesiones con datos ingresados. | Retroceder permite cambiar la selección. Cancelar y vencer limpian los datos y vuelven al inicio. |
| PR-04 | Emitir, pulsar dos veces y simular falla de impresión tras la confirmación. | Hay una emisión. El código de la cola coincide con el del tótem y del comprobante o reimpresión. Ante la falla se muestra el código confirmado. |
| PR-05 | Interrumpir la respuesta después de que el servidor registre el turno y reintentar. | El tótem recupera el código original. Hay un único turno y un único evento de emisión. |
| PR-06 | Emitir un turno con RUT y ventanilla fija y otro sin destino previo. | El primero queda reservado al puesto autorizado. El segundo ingresa a la cola y se asigna según la regla y la elegibilidad. Al llamar, la pantalla muestra el destino. |
| PR-07 | Pausar o cerrar un puesto fijo y repetir con las tres políticas de indisponibilidad. | El turno queda en espera, la emisión se suspende con aviso o se utiliza un destino alternativo autorizado. Se registra cualquier reasignación. |
| PR-08 | Solicitar simultáneamente el único turno elegible desde dos puestos. | Solo un puesto recibe la asignación. El otro obtiene el estado actualizado. La pantalla anuncia el turno al realizarse el llamado. |
| PR-09 | Probar cada algoritmo con tiempos, prioridades, pesos y disponibilidad conocidos, incluyendo una cola compartida. | El orden, la asignación, los desempates y la secuencia pública coinciden con las reglas documentadas. |
| PR-10 | Cursar llamados paralelos, repetir uno y revisar dos pantallas con configuraciones distintas. | Se distinguen llamados vigentes y destinos, llamado más reciente, próximos e historial. La repetición conserva el código y genera un nuevo evento. Cada pantalla muestra sus colas. |
| PR-11 | Abrir la jornada en paralelo desde dos sesiones y completar un ciclo de atención. | Se recupera la misma jornada. Se registran emisión, asignación, llamado, inicio y fin. Los resultados se consultan por jornada y servicio. |
| PR-12 | Intentar cerrar con un turno pendiente y otro en atención y luego resolver ambos. | El cierre identifica los turnos y se bloquea hasta registrar su resolución. Se conservan los eventos para su consulta. |
| PR-13 | Desconectar una pantalla, reiniciar el servidor y reconectar. | La pantalla indica la pérdida de comunicación y recupera la vista vigente. Los turnos confirmados persisten. |
| PR-14 | Probar acciones fuera del rol, un dispositivo fuera de su ámbito y accesos revocados. | El servidor impide la operación o consulta protegida sin alterar el estado. |
| PR-15 | Restaurar un respaldo en un ambiente de prueba. | Se recuperan la configuración y los registros incluidos en el respaldo. |
| PR-16 | Revisar el comprobante, la pantalla y la bitácora tras una emisión con RUT. | El RUT está ausente de las tres salidas. El turno y los eventos se vinculan mediante el identificador interno. |
| PR-17 | Otorgar preferencia desde una cuenta autorizada y repetir desde otra sin permiso. | Cambia el orden para el turno autorizado, queda constancia en la bitácora y la ficha sigue guardando solo el RUT. La acción sin permiso se rechaza. |
| PR-18 | Devolver un turno más antiguo que otro pendiente del mismo nivel y con orden cronológico. | Vuelve a la misma cola por delante del turno más reciente. Conserva código, prioridad y hora de emisión. |
| PR-19 | Emitir con dos formatos válidos del mismo RUT y probar emisiones simultáneas. | Se crea una sola ficha para el RUT normalizado y los turnos quedan vinculados a ella. |
| PR-20 | Sincronizar fichas con preferencia temporal vigente, temporal vencida, de por vida activa y desconocida. | Las fichas existentes se actualizan por RUT sin perder vínculos. Las nuevas emisiones aplican preferencia solo a las condiciones vigentes o activas. Prueba de la etapa de integración. |
| PR-21 | Deshabilitar un servicio con turnos en espera e intentar una nueva emisión. | El tótem informa la indisponibilidad y los operadores pueden resolver los turnos anteriormente emitidos. |
| PR-22 | Operar con la carga acordada y sin acceso a Internet, manteniendo la red interna. | Los flujos esenciales funcionan en la red interna y se verifican los límites acordados de concurrencia y latencia. |

## 13. Diagramas de ejemplo

Los diagramas están escritos en Mermaid. Ilustran un recorrido con y sin captura de RUT, y un ejemplo de atención con devolución a la cola.

### 13.1 Emisión en el tótem

```mermaid
flowchart TD
    A["Inicio en el tótem"] --> B["Elegir categoría o servicio"]
    B --> C{"¿El flujo solicita RUT?"}
    C -->|Sí| D["Ingresar RUT"]
    D --> E{"¿RUT válido?"}
    E -->|No| D
    E -->|Sí| F["Pulsar botón final del servicio"]
    C -->|No| F
    F --> G{"¿Servidor confirma emisión?"}
    G -->|No| H["Informar incidencia y recuperar resultado al reintentar"]
    H --> G
    G -->|Sí| I["Mostrar código y solicitar impresión"]
    I --> J{"¿Impresión correcta?"}
    J -->|Sí| K["Entregar comprobante"]
    J -->|No| L["Mostrar código confirmado y aviso"]
    K --> M["Limpiar datos y volver al inicio"]
    L --> M
```

### 13.2 Selección, llamado y atención

```mermaid
flowchart TD
    A["Turno registrado en su cola"] --> B["Aplicar el orden vigente y la preferencia"]
    B --> C{"¿Tiene ventanilla fija?"}
    C -->|Sí| D{"¿Puesto disponible?"}
    D -->|Sí| F["Asignar un único puesto"]
    D -->|No| E["Aplicar política de indisponibilidad"]
    E -->|Esperar| D
    E -->|Redirigir| G["Seleccionar puesto alternativo autorizado"]
    E -->|Suspender nuevas emisiones| P["Gestionar los turnos ya emitidos"]
    C -->|No| G
    G --> F
    F --> H["Operador llama al turno"]
    H --> I["Pantalla muestra código y destino"]
    I --> J{"Resultado del llamado"}
    J -->|Acude| K["Iniciar y finalizar atención"]
    J -->|Repetir| H
    J -->|Inasistencia| L["Registrar ausencia"]
    J -->|Devolver| M["Registrar motivo y conservar hora original"]
    M --> A
```

## 14. Parámetros por definir antes de la implementación o recepción

- Cantidades de tótems, pantallas, salas y ventanillas. Carga simultánea esperada, latencia máxima de actualización y objetivos de respaldo y recuperación.
- Servicios que capturan RUT y finalidad de la captura. Plazos de conservación y campos, contrato de integración y vigencia de condiciones informados por el maestro de pacientes.
- Condiciones preferenciales reconocidas por el hospital, colas donde se aplicarán y perfiles autorizados a otorgar preferencia operativa en la etapa inicial.
- Interacción de la preferencia con la alternancia ponderada, ponderaciones y tratamiento de una cola vacía, criterios de desempate, momento de asignación automática y política de indisponibilidad por servicio.
- Duración de la sesión del tótem, alcance de las jornadas y cantidades visibles de próximos turnos y llamados recientes.

## 15. Backlog de desarrollo

Las épicas agrupan entregas funcionales. Cada identificador TD corresponde a una tarea que se puede registrar por separado en un gestor de desarrollo. Las historias HU-01 a HU-19 conservan sus criterios de aceptación de la sección 11. Los casos CP de la sección 16 detallan cómo verificarlos y las pruebas PR de la sección 12 se mantienen como referencia de recepción.

### 15.1 Épicas y orden sugerido

| Épica | Resultado de la entrega | Historias | Dependencias principales |
|---|---|---|---|
| EP-01 Plataforma, accesos y continuidad | Servidor desplegable, acceso por rol y registros recuperables. | HU-14, HU-20 | Base del proyecto. La recuperación se verifica de nuevo con turnos reales de prueba. |
| EP-02 Administración de servicios y flujos | Configuración central de servicios, puestos y recorridos publicables por tótem. | HU-05, HU-06 | EP-01. |
| EP-03 Autoservicio y registro inicial | Navegación táctil, validación, emisión, impresión y ficha inicial por RUT. | HU-01, HU-02, HU-03, HU-18 | EP-01 y configuración de EP-02. |
| EP-04 Motor de atención | Ordenamiento, asignación, preferencia y devolución consistentes. | HU-07, HU-15, HU-16, HU-17 | Configuración de EP-02 y emisión de EP-03. La acción manual de preferencia se integra con EP-05. |
| EP-05 Ventanilla y supervisión | Jornada, puesto, llamado, gestión de excepciones y consulta de resultados. | HU-08, HU-09, HU-10, HU-11, HU-12 | EP-01 y motor básico de EP-04. |
| EP-06 Pantallas de sala | Próximos, llamados vigentes e historial por pantalla. | HU-04, HU-13 | Configuración de EP-02 y eventos de EP-03 a EP-05. |
| EP-07 Integración con maestro de pacientes | Actualización de fichas y aplicación de la preferencia por vigencia. | HU-19 | Ficha de EP-03, regla preferencial de EP-04 y contrato de integración acordado. |

**HU-20.** Como administrador, quiero respaldar y recuperar la información del sistema para restablecer la operación del hospital tras una falla. El criterio de aceptación es restaurar en un ambiente de prueba un respaldo con configuración, turnos confirmados y bitácora, y poder consultar los registros recuperados.

### 15.2 Tareas por historia

| Épica | Historia | Tareas de desarrollo | Validación |
|---|---|---|---|
| EP-01 | HU-14 Definir acceso por rol y equipo | **TD-01** Implementar cuentas individuales, autenticación, roles y permisos por puesto. **TD-02** Registrar dispositivos, aplicar su ámbito en el servidor y permitir la revocación. | CP-01 |
| EP-01 | HU-20 Recuperar la operación | **TD-03** Automatizar el respaldo y la restauración de datos y configuración, incluida la bitácora. **TD-04** Preparar despliegue local con HTTPS, inventario, manuales, capacitación y procedimiento de reinicio. | CP-02 |
| EP-02 | HU-05 Gestionar flujos por tótem | **TD-05** Implementar editor y previsualización de pasos, botones, campos y validaciones. **TD-06** Validar el grafo y publicar versiones por perfil o equipo, conservando la versión de las sesiones abiertas. | CP-03 |
| EP-02 | HU-06 Configurar servicios, colas y destinos | **TD-07** Implementar administración de servicios, horarios, prefijos, colas compartidas y elegibilidad de puestos. **TD-08** Configurar y validar el destino fijo opcional del botón final y su política de indisponibilidad. | CP-04, CP-11 |
| EP-03 | HU-01 Navegar hacia un servicio | **TD-09** Construir la SPA táctil en modo quiosco, con navegación por pasos y regreso. **TD-10** Implementar cancelación, expiración y limpieza de datos. | CP-05 |
| EP-03 | HU-02 Validar el RUT | **TD-11** Implementar campos obligatorios u opcionales, normalización y dígito verificador en la SPA y el servidor. | CP-05 |
| EP-03 | HU-03 Obtener el comprobante | **TD-12** Implementar emisión idempotente y códigos públicos distinguibles en cada pantalla. **TD-13** Integrar impresión térmica sin diálogo, reimpresión del código y avisos de falla en el tótem. Informar el estado de la impresora cuando el equipo lo entregue. | CP-06, CP-07 |
| EP-03 | HU-18 Reutilizar la ficha por RUT | **TD-14** Crear la tabla inicial con RUT normalizado único y vincularla al turno dentro de la operación de emisión. Mantener el vínculo opcional para recorridos sin RUT. | CP-08 |
| EP-04 | HU-07 Ordenar y asignar de forma independiente | **TD-15** Implementar orden cronológico, prioridad y alternancia ponderada con parámetros y desempates documentados. **TD-16** Implementar selección manual y automática, reserva fija, rotación, mayor tiempo disponible y asignación atómica. **TD-17** Exponer la configuración de algoritmos y registrar la regla aplicada sin alterar asignaciones vigentes. | CP-09, CP-10, CP-11 |
| EP-04 | HU-15 Recibir atención preferencial | **TD-18** Incorporar prioridad al turno y aplicar la regla preferencial en las colas habilitadas, respetando los destinos elegibles. | CP-12 |
| EP-04 | HU-16 Otorgar preferencia operativa | **TD-19** Añadir la acción de ventanilla para priorizar turnos pendientes, validar permisos y registrar el cambio. Tarea sujeta a confirmación de la modalidad propuesta para la etapa inicial. | CP-12 |
| EP-04 | HU-17 Devolver a la cola | **TD-20** Implementar la devolución con motivo y reincorporar el mismo turno con su cola, prioridad y hora de emisión original. | CP-13 |
| EP-05 | HU-08 Habilitar puesto y recibir turnos | **TD-21** Implementar la apertura idempotente de jornada y la habilitación independiente del puesto. **TD-22** Construir en la SPA la vista de colas autorizadas y las acciones de solicitar o recibir un turno. | CP-10, CP-14 |
| EP-05 | HU-09 Llamar y registrar la atención | **TD-23** Implementar llamado, repetición, inicio, fin e inasistencia con transiciones validadas y bitácora. **TD-24** Conectar las acciones de atención y devolución con la SPA de ventanilla. | CP-13, CP-15 |
| EP-05 | HU-10 Controlar la disponibilidad | **TD-25** Implementar pausa, reanudación y cierre de puesto, y actualizar su elegibilidad en el motor. | CP-11, CP-14 |
| EP-05 | HU-11 Supervisar y resolver excepciones | **TD-26** Implementar vista de colas, tiempos y puestos. **TD-27** Implementar reasignación con validación del estado vigente y del nuevo destino, motivo y bitácora. | CP-16 |
| EP-05 | HU-12 Cerrar jornada y revisar resultados | **TD-28** Implementar revisión y cierre con resolución autorizada de turnos activos. **TD-29** Calcular y mostrar conteos y tiempos por jornada y servicio a partir de eventos. | CP-17 |
| EP-06 | HU-04 Mostrar el estado de atención | **TD-30** Construir la SPA pública para vigentes, próximos e historial y actualizarla con los eventos del servidor. Limitar los datos públicos al código, destino y rótulos configurados. | CP-15, CP-18 |
| EP-06 | HU-13 Configurar pantallas por sala | **TD-31** Implementar configuración por dispositivo y recuperación de su vista al reconectar. **TD-32** Mostrar el estado de conexión y registrar la última comunicación de tótems y pantallas para supervisión. | CP-18 |
| EP-07 | HU-19 Aplicar la vigencia del maestro | **TD-33** Acordar y documentar el contrato de integración y ampliar el modelo con demografía, previsión y preferencia. **TD-34** Implementar actualización por RUT conservando vínculos y calcular la preferencia vigente al emitir. | CP-19 |

### 15.3 Secuencia de implementación

1. **Base operativa.** Desplegar el servidor, implementar accesos y registrar servicios, puestos y equipos.
2. **Primer recorrido completo.** Publicar un flujo directo, emitir e imprimir un ticket, abrir jornada, asignar por orden de emisión y llamar desde la ventanilla hacia una pantalla.
3. **Cobertura de la entrega inicial.** Agregar recorridos con RUT, destinos fijos, algoritmos alternativos, prioridad, devoluciones, supervisión y pruebas de continuidad. La modalidad de preferencia operativa requiere la confirmación indicada en TD-19.
4. **Etapa de integración.** Habilitar la sincronización con el maestro y verificar los datos y la vigencia de la preferencia con el contrato acordado.

Una tarea se considera terminada cuando está integrada en su aplicación o servicio, puede invocarse por su punto de entrada habitual, cumple los criterios de la historia y cuenta con evidencia del caso CP correspondiente. Los casos de lógica y concurrencia se pueden automatizar con datos sintéticos. Los de impresión, quiosco y recuperación deberán comprobarse también con el equipamiento y el entorno de recepción.

## 16. Casos de prueba ejecutables por QA

Usar datos sintéticos y una jornada de prueba. Salvo que un caso indique otro estado, las ventanillas V1 y V2 están habilitadas para el servicio A, V3 atiende solo el servicio B y la cola A usa orden de emisión. Para probar reglas, cargar las horas indicadas con un reloj controlado. Los casos vinculados a TD-19 se aplican si se confirma esa modalidad.

| ID | Nivel y referencia | Preparación y pasos | Resultado esperado |
|---|---|---|---|
| CP-01 | Integración. PR-14. | Autorizar al operador solo en V1. Intentar operar V2 desde el cliente y mediante la interfaz del servidor. Revocar el acceso y repetir una operación en V1. Intentar consultar una pantalla ajena con la identidad de otro equipo. | Las solicitudes fuera del ámbito y las posteriores a la revocación se rechazan. Los turnos y la configuración permanecen intactos. |
| CP-02 | Recepción. PR-13, PR-15, PR-22. | Emitir y llamar A001. Respaldar, restaurar en ambiente de prueba y consultar el registro. Reiniciar el servidor. Operar el circuito completo con la red local activa e Internet desconectado y medir bajo la carga acordada. | Se recuperan configuración, A001 y sus eventos. El reinicio conserva el último estado confirmado. Las funciones locales operan y las mediciones cumplen los límites acordados. |
| CP-03 | Extremo a extremo. PR-01. | Asignar un perfil compartido a dos tótems y un perfil individual a un tercero. Abrir una sesión y publicar cambios en el perfil compartido. Intentar publicar un flujo cuyo único destino no existe. | Las sesiones nuevas de los dos primeros reciben el cambio y la sesión activa conserva su versión. El tercero mantiene su configuración. El flujo inválido se rechaza con el paso identificado. |
| CP-04 | Integración. PR-06, PR-21. | Configurar para A un botón sin destino y otro fijo a V1. Intentar un destino fijo V3. Emitir con ambas opciones válidas. Deshabilitar A y repetir la emisión. | V3 se rechaza. El turno sin destino entra en cola y el fijo queda reservado a V1. Deshabilitar A impide nuevas emisiones y permite gestionar las ya confirmadas. |
| CP-05 | Extremo a extremo. PR-02, PR-03. | Abrir Categoría → Subcategoría → RUT → Servicio. Ingresar un RUT con dígito incorrecto y luego uno válido. Retroceder, cancelar y repetir dejando vencer la sesión. Completar un flujo solo con botones. | El dato inválido bloquea el avance. El dato válido permite llegar al servicio. Retroceder permite cambiar la selección. Cancelación y expiración limpian la sesión. El flujo de botones emite al pulsar el botón final. |
| CP-06 | Integración. PR-04, PR-05. | Enviar dos veces la misma solicitud de emisión. Cortar la respuesta después de confirmar la transacción y reintentar con el mismo identificador. | Se recupera el mismo código. El servidor conserva un turno y un solo evento de emisión. |
| CP-07 | Equipamiento. PR-04, PR-16. | Dejar la impresora sin papel tras confirmar la emisión. Verificar el tótem, reponer papel y reimprimir el mismo turno en modo quiosco. | Se muestra el código confirmado y el aviso. El ticket coincide con la cola y muestra servicio, código y hora sin datos del paciente. La reimpresión no crea otro turno ni abre un diálogo. |
| CP-08 | Integración. PR-16, PR-19. | Emitir simultáneamente con dos formatos del mismo RUT válido. Emitir luego mediante un flujo sin RUT. Inspeccionar fichas, vínculos y bitácora. | Existe una ficha con el RUT normalizado y los dos turnos la referencian. La ficha inicial guarda solo el RUT. El tercer turno no genera ficha y la bitácora omite el RUT. |
| CP-09 | Unitaria. PR-09. | Probar tres turnos ordinarios ingresados fuera de orden en el conjunto de prueba. Luego probar alternancia con pesos A=2 y B=1, ambas colas abastecidas y el ciclo configurado a partir de A. Repetir con B vacía y con marcas de tiempo iguales. | El modo cronológico usa la emisión. En el ejemplo ponderado, si el ciclo acordado es A, A, B, la secuencia lo reproduce. Con cola vacía o empate se obtiene el resultado fijado en la regla documentada. |
| CP-10 | Integración. PR-08, PR-09. | Lanzar desde V1 y V2 dos solicitudes simultáneas para un único turno de A. Con otro turno, probar selección automática con V2 disponible desde antes que V1. Probar también rotación comenzando por V1. | Solo una solicitud asigna el primer turno. Si se usa mayor tiempo disponible, se elige V2. En rotación, dos asignaciones sucesivas con ambos puestos elegibles eligen V1 y V2. V3 queda fuera de la selección. |
| CP-11 | Extremo a extremo. PR-06, PR-07. | Pausar V1 y seleccionar en el tótem un servicio con destino fijo V1. Repetir con política de espera, suspensión y redirección a V2. Reanudar V1. | En espera se conserva la reserva. En suspensión se bloquea la nueva emisión y se muestra el aviso. En redirección se usa el destino autorizado. Reanudar restablece la elegibilidad de V1. |
| CP-12 | Integración. PR-09, PR-17. | Cargar A001 ordinario a las 09:00, A002 preferencial a las 09:05 y A003 preferencial a las 09:10. Solicitar los tres estando todos elegibles. Si aplica TD-19, marcar un nuevo turno como preferencial primero con cuenta sin permiso y luego con cuenta autorizada. | El orden es A002, A003 y A001. La acción sin permiso se rechaza. La acción autorizada cambia el orden y registra responsable y hora sin enriquecer la ficha inicial ni exponer el motivo en pantalla. |
| CP-13 | Integración. PR-18. | Emitir A012 a las 09:00 y A013 a las 09:03 con igual prioridad. Llamar A012 y devolverlo a las 09:10 con motivo mientras A013 sigue pendiente. | A012 vuelve pendiente delante de A013 en la misma cola. Conserva código, prioridad y emisión de las 09:00. La devolución registra las 09:10 y el motivo. |
| CP-14 | Extremo a extremo. PR-11. | Abrir la misma jornada simultáneamente desde dos sesiones. Habilitar V1 y V2. Pausar y cerrar V1 mientras V2 sigue operando. | Existe una única jornada activa. V1 deja de recibir turnos. V2 conserva su operación y la jornada sigue activa. |
| CP-15 | Extremo a extremo. PR-10, PR-11. | Asignar A001 a V1 y A002 a V2. Llamar ambos, repetir A001, finalizar A001 y marcar A002 ausente. Revisar pantalla y bitácora. | La asignación se registra antes del llamado público. Se muestran los destinos correctos y se destaca el último llamado. La repetición conserva el código. Los estados y eventos finales coinciden con las acciones. |
| CP-16 | Integración. CU-11. | Reasignar un turno de A desde V1 a V2 con motivo. Intentar reasignarlo a V3. En otra sesión finalizar el turno antes de guardar una reasignación abierta. | El primer cambio registra destino anterior, destino nuevo y motivo. El destino inelegible y la acción sobre el turno finalizado se rechazan. |
| CP-17 | Extremo a extremo. PR-12. | Intentar cerrar con un turno pendiente y otro en atención. Resolver ambos según permisos y cerrar. Consultar por servicio con un turno emitido a las 09:00, llamado a las 09:04, iniciado a las 09:05 y finalizado a las 09:10. | Se bloquea el primer cierre y se permite el segundo. Para el turno de prueba figuran cuatro minutos hasta el primer llamado, un minuto desde el llamado hasta el inicio y cinco minutos de atención. |
| CP-18 | Extremo a extremo. PR-10, PR-13. | Configurar una pantalla para A y otra para B con distintos límites de historial. Desconectar la de A, emitir y llamar otro turno en A y reconectar. | Cada pantalla muestra solo sus colas y límites. La desconectada informa estado desactualizado y recupera automáticamente llamados, próximos e historial vigentes. |
| CP-19 | Integración futura. PR-20. | Preparar fichas solo con RUT y turnos previos. Sincronizar casos con preferencia temporal vigente, vencida, de por vida activa y desconocida. Emitir nuevos turnos para esos RUT. | Se actualizan las fichas por RUT, se conservan los vínculos y se guardan los campos acordados. Solo las preferencias vigentes o activas elevan la prioridad. El valor desconocido permanece diferenciado. |

## 17. Plan sugerido de sprints

Se proponen **seis sprints de dos semanas** para llegar a un piloto con el alcance inicial y **un sprint posterior** para integrar el maestro de pacientes. Las doce semanas iniciales son una referencia de planificación, sujeta a la capacidad del equipo y a la disponibilidad de equipos para pruebas. Durante cada sprint se ejecutarán los casos aplicables al alcance entregado. Cuando un caso cubra tareas de varios sprints, se completará al integrar esas tareas.

| Sprint | Objetivo y tareas | Criterio de salida |
|---|---|---|
| **S1. Plataforma y configuración básica** | TD-01, TD-02, TD-04 y TD-07. Desplegar el servidor en un entorno de prueba con HTTPS, habilitar cuentas y dispositivos y configurar el primer servicio, cola y puestos. Iniciar la documentación de instalación y actualizarla durante el proyecto. | Un operador accede únicamente a su puesto autorizado. Se registra un tótem y una pantalla con ámbitos propios. CP-01 aprobado. |
| **S2. Emisión e impresión en el tótem** | TD-05, TD-06, TD-09 a TD-14. Publicar recorridos por tótem, navegar por categorías, capturar y validar el RUT cuando corresponda, emitir sin duplicados e imprimir en hardware. | Un recorrido directo y otro con RUT emiten tickets. Se comprueban publicación, cancelación, expiración, reintento, falla de impresión y ficha única por RUT. CP-03 y CP-05 a CP-08 aprobados. |
| **S3. Primer circuito completo de atención** | TD-15 y TD-16 para orden cronológico y asignación manual, TD-21 a TD-24 para apertura, asignación, llamado y registro de atención, y TD-30 y TD-31 para la primera vista de sala. La devolución vinculada a TD-24 se completa en S4. | Desde un ticket emitido, un operador abre su puesto, llama al paciente, muestra el destino en pantalla y registra la atención. Se verifican la asignación simultánea en modo manual de CP-10, la apertura concurrente de CP-14 y el llamado de CP-15. |
| **S4. Reglas de cola, preferencias y excepciones** | TD-08, TD-15 y TD-16 para completar los algoritmos, TD-17 a TD-20, la devolución de TD-24 y TD-25. Incorporar destinos fijos, asignación automática, prioridades, alternancia ponderada y retorno a la cola. Confirmar con el hospital la modalidad inicial de asignación preferencial antes de incorporar TD-19. | El motor respeta elegibilidad, prioridad y hora original de emisión al devolver un turno. Se comprueban las políticas de destino fijo, la pausa del puesto y los algoritmos con datos controlados. CP-04 y CP-09 a CP-14 aprobados en lo que corresponda a la modalidad validada. |
| **S5. Supervisión, cierre y continuidad** | TD-03, TD-26 a TD-29 y TD-32. Completar la supervisión de turnos y dispositivos, las reasignaciones, los indicadores, el cierre de jornada y la restauración del sistema. | El supervisor reasigna con trazabilidad y cierra solo cuando se han resuelto los turnos activos. La pantalla recupera su vista y se demuestra la restauración. CP-16 a CP-18 aprobados y CP-02 verificado en recuperación y reinicio. |
| **S6. Piloto y recepción inicial** | Completar los manuales y la capacitación de TD-04. Ejecutar regresión, probar con los equipos y la carga acordados y resolver los defectos del piloto. | Se completa CP-02 con las pruebas de carga y operación en red interna. Se revisan CP-01 a CP-18 y PR-01 a PR-19, PR-21 y PR-22 según el alcance acordado. El hospital valida el piloto antes del despliegue operativo. |
| **S7. Integración con el maestro de pacientes** | TD-33 y TD-34. Confirmar el contrato, disponer de un entorno de pruebas del maestro, ampliar la ficha y sincronizar por RUT. El sprint puede programarse cuando estén disponibles el contrato, el acceso y los datos de prueba. | CP-19 y PR-20 aprobados. Se conservan los vínculos existentes y la prioridad se aplica según la vigencia informada por el maestro. |

**Validaciones con el hospital.** Antes de S2, disponer de un tótem con su impresora para comprobar el modo quiosco. Antes de S4, acordar las reglas de preferencia, desempate, alternancia y destino fijo. Antes de S6, fijar la carga de recepción, la latencia máxima y los objetivos de respaldo y recuperación. Para iniciar S7, acordar los campos, el mecanismo de actualización y la representación de las condiciones temporales.

## 18. Stack tecnológico y prácticas de implementación

La solución se implementará como un **monolito modular en Python con Django**, desplegado en el servidor central del hospital. La lógica de emisión, jornadas, prioridad y asignación permanecerá en el servidor. Cada aplicación web cliente consumirá la misma API.

| Capa | Tecnología propuesta y aplicación |
|---|---|
| Servidor y API | **Python 3.13, Django 5.2 LTS y Django REST Framework**. Organizar módulos de configuración, dispositivos, turnos, jornadas, pacientes y auditoría. Documentar el contrato de la API con OpenAPI. |
| Persistencia | **PostgreSQL, Django ORM y psycopg**. Almacenar configuración versionada, turnos, fichas y bitácora. Versionar las migraciones en Git. |
| Administración | **Django Admin** para catálogos, dispositivos y permisos. Incorporar una vista administrativa específica para editar, previsualizar y publicar los recorridos del tótem. |
| Aplicaciones cliente | **React, TypeScript y Vite** para las SPA de tótem, pantalla y ventanilla. Compartir el cliente de la API, tipos y componentes cuando sean comunes. |
| Actualizaciones en vivo | **Django Channels, WebSockets y Redis mediante channels_redis**. Las notificaciones se envían a los clientes autorizados por sala o puesto. PostgreSQL conserva el estado que los clientes consultan mediante REST. |
| Impresión | Navegador administrado en modo quiosco y controlador de la impresora. En Windows, evaluar Edge con la política de impresión silenciosa. Si se necesita conocer el resultado de impresión o detectar falta de papel, verificar qué estados expone el equipo y evaluar un servicio local con el SDK del fabricante. |
| Despliegue | VM Linux, **Uvicorn** como servidor ASGI y proxy inverso con HTTPS administrado por TI. Servir las SPA y sus recursos desde la red hospitalaria. |
| Pruebas y observabilidad | **pytest-django con PostgreSQL**, **Playwright** para recorridos y **OpenTelemetry** para métricas y trazas de operación. Validar la impresión en el equipo real. |

### 18.1 Reglas de implementación y validación

1. **Transacciones de cola.** Usar `transaction.atomic()` y `select_for_update()` para serializar las asignaciones que compiten por la misma cola. Revalidar elegibilidad y disponibilidad dentro de la transacción. Mantener separadas las reglas de ordenamiento y selección de puesto, con desempates documentados y pruebas con reloj controlado. Al devolver un turno, usar su hora original de emisión.
2. **Emisión idempotente.** Aplicar una restricción única para la clave de emisión. Al reintentar la misma solicitud después de perder la respuesta, recuperar el código confirmado. La reimpresión reutilizará el mismo turno.
3. **Confirmación y actualización de pantallas.** Guardar el llamado y su evento en la misma transacción. Publicar el aviso después de la confirmación mediante `transaction.on_commit()`. Al reconectar, volver a consultar el estado completo y reemplazar la vista desactualizada.
4. **Impresión independiente.** Distinguir la emisión del turno, el envío del trabajo de impresión y la confirmación física cuando el equipo la suministre. Ante falla de impresión, mostrar el código del turno confirmado.
5. **Datos del paciente.** Inicialmente, guardar solo el RUT normalizado en la ficha. Usar identificadores internos de turno en bitácoras y métricas. En la etapa futura, encapsular la integración con el maestro en un módulo que actualice fichas existentes y aplique la preferencia según su vigencia.
6. **Validación por sprint.** En S1, adelantar la prueba de quiosco e impresión con el equipo real. En S3, demostrar el circuito con un servicio desde la emisión hasta el llamado visible. En S4, ejecutar los casos de concurrencia, prioridad, destino fijo y devolución con PostgreSQL.

## 19. Flujo de trabajo con Git

Se propone **trunk-based development en un monorepo**. Django, sus migraciones y las SPA comparten contratos que podrán evolucionar en un solo pull request (PR). `main` será la rama permanente y deberá quedar lista para desplegar después de cada integración.

### 19.1 Estructura del repositorio

```text
backend/                # Django, API, migraciones y pruebas
frontend/totem/         # SPA del tótem
frontend/pantalla/      # SPA de sala de espera
frontend/ventanilla/    # SPA del operador
frontend/shared/        # Cliente de API, tipos y componentes compartidos
tests/e2e/              # Recorridos entre aplicaciones con Playwright
deploy/                 # Configuración y plantillas de despliegue
```

### 19.2 Ramas, revisión e integración

1. Crear una rama corta desde `main` por tarea o cambio funcional. Usar el identificador del backlog, por ejemplo `feat/TD-12-emision-idempotente` o `fix/TD-20-orden-al-devolver-turno`.
2. Abrir un PR que indique la tarea `TD`, la historia `HU` y los casos `CP` aplicables. Incluir los cambios de API, migraciones, consumidores y pruebas cuando formen parte de la misma entrega. Agregar instrucciones de verificación si cambia un contrato, una migración o un recorrido.
3. Proteger `main` con controles de CI y al menos una aprobación. Solicitar revisión del responsable del módulo para cambios de asignación, permisos, tratamiento del RUT o migraciones. Probar estos cambios con PostgreSQL en CI.
4. Integrar con *squash merge* y eliminar la rama. Mantener un título rastreable, por ejemplo `feat(turnos): hacer idempotente la emisión (TD-12)`. Integrar durante el sprint conforme se aprueben los cambios.

### 19.3 CI, versiones y correcciones

| Momento | Controles |
|---|---|
| En cada PR | Analizar estilo y tipos, ejecutar las pruebas de Django con PostgreSQL, verificar migraciones y compilar las SPA afectadas. Ejecutar Playwright cuando cambie un recorrido o un contrato compartido. |
| Al integrar en main | Construir un artefacto identificado por el SHA del commit, desplegarlo en integración y verificar que se pueda emitir un turno, llamarlo desde ventanilla y verlo en pantalla. |
| En piloto y producción | Etiquetar el candidato, por ejemplo `v0.1.0-rc.1`. Validarlo con el tótem y la impresora reales. Promover el mismo artefacto aprobado y etiquetar el commit de la versión estable, por ejemplo `v0.1.0`. |
| Ante una corrección urgente | Si main contiene cambios de la próxima entrega, partir de la etiqueta desplegada en una rama temporal, publicar el parche tras pasar los controles y trasladar la corrección a main mediante PR. |

Planificar migraciones compatibles con la versión anterior de la aplicación. Para la ampliación de la ficha de pacientes, agregar primero campos opcionales, desplegar después el código que los completa y aplicar restricciones cuando los datos estén listos. Esta secuencia permite revertir la aplicación al artefacto anterior durante el despliegue. Administrar secretos fuera de Git y usar datos de RUT sintéticos en repositorios, CI y ambientes de prueba.
