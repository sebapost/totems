import { describe, expect, it, vi } from "vitest";
import { iniciarLatido, LATIDO_MS } from "./latido";

function reloj() {
  const programadas: { accion: () => void; ms: number; detenida: boolean }[] = [];
  const cada = (accion: () => void, ms: number) => {
    const entrada = { accion, ms, detenida: false };
    programadas.push(entrada);
    return () => {
      entrada.detenida = true;
    };
  };
  return { programadas, cada };
}

describe("latido del equipo (TD-32)", () => {
  it("se anuncia de inmediato y luego cada minuto con su token", () => {
    const fetchFn = vi.fn(() => Promise.resolve(new Response("{}")));
    const { programadas, cada } = reloj();

    iniciarLatido("tok", fetchFn, cada);

    expect(fetchFn).toHaveBeenCalledTimes(1);
    expect(fetchFn).toHaveBeenCalledWith("/api/dispositivos/yo/", {
      headers: { Authorization: "Dispositivo tok" },
    });
    expect(programadas).toHaveLength(1);
    expect(programadas[0]?.ms).toBe(LATIDO_MS);
    expect(LATIDO_MS).toBe(60_000);
    programadas[0]?.accion();
    expect(fetchFn).toHaveBeenCalledTimes(2);
  });

  it("detenerlo cancela los latidos siguientes", () => {
    const { programadas, cada } = reloj();
    const detener = iniciarLatido("tok", () => Promise.resolve(new Response("{}")), cada);
    detener();
    expect(programadas[0]?.detenida).toBe(true);
  });

  it("sin red no deja promesas rechazadas sin atender", async () => {
    const { cada } = reloj();
    // Vitest falla la prueba ante un rechazo no atendido.
    iniciarLatido("tok", () => Promise.reject(new TypeError("sin red")), cada);
    await new Promise((listo) => setTimeout(listo, 0));
  });
});
