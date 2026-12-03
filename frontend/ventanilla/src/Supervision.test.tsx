import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { Resultado } from "./api";
import type { ClienteSupervision } from "./apiSupervision";
import { Supervision } from "./Supervision";
import type { IndicadoresJornada, PuestoSupervision, TurnoActivo, VistaSupervision } from "./supervision";
import type { Jornada } from "./tipos";

function ok<T>(datos: T): Resultado<T> {
  return { ok: true, datos };
}
function falla(status: number, mensaje: string): Resultado<never> {
  return { ok: false, status, mensaje };
}

const JORNADA: Jornada = { id: 4, dia: "2026-12-02", abierta_en: "2026-12-02T08:00:00-03:00", abierta_por: "sup", cerrada_en: null };

function puesto(id: number, estado: PuestoSupervision["estado"], servicios = ["A"]): PuestoSupervision {
  return { id, nombre: `V${id}`, rotulo: `Ventanilla ${id}`, estado, servicios, operador: estado === "cerrado" ? null : `op${id}`, turno: null };
}

/** Servidor en memoria con las reglas de CP-16 y CP-17. */
class Servidor implements ClienteSupervision {
  jornada: Jornada | null = JORNADA;
  cerradas: Jornada[] = [];
  puestos = [{ ...puesto(1, "atendiendo"), turno: { id: 7, codigo: "A001", estado: "llamado" as const } }, puesto(2, "libre"), puesto(3, "libre", ["B"])];
  turnos: TurnoActivo[] = [
    { id: 7, codigo: "A001", servicio: "A", estado: "llamado", ventanilla: { id: 1, nombre: "V1" }, preferencial: false, emitido_en: "2026-12-02T09:00:00-03:00", llamado_en: "2026-12-02T09:04:00-03:00" },
    { id: 8, codigo: "A002", servicio: "A", estado: "pendiente", ventanilla: null, preferencial: true, emitido_en: "2026-12-02T09:20:00-03:00", llamado_en: null },
  ];

  actual(): VistaSupervision {
    return {
      generado_en: "2026-12-02T10:00:00-03:00",
      jornada: this.jornada,
      colas: [{ id: 1, nombre: "Laboratorio", servicios: [{ servicio: "A", nombre: "Toma de muestras", pendientes: this.turnos.filter((t) => t.estado === "pendiente").length, espera_desde: "2026-12-02T09:20:00-03:00" }] }],
      puestos: this.puestos,
      turnos: this.turnos,
      equipos: [
        { id: 1, nombre: "Tótem hall", tipo: "totem", activo: true, ultima_comunicacion: "2026-12-02T09:59:30-03:00", conexion: "en_linea" },
        { id: 2, nombre: "Pantalla laboratorio", tipo: "pantalla", activo: true, ultima_comunicacion: "2026-12-02T09:40:00-03:00", conexion: "sin_comunicacion" },
      ],
    };
  }

  vista = vi.fn(async () => ok(this.actual()));
  jornadas = vi.fn(async () => ok([...(this.jornada ? [this.jornada] : []), ...this.cerradas]));
  indicadores = vi.fn(async (id: number): Promise<Resultado<IndicadoresJornada>> => {
    const jornada = [this.jornada, ...this.cerradas].find((j) => j?.id === id);
    if (!jornada) return falla(404, "La jornada no existe.");
    return ok({ jornada, servicios: [{ servicio: "A", nombre: "Toma de muestras", emitidos: 2, atendidos: 1, ausentes: 0, cancelados: 1, hasta_llamado_s: 240, hasta_inicio_s: 60, atencion_s: 300 }] });
  });
  abrirJornada = vi.fn(async () => {
    this.jornada = { ...JORNADA, id: 5 };
    return ok(this.jornada);
  });
  cerrarJornada = vi.fn(async (id: number) => {
    if (this.turnos.length) return falla(409, "Resuelva los turnos activos antes de cerrar la jornada.");
    const cerrada = { ...JORNADA, id, cerrada_en: "2026-12-02T18:00:00-03:00" };
    this.cerradas = [cerrada];
    this.jornada = null;
    return ok(cerrada);
  });
  reasignar = vi.fn(async (turno: number, _desde: number, hacia: number, _motivo: string) => {
    const t = this.turnos.find((x) => x.id === turno);
    if (!t) return falla(409, "El turno cambió de estado o de puesto. Actualice la vista.");
    t.ventanilla = { id: hacia, nombre: `V${hacia}` };
    t.estado = "asignado";
    return ok(this.actual());
  });
  cancelar = vi.fn(async (turno: number, _motivo: string) => {
    this.turnos = this.turnos.filter((t) => t.id !== turno);
    return ok(this.actual());
  });
}

function montar(servidor = new Servidor()) {
  const alSalir = vi.fn(async () => undefined);
  render(<Supervision cliente={servidor} usuario={{ username: "sup", roles: ["supervisor"] }} alSalir={alSalir} intervaloMs={60_000} />);
  return { servidor, alSalir, usuario: userEvent.setup() };
}

const fila = (codigo: string) => screen.getByRole("listitem", { name: `Turno ${codigo}` });

describe("vista del supervisor (TD-26, TD-32)", () => {
  it("muestra colas con espera, puestos, turnos activos y equipos", async () => {
    montar();
    const colas = await screen.findByRole("region", { name: "Colas" });
    expect(within(colas).getByRole("row", { name: /Laboratorio A · Toma de muestras 1 40 min/ })).toBeInTheDocument();
    const puestos = screen.getByRole("region", { name: "Puestos" });
    expect(within(puestos).getByRole("row", { name: "Ventanilla 1 Atendiendo op1 A001 · Llamado" })).toBeInTheDocument();
    expect(within(fila("A001")).getByText("espera 1 h 00 min")).toBeInTheDocument();
    expect(within(fila("A002")).getByText("Preferencial")).toBeInTheDocument();
    const equipos = screen.getByRole("region", { name: "Equipos" });
    expect(within(equipos).getByRole("row", { name: "Pantalla laboratorio Sin comunicación 09:40" })).toHaveClass("alerta");
  });
});

describe("reasignación (CP-16)", () => {
  it("ofrece solo destinos elegibles y envía origen, destino y motivo", async () => {
    const { servidor, usuario } = montar();
    await usuario.click(await within(await screen.findByRole("listitem", { name: "Turno A001" })).findByRole("button", { name: "Reasignar" }));

    const destino = within(fila("A001")).getByRole("combobox", { name: "Nuevo puesto" });
    expect(within(destino).getAllByRole("option").map((o) => o.textContent)).toEqual(["Ventanilla 2"]);
    const confirmar = within(fila("A001")).getByRole("button", { name: "Confirmar reasignación" });
    expect(confirmar).toBeDisabled();
    await usuario.type(within(fila("A001")).getByRole("textbox", { name: "Motivo de la reasignación" }), "V1 sin sistema");
    await usuario.click(confirmar);

    expect(servidor.reasignar).toHaveBeenCalledWith(7, 1, 2, "V1 sin sistema");
    expect(await within(fila("A001")).findByText("V2")).toBeInTheDocument();
    expect(within(fila("A001")).queryByRole("form")).not.toBeInTheDocument();
  });

  it("un turno en cola no se reasigna", async () => {
    montar();
    await screen.findByRole("listitem", { name: "Turno A002" });
    expect(within(fila("A002")).queryByRole("button", { name: "Reasignar" })).not.toBeInTheDocument();
  });

  it("si el turno cambió, muestra el motivo y recarga la vista", async () => {
    const { servidor, usuario } = montar();
    await usuario.click(await within(await screen.findByRole("listitem", { name: "Turno A001" })).findByRole("button", { name: "Reasignar" }));
    await usuario.type(within(fila("A001")).getByRole("textbox"), "V1 sin sistema");
    servidor.turnos = servidor.turnos.filter((t) => t.id !== 7); // otra sesión lo finalizó
    const vistasAntes = servidor.vista.mock.calls.length;

    await usuario.click(within(fila("A001")).getByRole("button", { name: "Confirmar reasignación" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("El turno cambió de estado o de puesto. Actualice la vista.");
    expect(servidor.vista.mock.calls.length).toBeGreaterThan(vistasAntes);
    expect(screen.queryByRole("listitem", { name: "Turno A001" })).not.toBeInTheDocument();
  });
});

describe("cierre de jornada (CP-17)", () => {
  it("se bloquea con turnos activos y se permite tras cancelarlos", async () => {
    const { servidor, usuario } = montar();
    await usuario.click(await screen.findByRole("button", { name: "Cerrar jornada" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Resuelva los turnos activos antes de cerrar la jornada.");

    for (const codigo of ["A001", "A002"]) {
      await usuario.click(within(fila(codigo)).getByRole("button", { name: "Cancelar turno" }));
      await usuario.type(within(fila(codigo)).getByRole("textbox", { name: "Motivo de la cancelación" }), "Cierre");
      await usuario.click(within(fila(codigo)).getByRole("button", { name: "Confirmar cancelación" }));
      await screen.findByText(codigo === "A002" ? "No hay turnos activos." : /A002/);
    }
    expect(servidor.cancelar).toHaveBeenCalledWith(8, "Cierre");

    await usuario.click(screen.getByRole("button", { name: "Cerrar jornada" }));

    expect(await screen.findByText("No hay una jornada abierta.")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    const indicadores = screen.getByRole("region", { name: "Indicadores por jornada" });
    expect(await within(indicadores).findByRole("option", { name: "2026-12-02 · cerrada" })).toBeInTheDocument();
  });

  it("sin jornada se puede abrir una", async () => {
    const servidor = new Servidor();
    servidor.jornada = null;
    const { usuario } = montar(servidor);
    await usuario.click(await screen.findByRole("button", { name: "Abrir jornada" }));
    expect(servidor.abrirJornada).toHaveBeenCalled();
    expect(await screen.findByRole("button", { name: "Cerrar jornada" })).toBeInTheDocument();
  });
});

describe("indicadores (TD-29)", () => {
  it("muestra conteos y tiempos en minutos de la jornada más reciente", async () => {
    const { servidor } = montar();
    const indicadores = await screen.findByRole("region", { name: "Indicadores por jornada" });
    expect(await within(indicadores).findByRole("row", { name: "A · Toma de muestras 2 1 0 1 4 min 1 min 5 min" })).toBeInTheDocument();
    expect(servidor.indicadores).toHaveBeenCalledWith(4);
  });
});

describe("actualización", () => {
  it("consulta la vista periódicamente", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const servidor = new Servidor();
      render(<Supervision cliente={servidor} usuario={{ username: "sup", roles: ["supervisor"] }} alSalir={async () => undefined} intervaloMs={1000} />);
      await screen.findByRole("region", { name: "Colas" });
      const antes = servidor.vista.mock.calls.length;
      await act(async () => {
        await vi.advanceTimersByTimeAsync(1000);
      });
      expect(servidor.vista.mock.calls.length).toBe(antes + 1);
    } finally {
      vi.useRealTimers();
    }
  });

  it("cerrar sesión", async () => {
    const { alSalir, usuario } = montar();
    await usuario.click(await screen.findByRole("button", { name: "Cerrar sesión" }));
    expect(alSalir).toHaveBeenCalled();
  });
});
