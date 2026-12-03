import { describe, expect, it } from "vitest";
import { destinosPara, duracion, type PuestoSupervision, type TurnoActivo } from "./supervision";

const puesto = (id: number, estado: PuestoSupervision["estado"], servicios = ["A"]): PuestoSupervision => ({
  id,
  nombre: `V${id}`,
  rotulo: `Ventanilla ${id}`,
  estado,
  servicios,
  operador: estado === "cerrado" ? null : `op${id}`,
  turno: null,
});

const turno = (estado: TurnoActivo["estado"], ventanilla: number | null): TurnoActivo => ({
  id: 7,
  codigo: "A001",
  servicio: "A",
  estado,
  ventanilla: ventanilla === null ? null : { id: ventanilla, nombre: `V${ventanilla}` },
  preferencial: false,
  emitido_en: "2026-12-02T09:00:00-03:00",
  llamado_en: null,
});

describe("destinos de una reasignación (CP-16)", () => {
  const puestos = [puesto(1, "atendiendo"), puesto(2, "libre"), puesto(3, "libre", ["B"]), puesto(4, "pausado"), puesto(5, "cerrado")];

  it("solo puestos libres que atienden el servicio, sin el de origen", () => {
    expect(destinosPara(turno("llamado", 1), puestos).map((p) => p.id)).toEqual([2]);
    expect(destinosPara(turno("asignado", 1), puestos).map((p) => p.id)).toEqual([2]);
  });

  it("un turno pendiente o en atención no se reasigna", () => {
    expect(destinosPara(turno("pendiente", null), puestos)).toEqual([]);
    expect(destinosPara(turno("en_atencion", 1), puestos)).toEqual([]);
  });
});

describe("duración de los indicadores", () => {
  it("en minutos, con un decimal si no es exacta", () => {
    expect(duracion(240)).toBe("4 min");
    expect(duracion(270)).toBe("4,5 min");
    expect(duracion(0)).toBe("0 min");
  });

  it("sin eventos, un guion", () => {
    expect(duracion(null)).toBe("—");
  });
});
