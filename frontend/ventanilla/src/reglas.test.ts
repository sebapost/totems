import { describe, expect, it } from "vitest";
import { accionesPara, ETIQUETA_ACCION, esperaTexto } from "./reglas";

describe("accionesPara", () => {
  it("ofrece solo las acciones válidas para cada estado", () => {
    expect(accionesPara("asignado")).toEqual(["llamar"]);
    expect(accionesPara("llamado")).toEqual(["repetir", "iniciar", "ausente"]);
    expect(accionesPara("en_atencion")).toEqual(["finalizar"]);
  });

  it("cada acción tiene su texto", () => {
    expect(ETIQUETA_ACCION.ausente).toBe("No se presentó");
  });
});

describe("esperaTexto", () => {
  const ahora = new Date("2026-12-02T12:30:00Z");

  it("sin turnos en espera muestra un guion", () => {
    expect(esperaTexto(null, ahora)).toBe("—");
  });

  it("en minutos bajo una hora", () => {
    expect(esperaTexto("2026-12-02T09:30:30-03:00", ahora)).toBe("0 min");
    expect(esperaTexto("2026-12-02T09:01:00-03:00", ahora)).toBe("29 min");
    expect(esperaTexto("2026-12-02T08:31:00-03:00", ahora)).toBe("59 min");
  });

  it("en horas y minutos desde una hora", () => {
    expect(esperaTexto("2026-12-02T08:30:00-03:00", ahora)).toBe("1 h 00 min");
    expect(esperaTexto("2026-12-02T07:25:00-03:00", ahora)).toBe("2 h 05 min");
  });

  it("un reloj adelantado del servidor no da esperas negativas", () => {
    expect(esperaTexto("2026-12-02T09:35:00-03:00", ahora)).toBe("0 min");
  });
});
