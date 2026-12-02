/** Cliente de la pantalla: estado por REST y avisos por WebSocket. */
import { cuerpo, texto } from "@turnos/shared/equipo";
import type { EstadoSala } from "@turnos/shared/tipos";

export type ResultadoEstado = { ok: true; estado: EstadoSala } | { ok: false; mensaje: string };

export const SUBPROTOCOLO = "turnos.dispositivo";

export async function obtenerEstado(
  token: string,
  fetchFn: typeof fetch = fetch,
): Promise<ResultadoEstado> {
  try {
    const respuesta = await fetchFn("/api/pantalla/estado/", {
      headers: { Authorization: `Dispositivo ${token}` },
    });
    const datos = await cuerpo(respuesta);
    if (respuesta.ok) return { ok: true, estado: datos as unknown as EstadoSala };
    return { ok: false, mensaje: texto(datos.detail, "La pantalla no está disponible.") };
  } catch {
    return { ok: false, mensaje: "Sin conexión con el servidor." };
  }
}

/** URL del WebSocket en el mismo origen que la página (wss detrás de HTTPS). */
export function urlAvisos(ubicacion: Pick<Location, "protocol" | "host">): string {
  const esquema = ubicacion.protocol === "https:" ? "wss:" : "ws:";
  return `${esquema}//${ubicacion.host}/ws/pantalla/`;
}
