import { describe, expect, it } from "vitest";
import casos from "../../../tests/contratos/rut.json";
import { parsearRut } from "./rut";

describe("RUT (mismos casos que el servidor)", () => {
  it.each(casos.validos)("acepta %j y lo normaliza", (entrada, normalizado) => {
    expect(parsearRut(entrada!)).toEqual({ ok: true, rut: normalizado });
  });

  it.each(casos.invalidos)("rechaza %j", (entrada) => {
    const resultado = parsearRut(entrada);
    expect(resultado.ok).toBe(false);
  });

  it("explica si falla el formato o el dígito verificador", () => {
    expect(parsearRut("ABC")).toEqual({ ok: false, error: "El RUT no tiene un formato válido." });
    expect(parsearRut("12.345.678-4")).toEqual({
      ok: false,
      error: "El dígito verificador no corresponde.",
    });
  });
});
