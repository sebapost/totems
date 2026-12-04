# Plan de capacitación

Capacitación de TD-04 para administradores, supervisores y operadores. Se
realiza en un ambiente de prueba con los datos de demostración, nunca en la
base del hospital:

```bash
cd backend && uv run python manage.py cargar_demo
```

`cargar_demo` crea el escenario de la sección 16 de la EETT: V1 y V2 atienden A
(Toma de muestras) y R (Entrega de resultados) de la cola Laboratorio, V3
atiende B (Farmacia), un tótem, una pantalla y las cuentas `operador1`,
`operador2`, `operador3`, `supervisor1` y `admin-demo`. Solo funciona en modo
de desarrollo.

Cada participante tiene su propia cuenta de práctica. Al cerrar cada sesión se
comprueba lo aprendido con los ejercicios indicados; los ejercicios reproducen
casos de prueba (CP) de la EETT, así la capacitación también ensaya la
recepción.

## Sesión 1: operadores (90 minutos)

Material: [manual de operación](operacion.md), sección *Operador de ventanilla*.

| Tema | Ejercicio | Se aprueba si |
|---|---|---|
| Ingreso y puesto | Entrar con la cuenta propia y elegir la ventanilla. Intentar elegir una ocupada. | Ve solo sus ventanillas autorizadas y entiende el aviso de puesto ocupado. |
| Circuito completo (CP-15) | Emitir un turno en el tótem, solicitarlo, llamarlo, repetir el llamado, iniciar y finalizar. | La pantalla muestra el código y la ventanilla; la repetición conserva el código. |
| No presentado | Llamar un turno y marcar **No se presentó**. | El turno sale de la ventanilla. |
| Devolución (CP-13) | Devolver un turno con motivo y solicitarlo desde otra ventanilla. | Vuelve con su código y por delante de los turnos emitidos después. |
| Pausa (CP-14) | Pausar V1 mientras V2 sigue atendiendo; reanudar. | V1 no recibe turnos en pausa; V2 sigue normal. |
| Salida segura | Intentar **Cerrar sesión** con un turno en atención; terminarlo y salir. | Entiende por qué el sistema no lo deja salir con un turno en curso. |

## Sesión 2: supervisores (90 minutos)

Requiere la sesión 1. Material: manual de operación, sección *Supervisor*.

| Tema | Ejercicio | Se aprueba si |
|---|---|---|
| Lectura de la vista | Con tres operadores atendiendo, identificar la cola con más espera, un puesto en pausa y un equipo sin comunicación (desconectar la pantalla de la red). | Explica cada indicador de la vista. |
| Reasignación (CP-16) | Con A001 llamado en V1, reasignarlo a V2 con motivo. Repetir sobre un turno que otra persona acaba de finalizar. | El turno pasa a V2 sin llamar; el segundo intento informa que el turno cambió. |
| Cierre de jornada (CP-17) | Intentar cerrar con turnos pendientes; resolverlos (atender, no presentado, cancelar con motivo) y cerrar. | El cierre se bloquea y luego se permite; los indicadores muestran la jornada cerrada. |
| Indicadores | Explicar los tiempos **Hasta el llamado**, **Del llamado al inicio** y **Atención** de una jornada. | Relaciona cada tiempo con el recorrido del paciente. |

## Sesión 3: administradores (3 horas)

Material: [manual de administración](administracion.md) y, para TI, el de
[mantenimiento](mantenimiento.md).

| Tema | Ejercicio | Se aprueba si |
|---|---|---|
| Catálogo (CU-01) | Crear la cola Imagenología, el servicio I con horario y la ventanilla V4 que lo atiende. | Un turno de I se emite y se atiende en V4. |
| Servicio deshabilitado (PR-21) | Deshabilitar I con turnos en espera e intentar emitir. | El tótem informa la indisponibilidad y V4 atiende los turnos ya emitidos. |
| Cuentas | Crear un operador, autorizarle V4 y darle el permiso de abrir la jornada. Desactivar otra cuenta. | El nuevo operador abre la jornada; la cuenta desactivada no entra. |
| Flujo (CP-03) | Agregar un botón para I al borrador del hall, previsualizar y publicar. | El tótem muestra el botón sin reinstalar. |
| Equipos (CP-01) | Registrar una pantalla, configurar su token y su vista de sala. Revocar un tótem. | La pantalla muestra solo sus colas; el tótem revocado deja de operar. |
| Bitácora | Encontrar en Auditoría → Eventos quién reasignó un turno y cuándo. | Ubica el evento y explica que no contiene RUT. |
| Respaldo (PR-15, solo TI) | Ejecutar un respaldo, restaurarlo en `turnos_prueba` y contar los turnos. | Los conteos coinciden con la base original. |

## Registro

Por cada sesión se registra fecha, participantes, ejercicios aprobados y
dudas pendientes. Las dudas que revelen un defecto o un texto confuso se
reportan como defectos del piloto.
