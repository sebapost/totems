import { describe, expect, it, vi } from "vitest";
import { obtenerEstado, urlAvisos } from "./api";

function respuesta(status: number, cuerpo: unknown): Response {
  return new Response(JSON.stringify(cuerpo), { status });
}

describe("obtenerEstado", () => {
  it("pide el estado con el token del equipo", async () => {
    const estado = { llamados: [], proximos: [], historial: [], generado_en: "x" };
    const fetchFn = vi.fn().mockResolvedValue(respuesta(200, estado));
    expect(await obtenerEstado("tok", fetchFn)).toEqual({ ok: true, estado });
    expect(fetchFn).toHaveBeenCalledWith("/api/pantalla/estado/", {
      headers: { Authorization: "Dispositivo tok" },
    });
  });

  it("muestra el motivo que entrega el servidor", async () => {
    const fetchFn = vi.fn().mockResolvedValue(respuesta(404, { detail: "Sin colas." }));
    expect(await obtenerEstado("tok", fetchFn)).toEqual({ ok: false, mensaje: "Sin colas." });
  });

  it("sin motivo usa un mensaje genérico", async () => {
    const fetchFn = vi.fn().mockResolvedValue(new Response("<html>", { status: 502 }));
    expect(await obtenerEstado("tok", fetchFn)).toEqual({
      ok: false,
      mensaje: "La pantalla no está disponible.",
    });
  });

  it("sin red lo informa", async () => {
    const fetchFn = vi.fn().mockRejectedValue(new TypeError("Failed to fetch"));
    expect(await obtenerEstado("tok", fetchFn)).toEqual({
      ok: false,
      mensaje: "Sin conexión con el servidor.",
    });
  });
});

describe("urlAvisos", () => {
  it("usa wss detrás de https y ws en desarrollo", () => {
    expect(urlAvisos({ protocol: "https:", host: "turnos.hospital:8443" })).toBe(
      "wss://turnos.hospital:8443/ws/pantalla/",
    );
    expect(urlAvisos({ protocol: "http:", host: "localhost:5174" })).toBe(
      "ws://localhost:5174/ws/pantalla/",
    );
  });
});
