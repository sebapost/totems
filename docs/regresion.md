# Regresión y recepción (S6)

Estado de los casos de prueba de la EETT (sección 16) y de las pruebas de
recepción (sección 11) al cierre de S6. Cada caso apunta a las pruebas
automáticas que lo verifican; todas corren en cada cambio.

| Suite | Comando | Resultado S6 |
|---|---|---|
| Backend (unitarias e integración, PostgreSQL real) | `cd backend && uv run pytest` | 527 pruebas en verde; ruff y mypy sin hallazgos |
| SPA (tótem, pantalla, ventanilla, compartido) | `cd frontend && pnpm test` | 204 pruebas en verde (tótem 82, ventanilla 72, pantalla 23, compartido 27); typecheck limpio |
| Extremo a extremo (Playwright) | `cd tests/e2e && pnpm test` | 12 recorridos en verde |
| Carga (PR-22) | `python -m carga` (ver [requisitos](requisitos.md)) | 5 corridas sin errores ni problemas de consistencia |

## Casos de prueba

| Caso | PR | Evidencia automática | Estado |
|---|---|---|---|
| CP-01 | PR-14 | `aceptacion/test_cp01.py`, `aceptacion/test_rol_administrador.py` | Aprobado |
| CP-02 | PR-13, PR-15, PR-22 | `respaldo/tests/test_respaldo.py` (respaldo y restauración en otra base); e2e `pantalla.spec.ts` (reconexión); prueba de carga | Aprobado en el ambiente de desarrollo. **Pendiente:** repetir en el servidor y la red del hospital, con Internet desconectado y la carga acordada. |
| CP-03 | PR-01 | `flujos/tests/test_publicacion.py`, `flujos/tests/test_definicion.py` | Aprobado |
| CP-04 | PR-06, PR-21 | `turnos/tests/test_emision.py`, `turnos/tests/test_destino_fijo.py` | Aprobado |
| CP-05 | PR-02, PR-03 | `turnos/tests/test_emision.py`; SPA `totem/App.test.tsx`, `sesion.test.ts`; e2e `totem.spec.ts` | Aprobado |
| CP-06 | PR-04, PR-05 | `turnos/tests/test_emision.py` (idempotencia por clave); e2e `totem.spec.ts` (reimpresión) | Aprobado |
| CP-07 | PR-04, PR-16 | SPA `totem/App.test.tsx` (falla de impresión y reimpresión) | **Pendiente de equipo:** impresora real sin papel y modo quiosco. |
| CP-08 | PR-16, PR-19 | `turnos/tests/test_emision.py` (ficha única por RUT, emisiones simultáneas); `aceptacion/test_pr16.py` (RUT ausente de ticket, pantalla y bitácora) | Aprobado |
| CP-09 | PR-09 | `atencion/tests/test_motor.py`, `atencion/tests/test_reglas_de_cola.py` | Aprobado |
| CP-10 | PR-08, PR-09 | `atencion/tests/test_atencion.py`, `atencion/tests/test_automatica.py`; e2e `circuito.spec.ts`; prueba de carga (ningún turno atendido dos veces) | Aprobado |
| CP-11 | PR-06, PR-07 | `turnos/tests/test_destino_fijo.py`; e2e `s4.spec.ts` | Aprobado |
| CP-12 | PR-09, PR-17 | `atencion/tests/test_motor.py`, `atencion/tests/test_reglas_de_cola.py` | Aprobado el orden preferencial. **Pendiente del hospital:** TD-19 (marca preferencial manual, PR-17) espera la modalidad acordada. |
| CP-13 | PR-18 | `atencion/tests/test_devolucion.py`; e2e `s4.spec.ts` | Aprobado |
| CP-14 | PR-11 | `atencion/tests/test_jornada.py`, `atencion/tests/test_puesto.py` | Aprobado |
| CP-15 | PR-10, PR-11 | `sala/tests/test_estado.py`, `atencion/tests/test_atencion.py`; e2e `circuito.spec.ts` | Aprobado |
| CP-16 | CU-11 | `atencion/tests/test_reasignacion.py`; SPA `Supervision.test.tsx`; e2e `s5.spec.ts` | Aprobado |
| CP-17 | PR-12 | `atencion/tests/test_cierre.py`, `atencion/tests/test_indicadores.py`; e2e `s5.spec.ts` | Aprobado |
| CP-18 | PR-10, PR-13 | `sala/tests/test_estado.py`; SPA `pantalla/conexion.test.ts`; e2e `pantalla.spec.ts` | Aprobado |

Las rutas de backend son relativas a `backend/`; las de SPA, a
`frontend/<app>/src/`; las e2e, a `tests/e2e/recorridos/`.

Toda prueba de recepción exigida para S6 (PR-01 a PR-19, PR-21 y PR-22) queda
cubierta por algún caso de la tabla. PR-20 corresponde a S7.

## Defectos hallados en la regresión de S6

| Defecto | Corrección |
|---|---|
| El rol administrador no tenía permisos y el admin exigía *Es staff*: solo un superusuario configuraba. | Permisos por rol sincronizados en cada `migrate` y acceso al admin por rol. |
| Producción podía arrancar con la clave secreta de desarrollo. | Sin `DEBUG`, el servidor exige `TURNOS_SECRET_KEY` propia. |
| `/api/docs/` cargaba Swagger UI desde Internet (`@latest`). | Se sirve desde el propio servidor. |
| *Cerrar sesión* dejaba el puesto en uso. | El servidor cierra el puesto al salir; con un turno en curso, explica qué hacer. |
| Bajo carga, `/api/pantalla/estado/` respondía 500 (hasta 120 de 11587 consultas): los pendientes se leían dos veces y un turno emitido entre ambas lecturas faltaba en una. | Una sola lectura; prueba que reproduce la emisión concurrente. Con la corrección, 0 errores en todas las corridas. |
| Sin DEBUG, los errores del servidor no quedaban en ningún registro. | Advertencias y errores con su traza a stderr (journalctl). |
| El administrador no podía habilitar a un operador para abrir o cerrar la jornada. | Puede otorgar solo esos dos permisos; se conservan los demás. |
| PR-16 no tenía prueba para el ticket ni la pantalla. | Prueba de aceptación sobre las tres salidas. |
| Los contenedores no volvían tras un reinicio y Caddy no tomaba el sitio ni los puertos del hospital. | `restart: always` y variables de entorno para sitio y puertos. |

## Pendiente del hospital

- Fijar la carga de recepción, la latencia máxima y los objetivos de respaldo
  y recuperación (EETT §14 y §17). La capacidad medida está en
  [requisitos.md](requisitos.md).
- Pruebas con los equipos reales: tótem con impresora en modo quiosco (CP-07),
  pantallas y la red interna (CP-02, PR-22).
- Modalidad de la marca preferencial manual (TD-19, PR-17).
- Piloto y su validación antes del despliegue operativo.
