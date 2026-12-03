/**
 * Recorridos entre aplicaciones (sección 19.1 de la EETT).
 *
 * Levanta un ambiente aislado del de desarrollo: base `turnos_e2e`, Redis db 1,
 * Django bajo Uvicorn en 8100 y las tres SPA con Vite en 6173-6175. Cada
 * recorrido parte de la demo recién cargada (ver `ambiente.ts`).
 */
import { defineConfig, devices } from "@playwright/test";
import { API, BACKEND, ENTORNO, SPA } from "./ambiente";

const spa = (nombre: keyof typeof SPA) => ({
  command: `corepack pnpm --dir ../../frontend/${nombre} exec vite --port ${SPA[nombre]} --strictPort`,
  url: `http://localhost:${SPA[nombre]}/${nombre}/`,
  env: { TURNOS_API: API },
  reuseExistingServer: false,
  timeout: 60_000,
});

export default defineConfig({
  testDir: "recorridos",
  workers: 1,
  fullyParallel: false,
  forbidOnly: true,
  retries: 0,
  timeout: 60_000,
  expect: { timeout: 10_000 },
  reporter: [["list"], ["html", { open: "never" }]],
  use: { ...devices["Desktop Chrome"], trace: "retain-on-failure", locale: "es-CL" },
  webServer: [
    {
      command: `uv run python manage.py migrate -v0 && uv run uvicorn config.asgi:application --host 127.0.0.1 --port ${API.split(":")[1]}`,
      cwd: BACKEND,
      url: `http://${API}/admin/login/`,
      env: ENTORNO,
      reuseExistingServer: false,
      timeout: 60_000,
    },
    spa("totem"),
    spa("pantalla"),
    spa("ventanilla"),
  ],
});
