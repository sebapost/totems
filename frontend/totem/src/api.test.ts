import { describe, expect, it, vi } from "vitest";
import { clienteTotem } from "./api";
import { FLUJO } from "./sesion.test";

const PEDIDO = { clave: "c", version: 7, ruta: ["farmacia"], datos: {} };

function respuesta(status: number, cuerpo: unknown) {
  return vi.fn().mockResolvedValue(new Response(JSON.stringify(cuerpo), { status }));
}

describe("cliente del tótem", () => {
  it("se identifica con el token del equipo", async () => {
    const fetchFn = respuesta(200, FLUJO);
    await clienteTotem("tok", fetchFn).obtenerFlujo();
    expect(fetchFn).toHaveBeenCalledWith("/api/totem/flujo/", {
      headers: { Authorization: "Dispositivo tok" },
    });
  });

  it("entrega el flujo vigente", async () => {
    expect(await clienteTotem("t", respuesta(200, FLUJO)).obtenerFlujo()).toEqual({ ok: true, flujo: FLUJO });
  });

  it("informa la falta de flujo y la falta de conexión", async () => {
    const sinFlujo = await clienteTotem("t", respuesta(404, { detail: "Sin flujo publicado." })).obtenerFlujo();
    expect(sinFlujo).toEqual({ ok: false, mensaje: "Sin flujo publicado." });
    const caido = await clienteTotem("t", vi.fn().mockRejectedValue(new TypeError("red"))).obtenerFlujo();
    expect(caido).toEqual({ ok: false, mensaje: "Sin conexión con el servidor." });
  });

  it("envía el pedido y entrega el ticket confirmado, nuevo o recuperado", async () => {
    const ticket = { codigo: "B001", servicio: "Farmacia", emitido_en: "x", ventanilla: null };
    for (const status of [200, 201]) {
      const fetchFn = respuesta(status, ticket);
      expect(await clienteTotem("t", fetchFn).emitir(PEDIDO)).toEqual({ tipo: "confirmado", ticket });
      expect(fetchFn).toHaveBeenCalledWith("/api/totem/emisiones/", {
        method: "POST",
        headers: { Authorization: "Dispositivo t", "Content-Type": "application/json" },
        body: JSON.stringify(PEDIDO),
      });
    }
  });

  it("sin red o con error del servidor no hay confirmación", async () => {
    const red = await clienteTotem("t", vi.fn().mockRejectedValue(new TypeError("red"))).emitir(PEDIDO);
    const caido = await clienteTotem("t", respuesta(502, {})).emitir(PEDIDO);
    expect([red, caido]).toEqual([{ tipo: "sin_respuesta" }, { tipo: "sin_respuesta" }]);
  });

  it("los rechazos traen el mensaje y, si hay, los campos", async () => {
    const campos = await clienteTotem("t", respuesta(400, { campos: { rut: "Mal" } })).emitir(PEDIDO);
    expect(campos).toEqual({ tipo: "rechazado", mensaje: "Revise los datos ingresados.", campos: { rut: "Mal" } });
    const servicio = await clienteTotem("t", respuesta(409, { detail: "No disponible." })).emitir(PEDIDO);
    expect(servicio).toEqual({ tipo: "rechazado", mensaje: "No disponible." });
    const ruta = await clienteTotem("t", respuesta(400, { ruta: "Ruta rota" })).emitir(PEDIDO);
    expect(ruta).toEqual({ tipo: "rechazado", mensaje: "Ruta rota" });
    const revocado = await clienteTotem("t", respuesta(403, { detail: "Revocado." })).emitir(PEDIDO);
    expect(revocado).toEqual({ tipo: "rechazado", mensaje: "Revocado." });
  });
});
