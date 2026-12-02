import { describe, expect, it } from "vitest";
import { fechaHora, horaMinutos } from "./hora";

describe("hora del servidor", () => {
  it("lee la hora local tal como la envía el servidor", () => {
    expect(horaMinutos("2026-12-02T09:04:31.123-03:00")).toBe("09:04");
    expect(fechaHora("2026-12-02T09:04:31-03:00")).toBe("02-12-2026 09:04");
  });

  it("un texto sin hora no rompe la vista", () => {
    expect(horaMinutos("2026-12-02")).toBe("");
  });
});
