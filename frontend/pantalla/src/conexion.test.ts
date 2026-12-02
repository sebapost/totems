import type { EstadoSala } from "@turnos/shared/tipos";
import { describe, expect, it } from "vitest";
import type { ResultadoEstado } from "./api";
import { conectar, conexionDe, esperaDeReconexion, type EstadoPantalla, type Socket } from "./conexion";

function vista(codigo: string): EstadoSala {
  return {
    llamados: [{ codigo, destino: "Ventanilla 1", llamado_en: "2026-12-02T12:00:00Z" }],
    proximos: [],
    historial: [],
    generado_en: "2026-12-02T12:00:00Z",
  };
}

class SocketFalso implements Socket {
  onopen: Socket["onopen"] = null;
  onmessage: Socket["onmessage"] = null;
  onclose: Socket["onclose"] = null;
  cerrado = false;
  abrir() {
    this.onopen?.(new Event("open"));
  }
  avisar(datos: unknown) {
    this.onmessage?.(new MessageEvent("message", { data: datos }));
  }
  caer() {
    this.onclose?.(new CloseEvent("close"));
  }
  close() {
    this.cerrado = true;
  }
}

/** Arma una conexión con servidor, sockets y reloj falsos. */
function escenario(respuestas: ResultadoEstado[]) {
  const sockets: SocketFalso[] = [];
  const programados: { accion: () => void; ms: number; cancelado: boolean }[] = [];
  const estados: EstadoPantalla[] = [];
  let consultas = 0;
  const detener = conectar({
    obtenerEstado: async () => {
      consultas++;
      return respuestas.shift() ?? { ok: false, mensaje: "sin respuesta preparada" };
    },
    abrirSocket: () => {
      const s = new SocketFalso();
      sockets.push(s);
      return s;
    },
    programar: (accion, ms) => {
      const tarea = { accion, ms, cancelado: false };
      programados.push(tarea);
      return () => {
        tarea.cancelado = true;
      };
    },
    alCambiar: (e) => estados.push(e),
  });
  const ultimo = () => estados[estados.length - 1];
  const esperar = () => new Promise((r) => setTimeout(r, 0));
  return { sockets, programados, ultimo, detener, esperar, consultas: () => consultas };
}

describe("esperaDeReconexion", () => {
  it("duplica la espera hasta 30 segundos", () => {
    expect([0, 1, 2, 3, 4, 5, 6].map(esperaDeReconexion)).toEqual([
      1000, 2000, 4000, 8000, 16000, 30000, 30000,
    ]);
  });
});

describe("conexionDe", () => {
  it("solo está en vivo con socket abierto y consulta exitosa", () => {
    expect(conexionDe(false, null)).toBe("conectando");
    expect(conexionDe(true, null)).toBe("conectando");
    expect(conexionDe(true, true)).toBe("en_vivo");
    expect(conexionDe(false, true)).toBe("desactualizada");
    expect(conexionDe(true, false)).toBe("desactualizada");
  });
});

describe("conectar", () => {
  it("parte conectando, consulta y abre el socket", async () => {
    const c = escenario([{ ok: true, estado: vista("A001") }]);
    expect(c.ultimo()).toEqual({ vista: null, conexion: "conectando", mensaje: null });
    await c.esperar();
    expect(c.sockets).toHaveLength(1);
    expect(c.ultimo()?.vista?.llamados[0]?.codigo).toBe("A001");
    expect(c.ultimo()?.conexion).toBe("desactualizada");
  });

  it("queda en vivo al abrir el socket y vuelve a consultar", async () => {
    const c = escenario([
      { ok: true, estado: vista("A001") },
      { ok: true, estado: vista("A002") },
    ]);
    await c.esperar();
    c.sockets[0]?.abrir();
    await c.esperar();
    expect(c.consultas()).toBe(2);
    expect(c.ultimo()).toMatchObject({ conexion: "en_vivo", mensaje: null });
    expect(c.ultimo()?.vista?.llamados[0]?.codigo).toBe("A002");
  });

  it("cada aviso de cambio trae el estado nuevo", async () => {
    const c = escenario([
      { ok: true, estado: vista("A001") },
      { ok: true, estado: vista("A001") },
      { ok: true, estado: vista("A007") },
    ]);
    await c.esperar();
    c.sockets[0]?.abrir();
    await c.esperar();
    c.sockets[0]?.avisar(JSON.stringify({ tipo: "cambio" }));
    await c.esperar();
    expect(c.ultimo()?.vista?.llamados[0]?.codigo).toBe("A007");
  });

  it("ignora mensajes que no son avisos de cambio", async () => {
    const c = escenario([{ ok: true, estado: vista("A001") }, { ok: true, estado: vista("A001") }]);
    await c.esperar();
    c.sockets[0]?.abrir();
    await c.esperar();
    for (const datos of ["no es json", JSON.stringify({ tipo: "otro" }), JSON.stringify({}), 42]) {
      c.sockets[0]?.avisar(datos);
    }
    await c.esperar();
    expect(c.consultas()).toBe(2);
  });

  it("cp18: al caer conserva la vista, avisa y se reconecta con espera creciente", async () => {
    const c = escenario([
      { ok: true, estado: vista("A001") },
      { ok: true, estado: vista("A001") },
      { ok: true, estado: vista("A009") },
    ]);
    await c.esperar();
    c.sockets[0]?.abrir();
    await c.esperar();

    c.sockets[0]?.caer();
    expect(c.ultimo()).toMatchObject({ conexion: "desactualizada" });
    expect(c.ultimo()?.vista?.llamados[0]?.codigo).toBe("A001");
    expect(c.programados.map((p) => p.ms)).toEqual([1000]);

    c.programados[0]?.accion();
    c.sockets[1]?.caer();
    expect(c.programados.map((p) => p.ms)).toEqual([1000, 2000]);

    c.programados[1]?.accion();
    c.sockets[2]?.abrir();
    await c.esperar();
    expect(c.ultimo()).toMatchObject({ conexion: "en_vivo" });
    expect(c.ultimo()?.vista?.llamados[0]?.codigo).toBe("A009");

    c.sockets[2]?.caer();
    expect(c.programados[2]?.ms).toBe(1000);
  });

  it("si la consulta falla conserva la vista anterior y muestra el motivo", async () => {
    const c = escenario([
      { ok: true, estado: vista("A001") },
      { ok: false, mensaje: "Sin conexión con el servidor." },
    ]);
    await c.esperar();
    c.sockets[0]?.abrir();
    await c.esperar();
    expect(c.ultimo()).toMatchObject({
      conexion: "desactualizada",
      mensaje: "Sin conexión con el servidor.",
    });
    expect(c.ultimo()?.vista?.llamados[0]?.codigo).toBe("A001");
  });

  it("una respuesta vieja no pisa a una más nueva", async () => {
    const pendientes: ((r: ResultadoEstado) => void)[] = [];
    const estados: EstadoPantalla[] = [];
    let socket: SocketFalso | undefined;
    conectar({
      obtenerEstado: () => new Promise((r) => pendientes.push(r)),
      abrirSocket: () => (socket = new SocketFalso()),
      programar: () => () => {},
      alCambiar: (e) => estados.push(e),
    });
    socket?.abrir();
    pendientes[1]?.({ ok: true, estado: vista("NUEVA") });
    pendientes[0]?.({ ok: true, estado: vista("VIEJA") });
    await new Promise((r) => setTimeout(r, 0));
    expect(estados[estados.length - 1]?.vista?.llamados[0]?.codigo).toBe("NUEVA");
  });

  it("al detenerse cierra el socket, cancela el reintento y no publica más", async () => {
    const c = escenario([{ ok: true, estado: vista("A001") }]);
    c.sockets[0]?.caer();
    const publicados = c.ultimo();
    c.detener();
    await c.esperar();
    expect(c.sockets[0]?.cerrado).toBe(true);
    expect(c.programados[0]?.cancelado).toBe(true);
    expect(c.ultimo()).toBe(publicados);
  });
});
