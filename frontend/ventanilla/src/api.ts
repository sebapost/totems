/**
 * Cliente de la API del operador. Usa la sesión de Django (cookie) y envía
 * el token CSRF en cada operación que cambia datos.
 */
import { cuerpo, texto } from "@turnos/shared/equipo";
import type { AccionTurno, Jornada, Panel, Puesto, Usuario } from "./tipos";

export type Resultado<T> = { ok: true; datos: T } | { ok: false; status: number; mensaje: string };

export interface ClienteVentanilla {
  yo(): Promise<Resultado<Usuario>>;
  iniciarSesion(usuario: string, clave: string): Promise<Resultado<Usuario>>;
  cerrarSesion(): Promise<Resultado<null>>;
  puestos(): Promise<Resultado<Puesto[]>>;
  elegirPuesto(id: number): Promise<Resultado<Puesto>>;
  dejarPuesto(): Promise<Resultado<null>>;
  panel(): Promise<Resultado<Panel>>;
  abrirJornada(): Promise<Resultado<Jornada>>;
  siguiente(): Promise<Resultado<Panel>>;
  actuar(accion: AccionTurno, turno: number): Promise<Resultado<Panel>>;
  pausar(): Promise<Resultado<Panel>>;
  reanudar(): Promise<Resultado<Panel>>;
  devolver(turno: number, motivo: string): Promise<Resultado<Panel>>;
}

const SIN_CONEXION = "Sin conexión con el servidor.";

/** Status 0: la solicitud no llegó al servidor. */
export const SIN_RED = 0;

export function leerCookie(nombre: string, cookies: string): string | null {
  for (const par of cookies.split(";")) {
    const [clave, ...valor] = par.trim().split("=");
    if (clave === nombre) return decodeURIComponent(valor.join("="));
  }
  return null;
}

export type Pedir = <T>(metodo: string, url: string, datos?: unknown) => Promise<Resultado<T>>;

/** Hace una solicitud con la sesión y el CSRF de Django y traduce la respuesta. */
export function crearPedir(
  fetchFn: typeof fetch = fetch,
  cookies: () => string = () => document.cookie,
): Pedir {
  return async function pedir<T>(metodo: string, url: string, datos?: unknown): Promise<Resultado<T>> {
    const encabezados: Record<string, string> = {};
    if (metodo !== "GET") encabezados["X-CSRFToken"] = leerCookie("csrftoken", cookies()) ?? "";
    if (datos !== undefined) encabezados["Content-Type"] = "application/json";
    let respuesta: Response;
    try {
      respuesta = await fetchFn(url, {
        method: metodo,
        headers: encabezados,
        credentials: "same-origin",
        ...(datos === undefined ? {} : { body: JSON.stringify(datos) }),
      });
    } catch {
      return { ok: false, status: SIN_RED, mensaje: SIN_CONEXION };
    }
    if (respuesta.status === 204) return { ok: true, datos: null as T };
    const leido = await cuerpo(respuesta);
    if (respuesta.ok) return { ok: true, datos: leido as T };
    const mensaje = texto(leido.detail, `El servidor respondió con error ${respuesta.status}.`);
    return { ok: false, status: respuesta.status, mensaje };
  };
}

export function clienteVentanilla(
  fetchFn: typeof fetch = fetch,
  cookies: () => string = () => document.cookie,
): ClienteVentanilla {
  const pedir = crearPedir(fetchFn, cookies);
  return {
    yo: () => pedir("GET", "/api/auth/yo/"),
    async iniciarSesion(usuario, clave) {
      const csrf = await pedir<null>("GET", "/api/auth/csrf/");
      if (!csrf.ok) return csrf;
      const resultado = await pedir<Usuario>("POST", "/api/auth/login/", {
        username: usuario,
        password: clave,
      });
      if (!resultado.ok && resultado.status === 400) {
        return { ...resultado, mensaje: "Usuario o clave incorrectos." };
      }
      return resultado;
    },
    cerrarSesion: () => pedir("POST", "/api/auth/logout/"),
    puestos: () => pedir("GET", "/api/operador/puestos/"),
    elegirPuesto: (id) => pedir("PUT", "/api/operador/puesto/", { ventanilla: id }),
    dejarPuesto: () => pedir("DELETE", "/api/operador/puesto/"),
    panel: () => pedir("GET", "/api/operador/atencion/"),
    abrirJornada: () => pedir("POST", "/api/jornada/"),
    siguiente: () => pedir("POST", "/api/operador/atencion/siguiente/"),
    actuar: (accion, turno) => pedir("POST", `/api/operador/atencion/${accion}/`, { turno }),
    pausar: () => pedir("POST", "/api/operador/puesto/pausa/"),
    reanudar: () => pedir("DELETE", "/api/operador/puesto/pausa/"),
    devolver: (turno, motivo) =>
      pedir("POST", "/api/operador/atencion/devolver/", { turno, motivo }),
  };
}
