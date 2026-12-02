import { describe, expect, it } from "vitest";
import type { Ticket, VersionFlujo } from "@turnos/shared/tipos";
import { type Estado, type Evento, inicial, reducir } from "./sesion";

/** Categoría → subcategoría → RUT → servicio, más un botón directo (CP-05). */
export const FLUJO: VersionFlujo = {
  version: 7,
  flujo: "Hall",
  numero: 2,
  definicion: {
    inicio: "inicio",
    inactividad_segundos: 30,
    pantallas: [
      {
        id: "inicio",
        titulo: "¿Qué necesita?",
        botones: [
          { id: "lab", texto: "Laboratorio", ir_a: "lab" },
          { id: "farmacia", texto: "Farmacia", emitir: { servicio: "B" } },
        ],
      },
      {
        id: "lab",
        titulo: "Laboratorio",
        botones: [{ id: "muestras", texto: "Toma de muestras", ir_a: "rut" }],
      },
      {
        id: "rut",
        titulo: "Identificación",
        campos: [{ id: "rut", tipo: "rut", etiqueta: "Ingrese su RUT", obligatorio: true }],
        botones: [{ id: "general", texto: "Atención general", emitir: { servicio: "A" } }],
      },
    ],
  },
};

const TICKET: Ticket = {
  codigo: "A001",
  servicio: "Toma de muestras",
  emitido_en: "2026-12-02T10:00:00-03:00",
  ventanilla: null,
};

function aplicar(...eventos: Evento[]): Estado {
  return eventos.reduce(reducir, inicial);
}

const cargado: Evento = { tipo: "flujo_cargado", flujo: FLUJO };
const pulsar = (boton: string, clave = "clave-1"): Evento => ({ tipo: "pulsar", boton, clave });
const escribir = (valor: string): Evento => ({ tipo: "escribir", campo: "rut", valor });

describe("navegación", () => {
  it("empieza en la pantalla de inicio de la versión cargada", () => {
    const estado = aplicar(cargado);
    expect(estado).toMatchObject({ fase: "navegando", pila: ["inicio"], ruta: [] });
  });

  it("avanza por categorías y retrocede para cambiar la selección", () => {
    const enRut = aplicar(cargado, pulsar("lab"), pulsar("muestras"));
    expect(enRut).toMatchObject({ pila: ["inicio", "lab", "rut"], ruta: ["lab", "muestras"] });
    const atras = reducir(enRut, { tipo: "volver" });
    expect(atras).toMatchObject({ pila: ["inicio", "lab"], ruta: ["lab"] });
  });

  it("volver en el inicio no hace nada", () => {
    const estado = aplicar(cargado);
    expect(reducir(estado, { tipo: "volver" })).toBe(estado);
  });

  it("un botón que no está en la pantalla actual se ignora", () => {
    const estado = aplicar(cargado);
    expect(reducir(estado, pulsar("muestras"))).toBe(estado);
  });

  it.each(["cancelar", "inactividad"] as const)("%s limpia los datos y vuelve a cargar", (tipo) => {
    const estado = aplicar(cargado, pulsar("lab"), pulsar("muestras"), escribir("12.345.678-5"));
    expect(reducir(estado, { tipo })).toEqual({ fase: "cargando" });
  });
});

describe("captura del RUT", () => {
  const enRut = [cargado, pulsar("lab"), pulsar("muestras")];

  it("un RUT obligatorio vacío impide continuar e identifica el campo", () => {
    const estado = aplicar(...enRut, pulsar("general"));
    expect(estado).toMatchObject({
      fase: "navegando",
      errores: { rut: "Este dato es obligatorio." },
    });
  });

  it("un RUT con dígito incorrecto impide continuar", () => {
    const estado = aplicar(...enRut, escribir("12.345.678-4"), pulsar("general"));
    expect(estado).toMatchObject({
      fase: "navegando",
      errores: { rut: "El dígito verificador no corresponde." },
    });
  });

  it("corregir el campo borra su error", () => {
    const estado = aplicar(...enRut, pulsar("general"), escribir("1"));
    expect(estado).toMatchObject({ fase: "navegando", errores: {} });
  });

  it("un RUT válido emite con la ruta, la versión de la sesión y la clave", () => {
    const estado = aplicar(...enRut, escribir("12.345.678-5"), pulsar("general", "clave-x"));
    expect(estado).toEqual({
      fase: "emitiendo",
      sinRespuesta: false,
      pedido: {
        clave: "clave-x",
        version: 7,
        ruta: ["lab", "muestras", "general"],
        datos: { rut: "12.345.678-5" },
      },
      anterior: expect.objectContaining({ fase: "navegando" }),
    });
  });

  it("no envía datos de pantallas de las que se retrocedió", () => {
    const estado = aplicar(
      ...enRut,
      escribir("12.345.678-5"),
      { tipo: "volver" },
      { tipo: "volver" },
      pulsar("farmacia"),
    );
    expect(estado).toMatchObject({ fase: "emitiendo", pedido: { ruta: ["farmacia"], datos: {} } });
  });
});

describe("emisión", () => {
  const emitiendo = [cargado, pulsar("farmacia", "clave-f")];

  it("un flujo solo de botones emite al pulsar el botón final", () => {
    expect(aplicar(...emitiendo)).toMatchObject({
      fase: "emitiendo",
      pedido: { clave: "clave-f", ruta: ["farmacia"], datos: {} },
    });
  });

  it("sin respuesta conserva el mismo pedido y no muestra código", () => {
    const estado = aplicar(...emitiendo, { tipo: "emision_sin_respuesta" });
    expect(estado).toMatchObject({ fase: "emitiendo", sinRespuesta: true, pedido: { clave: "clave-f" } });
  });

  it("mientras se emite, ni la inactividad ni cancelar descartan la solicitud", () => {
    const estado = aplicar(...emitiendo);
    expect(reducir(estado, { tipo: "inactividad" })).toBe(estado);
    expect(reducir(estado, { tipo: "cancelar" })).toBe(estado);
  });

  it("la confirmación muestra el ticket y empieza a imprimir", () => {
    const estado = aplicar(...emitiendo, { tipo: "emision_confirmada", ticket: TICKET });
    expect(estado).toEqual({ fase: "confirmado", ticket: TICKET, impresion: "imprimiendo" });
  });

  it.each([
    [true, "ok"],
    [false, "fallo"],
  ] as const)("impresión %s conserva el código confirmado", (ok, impresion) => {
    const estado = aplicar(
      ...emitiendo,
      { tipo: "emision_confirmada", ticket: TICKET },
      { tipo: "impresion_terminada", ok },
    );
    expect(estado).toEqual({ fase: "confirmado", ticket: TICKET, impresion });
  });

  it("reimprimir vuelve a imprimir el mismo ticket", () => {
    const estado = aplicar(
      ...emitiendo,
      { tipo: "emision_confirmada", ticket: TICKET },
      { tipo: "impresion_terminada", ok: false },
      { tipo: "reimprimir" },
    );
    expect(estado).toEqual({ fase: "confirmado", ticket: TICKET, impresion: "imprimiendo" });
  });

  it("errores de campos devuelven a la pantalla con el campo marcado", () => {
    const estado = aplicar(
      cargado,
      pulsar("lab"),
      pulsar("muestras"),
      escribir("12.345.678-5"),
      pulsar("general"),
      { tipo: "emision_rechazada", mensaje: "Hay datos inválidos.", campos: { rut: "Revise" } },
    );
    expect(estado).toMatchObject({ fase: "navegando", pila: ["inicio", "lab", "rut"], errores: { rut: "Revise" } });
  });

  it("un servicio no disponible se informa sin código", () => {
    const estado = aplicar(...emitiendo, {
      tipo: "emision_rechazada",
      mensaje: "El servicio no está disponible en este momento.",
    });
    expect(estado).toEqual({ fase: "rechazado", mensaje: "El servicio no está disponible en este momento." });
  });

  it("terminar vuelve a cargar el flujo para la próxima persona", () => {
    const estado = aplicar(...emitiendo, { tipo: "emision_confirmada", ticket: TICKET });
    expect(reducir(estado, { tipo: "terminar" })).toEqual({ fase: "cargando" });
  });
});

describe("carga", () => {
  it("sin flujo publicado lo informa", () => {
    expect(aplicar({ tipo: "flujo_no_disponible", mensaje: "Sin flujo" })).toEqual({
      fase: "sin_flujo",
      mensaje: "Sin flujo",
    });
  });
});
