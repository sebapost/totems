/**
 * Sesión del tótem como máquina de estados pura (TD-09, TD-10, TD-11).
 *
 * Cada fase lleva solo los datos que le corresponden: no existe un ticket sin
 * confirmar ni una emisión sin su pedido. La versión del flujo se fija al
 * cargar y la sesión la conserva hasta terminar, cancelar o vencer.
 */
import { parsearRut } from "@turnos/shared/rut";
import type { Boton, Pantalla, PedidoEmision, Ticket, VersionFlujo } from "@turnos/shared/tipos";

export type Errores = Record<string, string>;

export interface Navegando {
  fase: "navegando";
  flujo: VersionFlujo;
  /** Pantallas visitadas; la última es la actual. */
  pila: string[];
  /** Botones pulsados, uno por cada avance. */
  ruta: string[];
  datos: Record<string, string>;
  errores: Errores;
}

export type Estado =
  | { fase: "cargando" }
  | { fase: "sin_flujo"; mensaje: string }
  | Navegando
  | { fase: "emitiendo"; pedido: PedidoEmision; sinRespuesta: boolean; anterior: Navegando }
  | { fase: "confirmado"; ticket: Ticket; impresion: "imprimiendo" | "ok" | "fallo" }
  | { fase: "rechazado"; mensaje: string };

export type Evento =
  | { tipo: "flujo_cargado"; flujo: VersionFlujo }
  | { tipo: "flujo_no_disponible"; mensaje: string }
  | { tipo: "pulsar"; boton: string; clave: string }
  | { tipo: "escribir"; campo: string; valor: string }
  | { tipo: "volver" }
  | { tipo: "cancelar" }
  | { tipo: "inactividad" }
  | { tipo: "emision_confirmada"; ticket: Ticket }
  | { tipo: "emision_rechazada"; mensaje: string; campos?: Errores }
  | { tipo: "emision_sin_respuesta" }
  | { tipo: "impresion_terminada"; ok: boolean }
  | { tipo: "reimprimir" }
  | { tipo: "terminar" };

export const inicial: Estado = { fase: "cargando" };

export function pantallaActual(estado: Navegando): Pantalla {
  const id = estado.pila[estado.pila.length - 1];
  const pantalla = estado.flujo.definicion.pantallas.find((p) => p.id === id);
  if (!pantalla) throw new Error(`La pantalla «${id}» no existe en la versión ${estado.flujo.numero}.`);
  return pantalla;
}

function erroresDePantalla(pantalla: Pantalla, datos: Record<string, string>): Errores {
  const errores: Errores = {};
  for (const campo of pantalla.campos ?? []) {
    const valor = (datos[campo.id] ?? "").trim();
    if (!valor) {
      if (campo.obligatorio) errores[campo.id] = "Este dato es obligatorio.";
      continue;
    }
    const rut = parsearRut(valor);
    if (!rut.ok) errores[campo.id] = rut.error;
  }
  return errores;
}

/** Datos de los campos de las pantallas del recorrido actual, sin los que se dejaron atrás. */
function datosDelRecorrido(estado: Navegando): Record<string, string> {
  const ids = new Set(
    estado.flujo.definicion.pantallas
      .filter((p) => estado.pila.includes(p.id))
      .flatMap((p) => (p.campos ?? []).map((c) => c.id)),
  );
  return Object.fromEntries(
    Object.entries(estado.datos).filter(([id, valor]) => ids.has(id) && valor.trim() !== ""),
  );
}

function pulsar(estado: Navegando, boton: Boton, clave: string): Estado {
  const errores = erroresDePantalla(pantallaActual(estado), estado.datos);
  if (Object.keys(errores).length > 0) return { ...estado, errores };
  const ruta = [...estado.ruta, boton.id];
  if (boton.ir_a) return { ...estado, pila: [...estado.pila, boton.ir_a], ruta, errores: {} };
  return {
    fase: "emitiendo",
    sinRespuesta: false,
    pedido: { clave, version: estado.flujo.version, ruta, datos: datosDelRecorrido(estado) },
    anterior: estado,
  };
}

function navegar(estado: Navegando, evento: Evento): Estado {
  switch (evento.tipo) {
    case "pulsar": {
      const boton = pantallaActual(estado).botones.find((b) => b.id === evento.boton);
      return boton ? pulsar(estado, boton, evento.clave) : estado;
    }
    case "escribir": {
      const { [evento.campo]: _corregido, ...errores } = estado.errores;
      return { ...estado, datos: { ...estado.datos, [evento.campo]: evento.valor }, errores };
    }
    case "volver":
      if (estado.pila.length === 1) return estado;
      return { ...estado, pila: estado.pila.slice(0, -1), ruta: estado.ruta.slice(0, -1), errores: {} };
    case "cancelar":
    case "inactividad":
      return inicial;
    default:
      return estado;
  }
}

function emitir(estado: Extract<Estado, { fase: "emitiendo" }>, evento: Evento): Estado {
  switch (evento.tipo) {
    case "emision_confirmada":
      return { fase: "confirmado", ticket: evento.ticket, impresion: "imprimiendo" };
    case "emision_sin_respuesta":
      return { ...estado, sinRespuesta: true };
    case "emision_rechazada":
      if (evento.campos) return { ...estado.anterior, errores: evento.campos };
      return { fase: "rechazado", mensaje: evento.mensaje };
    default:
      return estado;
  }
}

function confirmar(estado: Extract<Estado, { fase: "confirmado" }>, evento: Evento): Estado {
  switch (evento.tipo) {
    case "impresion_terminada":
      return { ...estado, impresion: evento.ok ? "ok" : "fallo" };
    case "reimprimir":
      return { ...estado, impresion: "imprimiendo" };
    case "terminar":
    case "cancelar":
      return inicial;
    default:
      return estado;
  }
}

export function reducir(estado: Estado, evento: Evento): Estado {
  switch (estado.fase) {
    case "cargando":
      if (evento.tipo === "flujo_cargado") {
        const { flujo } = evento;
        return { fase: "navegando", flujo, pila: [flujo.definicion.inicio], ruta: [], datos: {}, errores: {} };
      }
      if (evento.tipo === "flujo_no_disponible") return { fase: "sin_flujo", mensaje: evento.mensaje };
      return estado;
    case "navegando":
      return navegar(estado, evento);
    case "emitiendo":
      return emitir(estado, evento);
    case "confirmado":
      return confirmar(estado, evento);
    case "sin_flujo":
    case "rechazado":
      return evento.tipo === "terminar" || evento.tipo === "cancelar" ? inicial : estado;
  }
}
