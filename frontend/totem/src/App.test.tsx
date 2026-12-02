import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Ticket } from "@turnos/shared/tipos";
import type { ClienteTotem, ResultadoEmision } from "./api";
import { App } from "./App";
import { FLUJO } from "./sesion.test";

const TICKET: Ticket = {
  codigo: "A001",
  servicio: "Toma de muestras",
  emitido_en: "2026-12-02T10:00:00-03:00",
  ventanilla: "Ventanilla 1",
};

function preparar(resultados: ResultadoEmision[] = [{ tipo: "confirmado", ticket: TICKET }]) {
  const cliente: ClienteTotem = {
    obtenerFlujo: vi.fn().mockResolvedValue({ ok: true, flujo: FLUJO }),
    emitir: vi.fn(),
  };
  for (const r of resultados) vi.mocked(cliente.emitir).mockResolvedValueOnce(r);
  const imprimir = vi.fn().mockReturnValue(true);
  let n = 0;
  render(<App cliente={cliente} imprimir={imprimir} generarClave={() => `clave-${++n}`} />);
  const usuario = userEvent.setup({ advanceTimers: (ms) => vi.advanceTimersByTime(ms) });
  return { cliente, imprimir, usuario };
}

const boton = (nombre: string) => screen.getByRole("button", { name: nombre });

beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }));
afterEach(() => vi.useRealTimers());

describe("CP-05: recorrido con categorías y RUT", () => {
  it("el RUT inválido bloquea, se corrige y se emite con el código visible", async () => {
    const { cliente, usuario } = preparar();
    await usuario.click(await screen.findByRole("button", { name: "Laboratorio" }));
    await usuario.click(boton("Toma de muestras"));
    await usuario.type(screen.getByLabelText(/Ingrese su RUT/), "12.345.678-4");
    await usuario.click(boton("Atención general"));
    expect(screen.getByRole("alert")).toHaveTextContent("El dígito verificador no corresponde.");
    expect(cliente.emitir).not.toHaveBeenCalled();

    await usuario.clear(screen.getByLabelText(/Ingrese su RUT/));
    await usuario.type(screen.getByLabelText(/Ingrese su RUT/), "12.345.678-5");
    await usuario.click(boton("Atención general"));

    expect(await screen.findByRole("heading", { name: "A001" })).toBeInTheDocument();
    expect(screen.getByText("Diríjase a Ventanilla 1")).toBeInTheDocument();
    expect(cliente.emitir).toHaveBeenCalledWith({
      clave: expect.stringMatching(/^clave-/),
      version: 7,
      ruta: ["lab", "muestras", "general"],
      datos: { rut: "12.345.678-5" },
    });
  });

  it("retroceder permite cambiar la selección", async () => {
    const { usuario } = preparar();
    await usuario.click(await screen.findByRole("button", { name: "Laboratorio" }));
    await usuario.click(boton("Volver"));
    expect(boton("Farmacia")).toBeInTheDocument();
  });

  it("cancelar limpia los datos y vuelve al inicio", async () => {
    const { cliente, usuario } = preparar();
    await usuario.click(await screen.findByRole("button", { name: "Laboratorio" }));
    await usuario.click(boton("Toma de muestras"));
    await usuario.type(screen.getByLabelText(/Ingrese su RUT/), "12.345.678-5");
    await usuario.click(boton("Cancelar"));
    await usuario.click(await screen.findByRole("button", { name: "Laboratorio" }));
    await usuario.click(boton("Toma de muestras"));
    expect(screen.getByLabelText(/Ingrese su RUT/)).toHaveValue("");
    expect(cliente.obtenerFlujo).toHaveBeenCalledTimes(2);
  });

  it("la inactividad limpia los datos y vuelve al inicio", async () => {
    const { cliente, usuario } = preparar();
    await usuario.click(await screen.findByRole("button", { name: "Laboratorio" }));
    await usuario.click(boton("Toma de muestras"));
    await usuario.type(screen.getByLabelText(/Ingrese su RUT/), "1234");
    await act(() => vi.advanceTimersByTimeAsync(30_000));
    expect(await screen.findByRole("button", { name: "Laboratorio" })).toBeInTheDocument();
    expect(cliente.obtenerFlujo).toHaveBeenCalledTimes(2);
  });

  it("un flujo de botones emite al pulsar el botón final", async () => {
    const { cliente, usuario } = preparar();
    await usuario.click(await screen.findByRole("button", { name: "Farmacia" }));
    expect(await screen.findByRole("heading", { name: "A001" })).toBeInTheDocument();
    expect(cliente.emitir).toHaveBeenCalledWith(expect.objectContaining({ ruta: ["farmacia"], datos: {} }));
  });
});

describe("CP-06/CP-07: confirmación, reintento e impresión", () => {
  it("sin respuesta informa la situación, no muestra código y reintenta con la misma clave", async () => {
    const { cliente, usuario } = preparar([{ tipo: "sin_respuesta" }, { tipo: "confirmado", ticket: TICKET }]);
    await usuario.click(await screen.findByRole("button", { name: "Farmacia" }));
    expect(await screen.findByText(/aún no confirma/)).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "A001" })).not.toBeInTheDocument();
    await act(() => vi.advanceTimersByTimeAsync(2_000));
    expect(await screen.findByRole("heading", { name: "A001" })).toBeInTheDocument();
    const claves = vi.mocked(cliente.emitir).mock.calls.map(([pedido]) => pedido.clave);
    expect(claves).toEqual(["clave-1", "clave-1"]);
  });

  it("imprime al confirmar y vuelve al inicio después de mostrar el ticket", async () => {
    const { imprimir, usuario } = preparar();
    await usuario.click(await screen.findByRole("button", { name: "Farmacia" }));
    await screen.findByRole("heading", { name: "A001" });
    expect(imprimir).toHaveBeenCalledTimes(1);
    await act(() => vi.advanceTimersByTimeAsync(15_000));
    expect(await screen.findByRole("button", { name: "Laboratorio" })).toBeInTheDocument();
  });

  it("si falla la impresión muestra el código confirmado, avisa y permite reimprimir", async () => {
    const { imprimir, usuario } = preparar();
    imprimir.mockReturnValueOnce(false);
    await usuario.click(await screen.findByRole("button", { name: "Farmacia" }));
    expect(await screen.findByRole("heading", { name: "A001" })).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent(/No se pudo imprimir/);
    await usuario.click(boton("Reimprimir"));
    expect(imprimir).toHaveBeenCalledTimes(2);
  });

  it("un servicio no disponible se informa sin código", async () => {
    const { usuario } = preparar([{ tipo: "rechazado", mensaje: "El servicio no está disponible en este momento." }]);
    await usuario.click(await screen.findByRole("button", { name: "Farmacia" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("El servicio no está disponible");
    expect(screen.queryByRole("heading", { name: /A0/ })).not.toBeInTheDocument();
  });
});

describe("el ticket no incluye datos del paciente", () => {
  it("muestra servicio, código y hora, pero no el RUT", async () => {
    const { usuario } = preparar();
    await usuario.click(await screen.findByRole("button", { name: "Laboratorio" }));
    await usuario.click(boton("Toma de muestras"));
    await usuario.type(screen.getByLabelText(/Ingrese su RUT/), "12.345.678-5");
    await usuario.click(boton("Atención general"));
    const ticket = await screen.findByTestId("ticket-impreso");
    expect(ticket).toHaveTextContent("Toma de muestras");
    expect(ticket).toHaveTextContent("A001");
    expect(ticket).toHaveTextContent("02-12-2026 10:00");
    expect(document.body.textContent).not.toMatch(/12\.?345\.?678/);
  });
});
