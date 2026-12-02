/** Cliente HTTP del tótem: traduce cada respuesta del servidor a un resultado tipado. */
import type { PedidoEmision, Ticket, VersionFlujo } from "@turnos/shared/tipos";

export type ResultadoFlujo = { ok: true; flujo: VersionFlujo } | { ok: false; mensaje: string };

export type ResultadoEmision =
  | { tipo: "confirmado"; ticket: Ticket }
  | { tipo: "rechazado"; mensaje: string; campos?: Record<string, string> }
  /** Sin red o error del servidor: no se sabe si quedó registrado; se reintenta con la misma clave. */
  | { tipo: "sin_respuesta" };

export interface ClienteTotem {
  obtenerFlujo(): Promise<ResultadoFlujo>;
  emitir(pedido: PedidoEmision): Promise<ResultadoEmision>;
}

const SIN_CONEXION = "Sin conexión con el servidor.";

async function cuerpo(respuesta: Response): Promise<Record<string, unknown>> {
  try {
    return (await respuesta.json()) as Record<string, unknown>;
  } catch {
    return {};
  }
}

function texto(valor: unknown, porOmision: string): string {
  return typeof valor === "string" ? valor : porOmision;
}

export function clienteTotem(token: string, fetchFn: typeof fetch = fetch): ClienteTotem {
  const autorizacion = { Authorization: `Dispositivo ${token}` };
  return {
    async obtenerFlujo() {
      try {
        const respuesta = await fetchFn("/api/totem/flujo/", { headers: autorizacion });
        const datos = await cuerpo(respuesta);
        if (respuesta.ok) return { ok: true, flujo: datos as unknown as VersionFlujo };
        return { ok: false, mensaje: texto(datos.detail, "El tótem no está disponible.") };
      } catch {
        return { ok: false, mensaje: SIN_CONEXION };
      }
    },

    async emitir(pedido) {
      let respuesta: Response;
      try {
        respuesta = await fetchFn("/api/totem/emisiones/", {
          method: "POST",
          headers: { ...autorizacion, "Content-Type": "application/json" },
          body: JSON.stringify(pedido),
        });
      } catch {
        return { tipo: "sin_respuesta" };
      }
      if (respuesta.status >= 500) return { tipo: "sin_respuesta" };
      const datos = await cuerpo(respuesta);
      if (respuesta.ok) return { tipo: "confirmado", ticket: datos as unknown as Ticket };
      if (datos.campos && typeof datos.campos === "object") {
        const campos = datos.campos as Record<string, string>;
        return { tipo: "rechazado", mensaje: "Revise los datos ingresados.", campos };
      }
      const mensaje = texto(datos.detail ?? datos.ruta, "No se pudo emitir el turno.");
      return { tipo: "rechazado", mensaje };
    },
  };
}
