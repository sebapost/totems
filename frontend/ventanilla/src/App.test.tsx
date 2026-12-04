import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { ClienteVentanilla, Resultado } from "./api";
import type { ClienteSupervision } from "./apiSupervision";
import { App } from "./App";
import type { EstadoTurno, Jornada, Panel, Puesto } from "./tipos";

const V1: Puesto = {
  id: 1,
  nombre: "V1",
  rotulo_publico: "Ventanilla 1",
  servicios: [{ id: 10, prefijo: "A", nombre_publico: "Toma de muestras" }],
  pausado: false,
};
const V2: Puesto = { ...V1, id: 2, nombre: "V2", rotulo_publico: "Ventanilla 2" };
const JORNADA: Jornada = { id: 1, dia: "2026-12-02", abierta_en: "2026-12-02T08:00:00-03:00", abierta_por: "sup" };

function ok<T>(datos: T): Resultado<T> {
  return { ok: true, datos };
}
function falla(status: number, mensaje: string): Resultado<never> {
  return { ok: false, status, mensaje };
}

const SIGUIENTE: Record<string, EstadoTurno | null> = {
  asignado: "llamado",
  llamado: "en_atencion",
  en_atencion: null,
};

/** Servidor en memoria con las reglas básicas del real. */
const EN_CURSO = "Termine o devuelva el turno en curso antes de dejar el puesto.";

class Servidor implements ClienteVentanilla {
  sesion = false;
  puesto: Puesto | null = null;
  jornada: Jornada | null = JORNADA;
  puedeAbrir = false;
  cola = ["A001", "A002"];
  turno: Panel["turno"] = null;
  ocupados = new Set<number>();
  pausado = false;
  eventos: string[] = [];

  panelActual(): Panel {
    if (!this.puesto) throw new Error("sin puesto");
    return {
      puesto: { ...this.puesto, pausado: this.pausado },
      jornada: this.jornada,
      colas: [{ servicio: "A", nombre: "Toma de muestras", pendientes: this.cola.length, espera_desde: this.cola.length ? "2026-12-02T09:00:00-03:00" : null }],
      turno: this.turno,
      puede_abrir_jornada: this.puedeAbrir,
    };
  }

  yo = vi.fn(async () => (this.sesion ? ok({ username: "op1", roles: ["operador"] }) : falla(403, "Sin sesión")));
  iniciarSesion = vi.fn(async (usuario: string, clave: string) => {
    if (usuario !== "op1" || clave !== "clave") return falla(400, "Usuario o clave incorrectos.");
    this.sesion = true;
    return ok({ username: "op1", roles: ["operador"] });
  });
  cerrarSesion = vi.fn(async () => {
    if (this.turno) return falla(409, EN_CURSO); // el servidor cierra el puesto al salir
    this.sesion = false;
    this.puesto = null;
    return ok(null);
  });
  puestos = vi.fn(async () => ok([V1, V2]));
  elegirPuesto = vi.fn(async (id: number) => {
    if (this.ocupados.has(id)) return falla(409, "Otro operador está usando ese puesto.");
    this.puesto = id === 1 ? V1 : V2;
    return ok(this.puesto);
  });
  dejarPuesto = vi.fn(async () => {
    if (this.turno) return falla(409, EN_CURSO);
    this.puesto = null;
    return ok(null);
  });
  panel = vi.fn(async () => (this.puesto ? ok(this.panelActual()) : falla(409, "Elija un puesto antes de atender.")));
  abrirJornada = vi.fn(async () => {
    this.jornada = JORNADA;
    return ok(JORNADA);
  });
  pausar = vi.fn(async () => {
    this.pausado = true;
    return ok(this.panelActual());
  });
  reanudar = vi.fn(async () => {
    this.pausado = false;
    return ok(this.panelActual());
  });
  devolver = vi.fn(async (turno: number, motivo: string) => {
    this.eventos.push(`devolver:${turno}:${motivo}`);
    if (this.turno) this.cola.unshift(this.turno.codigo);
    this.turno = null;
    return ok(this.panelActual());
  });
  siguiente = vi.fn(async () => {
    if (this.pausado) return falla(409, "Su puesto está en pausa.");
    if (!this.jornada) return falla(409, "No hay una jornada abierta.");
    const codigo = this.cola.shift();
    if (codigo && !this.turno) {
      this.turno = { id: 1, codigo, servicio: "Toma de muestras", estado: "asignado", preferencial: codigo === "A002", emitido_en: "2026-12-02T09:00:00-03:00", llamado_en: null };
    }
    return ok(this.panelActual());
  });
  actuar = vi.fn(async (accion: string, turno: number) => {
    this.eventos.push(`${accion}:${turno}`);
    if (!this.turno) return falla(404, "El turno no está asignado a su puesto.");
    if (accion === "ausente" || accion === "finalizar") this.turno = null;
    else if (accion === "repetir") this.turno = { ...this.turno, llamado_en: "2026-12-02T09:06:00-03:00" };
    else {
      const estado = SIGUIENTE[this.turno.estado];
      if (estado) this.turno = { ...this.turno, estado, llamado_en: "2026-12-02T09:05:00-03:00" };
    }
    return ok(this.panelActual());
  });
}

async function iniciar(servidor = new Servidor(), props: { intervaloMs?: number } = {}) {
  const usuario = userEvent.setup();
  const supervision = {} as ClienteSupervision; // Un operador nunca la usa.
  render(<App cliente={servidor} supervision={supervision} ahora={() => new Date("2026-12-02T12:30:00Z")} {...props} />);
  return { servidor, usuario };
}

async function ingresar(servidor = new Servidor()) {
  const { usuario } = await iniciar(servidor);
  await usuario.type(await screen.findByLabelText("Usuario"), "op1");
  await usuario.type(screen.getByLabelText("Clave"), "clave");
  await usuario.click(screen.getByRole("button", { name: "Ingresar" }));
  return { servidor, usuario };
}

async function enPuesto(servidor = new Servidor()) {
  const r = await ingresar(servidor);
  await r.usuario.click(await screen.findByRole("button", { name: /Ventanilla 1/ }));
  await screen.findByRole("heading", { name: "Colas de su puesto" });
  return r;
}

describe("ingreso", () => {
  it("con clave incorrecta lo informa y no entra", async () => {
    const { usuario } = await iniciar();
    await usuario.type(await screen.findByLabelText("Usuario"), "op1");
    await usuario.type(screen.getByLabelText("Clave"), "mala");
    await usuario.click(screen.getByRole("button", { name: "Ingresar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Usuario o clave incorrectos.");
    expect(screen.getByRole("button", { name: "Ingresar" })).toBeInTheDocument();
  });

  it("sin datos no se puede enviar", async () => {
    await iniciar();
    expect(await screen.findByRole("button", { name: "Ingresar" })).toBeDisabled();
  });

  it("con sesión vigente y puesto en uso va directo al panel", async () => {
    const servidor = new Servidor();
    servidor.sesion = true;
    servidor.puesto = V1;
    await iniciar(servidor);
    expect(await screen.findByText("Ventanilla 1")).toBeInTheDocument();
    expect(servidor.iniciarSesion).not.toHaveBeenCalled();
  });

  it("una cuenta sin rol de operador vuelve al ingreso con el motivo", async () => {
    const servidor = new Servidor();
    servidor.sesion = true;
    servidor.panel.mockResolvedValueOnce(falla(403, "No tiene permiso para realizar esta acción."));
    await iniciar(servidor);
    expect(await screen.findByRole("alert")).toHaveTextContent("No tiene permiso");
    expect(screen.getByRole("button", { name: "Ingresar" })).toBeInTheDocument();
  });
});

describe("puesto", () => {
  it("muestra los puestos autorizados con sus servicios", async () => {
    await ingresar();
    const puestos = await screen.findAllByRole("button", { name: /Ventanilla/ });
    expect(puestos.map((b) => b.textContent)).toEqual([
      "Ventanilla 1Toma de muestras",
      "Ventanilla 2Toma de muestras",
    ]);
  });

  it("un puesto ocupado por otro operador se informa", async () => {
    const servidor = new Servidor();
    servidor.ocupados.add(2);
    const { usuario } = await ingresar(servidor);
    await usuario.click(await screen.findByRole("button", { name: /Ventanilla 2/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Otro operador está usando ese puesto.");
  });

  it("cambiar de puesto lo libera y vuelve a la elección", async () => {
    const { servidor, usuario } = await enPuesto();
    await usuario.click(screen.getByRole("button", { name: "Cambiar puesto" }));
    expect(await screen.findByRole("heading", { name: "Elija su puesto" })).toBeInTheDocument();
    expect(servidor.dejarPuesto).toHaveBeenCalledOnce();
  });

  it.each(["Cerrar sesión", "Cambiar puesto"])("con un turno en curso, %s muestra el motivo y no sale", async (boton) => {
    const { servidor, usuario } = await enPuesto();
    servidor.turno = { id: 1, codigo: "A001", servicio: "A", estado: "en_atencion", preferencial: false, emitido_en: "2026-12-02T09:00:00-03:00", llamado_en: "2026-12-02T09:04:00-03:00" };
    await usuario.click(screen.getByRole("button", { name: "Solicitar siguiente turno" }));
    await screen.findByText("A001");

    await usuario.click(screen.getByRole("button", { name: boton }));

    expect(await screen.findByRole("alert")).toHaveTextContent(EN_CURSO);
    expect(screen.getByText("A001")).toBeInTheDocument();
    expect(servidor.sesion).toBe(true);
  });

  it("cerrar sesión vuelve al ingreso", async () => {
    const { servidor, usuario } = await enPuesto();
    await usuario.click(screen.getByRole("button", { name: "Cerrar sesión" }));
    expect(await screen.findByRole("button", { name: "Ingresar" })).toBeInTheDocument();
    expect(servidor.sesion).toBe(false);
  });
});

describe("panel", () => {
  it("muestra las colas del puesto con espera", async () => {
    await enPuesto();
    const fila = screen.getAllByRole("row")[1];
    expect(fila?.textContent).toBe("A · Toma de muestras2" + "30 min");
    expect(screen.getByText(/Jornada abierta por sup a las 08:00/)).toBeInTheDocument();
  });

  it("sin jornada no permite pedir turnos y ofrece abrirla si tiene permiso", async () => {
    const servidor = new Servidor();
    servidor.jornada = null;
    servidor.puedeAbrir = true;
    const { usuario } = await enPuesto(servidor);
    expect(screen.getByRole("button", { name: "Solicitar siguiente turno" })).toBeDisabled();
    await usuario.click(screen.getByRole("button", { name: "Abrir jornada" }));
    expect(await screen.findByText(/Jornada abierta por sup/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Solicitar siguiente turno" })).toBeEnabled();
  });

  it("sin permiso no ofrece abrir la jornada", async () => {
    const servidor = new Servidor();
    servidor.jornada = null;
    await enPuesto(servidor);
    expect(screen.getByRole("status")).toHaveTextContent("No hay una jornada abierta.");
    expect(screen.queryByRole("button", { name: "Abrir jornada" })).not.toBeInTheDocument();
  });

  it("cp15: recibe, llama, repite, atiende y finaliza", async () => {
    const { servidor, usuario } = await enPuesto();
    const pulsar = async (nombre: string) => usuario.click(await screen.findByRole("button", { name: nombre }));

    await pulsar("Solicitar siguiente turno");
    const turno = await screen.findByRole("region", { name: "Turno en curso" });
    expect(within(turno).getByText("A001")).toBeInTheDocument();
    expect(within(turno).getByText("Asignado, sin llamar")).toBeInTheDocument();
    expect(within(turno).getAllByRole("button").map((b) => b.textContent)).toEqual([
      "Llamar",
      "Devolver a la cola",
    ]);

    await pulsar("Llamar");
    expect(await screen.findByText("Llamado")).toBeInTheDocument();
    expect(screen.getByText(/llamado 09:05/)).toBeInTheDocument();
    await pulsar("Repetir llamado");
    expect(await screen.findByText(/llamado 09:06/)).toBeInTheDocument();
    await pulsar("Iniciar atención");
    await pulsar("Finalizar atención");

    expect(await screen.findByRole("button", { name: "Solicitar siguiente turno" })).toBeEnabled();
    expect(servidor.eventos).toEqual(["llamar:1", "repetir:1", "iniciar:1", "finalizar:1"]);
  });

  it("puede marcar que el paciente no se presentó", async () => {
    const { servidor, usuario } = await enPuesto();
    await usuario.click(screen.getByRole("button", { name: "Solicitar siguiente turno" }));
    await usuario.click(await screen.findByRole("button", { name: "Llamar" }));
    await usuario.click(await screen.findByRole("button", { name: "No se presentó" }));
    expect(await screen.findByRole("button", { name: "Solicitar siguiente turno" })).toBeInTheDocument();
    expect(servidor.eventos).toEqual(["llamar:1", "ausente:1"]);
  });

  it("cp10: si no quedan turnos lo avisa", async () => {
    const servidor = new Servidor();
    servidor.cola = [];
    const { usuario } = await enPuesto(servidor);
    await usuario.click(screen.getByRole("button", { name: "Solicitar siguiente turno" }));
    expect(await screen.findByText("No hay turnos en espera para su puesto.")).toBeInTheDocument();
  });

  it("si el servidor rechaza una acción muestra el motivo y recarga el panel", async () => {
    const { servidor, usuario } = await enPuesto();
    await usuario.click(screen.getByRole("button", { name: "Solicitar siguiente turno" }));
    servidor.actuar.mockResolvedValueOnce(falla(409, "El estado del turno no permite esa acción."));
    servidor.turno = null;
    await usuario.click(await screen.findByRole("button", { name: "Llamar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("El estado del turno no permite esa acción.");
    expect(screen.queryByRole("region", { name: "Turno en curso" })).not.toBeInTheDocument();
  });

  it("los botones se bloquean mientras la acción está en curso", async () => {
    const { servidor, usuario } = await enPuesto();
    let soltar: () => void = () => {};
    servidor.siguiente.mockImplementationOnce(
      () => new Promise((r) => (soltar = () => r(ok(servidor.panelActual())))),
    );
    await usuario.click(screen.getByRole("button", { name: "Solicitar siguiente turno" }));
    expect(screen.getByRole("button", { name: "Solicitar siguiente turno" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Cambiar puesto" })).toBeDisabled();
    await act(async () => soltar());
    expect(screen.getByRole("button", { name: "Solicitar siguiente turno" })).toBeEnabled();
  });

  it("se actualiza solo cada cierto tiempo", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const servidor = new Servidor();
      servidor.sesion = true;
      servidor.puesto = V1;
      await iniciar(servidor, { intervaloMs: 1000 });
      await screen.findByText("Ventanilla 1");
      servidor.cola.push("A003");
      await act(async () => {
        await vi.advanceTimersByTimeAsync(1000);
      });
      expect(screen.getAllByRole("row")[1]?.textContent).toContain("3");
    } finally {
      vi.useRealTimers();
    }
  });
});

describe("pausa del puesto", () => {
  it("pausar avisa, bloquea pedir turnos y reanudar lo restablece", async () => {
    const { servidor, usuario } = await enPuesto();
    await usuario.click(screen.getByRole("button", { name: "Pausar puesto" }));
    expect(await screen.findByText("Puesto en pausa: no recibe turnos nuevos.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Solicitar siguiente turno" })).toBeDisabled();
    expect(servidor.pausar).toHaveBeenCalledOnce();

    await usuario.click(screen.getByRole("button", { name: "Reanudar puesto" }));
    expect(await screen.findByRole("button", { name: "Pausar puesto" })).toBeInTheDocument();
    expect(screen.queryByText("Puesto en pausa: no recibe turnos nuevos.")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Solicitar siguiente turno" })).toBeEnabled();
  });

  it("en pausa se puede terminar el turno en curso", async () => {
    const { usuario } = await enPuesto();
    await usuario.click(screen.getByRole("button", { name: "Solicitar siguiente turno" }));
    await usuario.click(await screen.findByRole("button", { name: "Pausar puesto" }));
    expect(await screen.findByRole("button", { name: "Llamar" })).toBeEnabled();
  });
});

describe("devolver a la cola", () => {
  it("cp13: pide el motivo y devuelve el turno", async () => {
    const { servidor, usuario } = await enPuesto();
    await usuario.click(screen.getByRole("button", { name: "Solicitar siguiente turno" }));
    await usuario.click(await screen.findByRole("button", { name: "Llamar" }));
    await usuario.click(await screen.findByRole("button", { name: "Devolver a la cola" }));

    const confirmar = screen.getByRole("button", { name: "Confirmar devolución" });
    expect(confirmar).toBeDisabled();
    await usuario.type(screen.getByLabelText("Motivo de la devolución"), "Falta orden médica");
    await usuario.click(confirmar);

    expect(await screen.findByRole("button", { name: "Solicitar siguiente turno" })).toBeInTheDocument();
    expect(servidor.eventos).toEqual(["llamar:1", "devolver:1:Falta orden médica"]);
  });

  it("cancelar la devolución mantiene el turno", async () => {
    const { servidor, usuario } = await enPuesto();
    await usuario.click(screen.getByRole("button", { name: "Solicitar siguiente turno" }));
    await usuario.click(await screen.findByRole("button", { name: "Devolver a la cola" }));
    await usuario.type(screen.getByLabelText("Motivo de la devolución"), "x");
    await usuario.click(screen.getByRole("button", { name: "Cancelar" }));
    expect(screen.queryByLabelText("Motivo de la devolución")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Llamar" })).toBeInTheDocument();
    expect(servidor.devolver).not.toHaveBeenCalled();
  });

  it("un motivo en blanco no permite confirmar", async () => {
    const { usuario } = await enPuesto();
    await usuario.click(screen.getByRole("button", { name: "Solicitar siguiente turno" }));
    await usuario.click(await screen.findByRole("button", { name: "Devolver a la cola" }));
    await usuario.type(screen.getByLabelText("Motivo de la devolución"), "   ");
    expect(screen.getByRole("button", { name: "Confirmar devolución" })).toBeDisabled();
  });
});

describe("preferencia", () => {
  it("marca el turno preferencial", async () => {
    const servidor = new Servidor();
    servidor.cola = ["A002"];
    const { usuario } = await enPuesto(servidor);
    await usuario.click(screen.getByRole("button", { name: "Solicitar siguiente turno" }));
    const turno = await screen.findByRole("region", { name: "Turno en curso" });
    expect(within(turno).getByText("Preferencial")).toBeInTheDocument();
  });

  it("un turno ordinario no lleva la marca", async () => {
    const { usuario } = await enPuesto();
    await usuario.click(screen.getByRole("button", { name: "Solicitar siguiente turno" }));
    const turno = await screen.findByRole("region", { name: "Turno en curso" });
    expect(within(turno).queryByText("Preferencial")).not.toBeInTheDocument();
  });
});

describe("supervisor", () => {
  it("al ingresar ve la supervisión y no la elección de puesto", async () => {
    const servidor = new Servidor();
    servidor.yo.mockResolvedValue(ok({ username: "sup", roles: ["supervisor"] }));
    const supervision = {
      vista: vi.fn(async () => falla(503, "Vista de prueba")),
      jornadas: vi.fn(async () => ok([])),
    } as unknown as ClienteSupervision;
    render(<App cliente={servidor} supervision={supervision} />);

    expect(await screen.findByRole("alert")).toHaveTextContent("Vista de prueba");
    expect(supervision.vista).toHaveBeenCalled();
    expect(servidor.panel).not.toHaveBeenCalled();
  });
});
