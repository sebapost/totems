/** Ambiente aislado de las pruebas e2e y preparación de sus datos. */
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";

export const BACKEND = fileURLToPath(new URL("../../backend", import.meta.url));
export const API = "127.0.0.1:8100";
export const SPA = { totem: 6173, pantalla: 6174, ventanilla: 6175 } as const;

export const ENTORNO: Record<string, string> = {
  POSTGRES_DB: "turnos_e2e",
  TURNOS_DEBUG: "1",
  TURNOS_REDIS_URL: "redis://127.0.0.1:6379/1",
  TURNOS_CSRF_TRUSTED_ORIGINS: Object.values(SPA)
    .map((puerto) => `http://localhost:${puerto}`)
    .join(","),
};

/** Clave de las cuentas de la demo (CLAVE_DEMO en cargar_demo.py). */
export const CLAVE_DEMO = "demo-turnos-2026";

export interface Tokens {
  totem: string;
  pantalla: string;
}

/** Vacía la base e2e, carga la demo y devuelve los tokens nuevos de los equipos. */
export function prepararDatos(): Tokens {
  const salida = execFileSync("uv", ["run", "python", "manage.py", "preparar_e2e"], {
    cwd: BACKEND,
    env: { ...process.env, ...ENTORNO },
    encoding: "utf-8",
  });
  return JSON.parse(salida) as Tokens;
}

export function url(spa: keyof typeof SPA): string {
  return `http://localhost:${SPA[spa]}/${spa}/`;
}
