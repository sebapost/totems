# Pruebas extremo a extremo

Recorridos entre aplicaciones con Playwright (sección 19.1 de la EETT): el tótem,
la ventanilla y la pantalla de sala, cada uno en su propio contexto de navegador,
contra un Django real.

| Archivo | Casos |
|---|---|
| `recorridos/totem.spec.ts` | CP-05 (RUT, volver, cancelar, expiración), CP-06 (reimpresión) |
| `recorridos/circuito.spec.ts` | Criterio de salida de S3 y CP-15; CP-10 desde dos ventanillas |
| `recorridos/pantalla.spec.ts` | CP-18 / PR-13: corte del WebSocket y recuperación de la vista |
| `recorridos/s4.spec.ts` | CP-13 (devolución), CP-11 (suspender con V1 en pausa) y asignación automática, configurados desde el admin |

## Ambiente aislado

Las pruebas no tocan el ambiente de desarrollo: usan la base `turnos_e2e`, Redis db 1,
Django bajo Uvicorn en el puerto 8100 y las SPA con Vite en 6173 (tótem), 6174
(pantalla) y 6175 (ventanilla). Playwright levanta y detiene esos servidores. Antes de
cada recorrido, `manage.py preparar_e2e` vacía la base y carga la demo; el comando se
niega a correr sobre una base cuyo nombre no termine en `_e2e`.

Requisitos: PostgreSQL y Redis de `deploy/compose.yaml` levantados, y una vez:

```bash
podman exec turnos_postgres_1 createdb -U turnos turnos_e2e
```

```bash
cd tests/e2e && pnpm install && pnpm exec playwright install chromium
```

## Ejecutar

```bash
cd tests/e2e && pnpm test
```

El informe HTML queda en `playwright-report/` y, si un recorrido falla, su traza en
`test-results/` (`pnpm exec playwright show-trace <archivo>`).

El tótem cuenta las impresiones reemplazando `window.print`; la impresora real se
valida aparte con el equipo (CP-07).
