/**
 * Conexión de la pantalla con el servidor (TD-30, sección 5.2 y regla 3 de la sección 19).
 *
 * El WebSocket solo avisa que algo cambió; el estado se pide siempre por REST.
 * Al abrir el socket (también al reconectar) se vuelve a consultar el estado
 * completo y se reemplaza la vista. Mientras no haya socket abierto y una
 * consulta exitosa, la pantalla se declara desactualizada.
 */
import type { EstadoSala } from "@turnos/shared/tipos";
import type { ResultadoEstado } from "./api";

export type Conexion = "conectando" | "en_vivo" | "desactualizada";

export interface EstadoPantalla {
  vista: EstadoSala | null;
  conexion: Conexion;
  mensaje: string | null;
}

/** Lo mínimo del WebSocket del navegador que se usa aquí. */
export interface Socket {
  onopen: ((evento: Event) => void) | null;
  onmessage: ((evento: MessageEvent) => void) | null;
  onclose: ((evento: CloseEvent) => void) | null;
  close(): void;
}

export interface Dependencias {
  obtenerEstado(): Promise<ResultadoEstado>;
  abrirSocket(): Socket;
  /** Programa `accion` en `ms` milisegundos y devuelve cómo cancelarla. */
  programar(accion: () => void, ms: number): () => void;
  alCambiar(estado: EstadoPantalla): void;
}

const ESPERA_MAXIMA_MS = 30_000;

/** Espera antes del intento de reconexión número `intentos` (0, 1, 2…): 1 s, 2 s, 4 s… hasta 30 s. */
export function esperaDeReconexion(intentos: number): number {
  return Math.min(ESPERA_MAXIMA_MS, 1000 * 2 ** intentos);
}

export function conexionDe(socketAbierto: boolean, consultaOk: boolean | null): Conexion {
  if (consultaOk === null) return "conectando";
  return socketAbierto && consultaOk ? "en_vivo" : "desactualizada";
}

function tipoDe(datos: unknown): string | null {
  if (typeof datos !== "string") return null;
  try {
    const mensaje = JSON.parse(datos) as { tipo?: unknown };
    return typeof mensaje.tipo === "string" ? mensaje.tipo : null;
  } catch {
    return null;
  }
}

/** Inicia la conexión y devuelve la función que la detiene. */
export function conectar(dep: Dependencias): () => void {
  let vista: EstadoSala | null = null;
  let mensaje: string | null = null;
  let socketAbierto = false;
  let consultaOk: boolean | null = null;
  let intentos = 0;
  let consultas = 0;
  let detenida = false;
  let socket: Socket | null = null;
  let cancelarReintento: (() => void) | null = null;

  const publicar = () => {
    if (!detenida) dep.alCambiar({ vista, conexion: conexionDe(socketAbierto, consultaOk), mensaje });
  };

  const consultar = async () => {
    const esta = ++consultas;
    const resultado = await dep.obtenerEstado();
    if (detenida || esta !== consultas) return; // llegó una respuesta más nueva
    consultaOk = resultado.ok;
    if (resultado.ok) {
      vista = resultado.estado;
      mensaje = null;
    } else {
      mensaje = resultado.mensaje;
    }
    publicar();
  };

  const abrir = () => {
    cancelarReintento = null;
    socket = dep.abrirSocket();
    socket.onopen = () => {
      intentos = 0;
      socketAbierto = true;
      void consultar();
    };
    socket.onmessage = (evento) => {
      if (tipoDe(evento.data) === "cambio") void consultar();
    };
    socket.onclose = () => {
      socketAbierto = false;
      publicar();
      if (!detenida) cancelarReintento = dep.programar(abrir, esperaDeReconexion(intentos++));
    };
  };

  publicar();
  void consultar();
  abrir();

  return () => {
    detenida = true;
    cancelarReintento?.();
    if (socket) {
      socket.onclose = null;
      socket.close();
    }
  };
}
