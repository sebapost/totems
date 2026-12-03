import { describe, expect, it, vi } from "vitest";
import { clienteSupervision } from "./apiSupervision";

function cliente() {
  const fetchFn = vi.fn<typeof fetch>(async () => new Response(JSON.stringify({}), { status: 200 }));
  return { fetchFn, api: clienteSupervision(fetchFn, () => "csrftoken=abc") };
}

type Api = ReturnType<typeof clienteSupervision>;

function llamada(fetchFn: ReturnType<typeof vi.fn<typeof fetch>>) {
  const [url, opciones] = fetchFn.mock.calls[0] ?? [];
  const { method, body } = opciones ?? {};
  return { url, method, body: body === undefined ? undefined : JSON.parse(String(body)) };
}

describe("clienteSupervision", () => {
  it.each([
    ["vista", (a: Api) => a.vista(), { url: "/api/supervision/", method: "GET", body: undefined }],
    ["jornadas", (a: Api) => a.jornadas(), { url: "/api/jornadas/", method: "GET", body: undefined }],
    ["indicadores", (a: Api) => a.indicadores(4), { url: "/api/jornada/4/indicadores/", method: "GET", body: undefined }],
    ["abrir", (a: Api) => a.abrirJornada(), { url: "/api/jornada/", method: "POST", body: undefined }],
    ["cerrar", (a: Api) => a.cerrarJornada(4), { url: "/api/jornada/4/cierre/", method: "POST", body: undefined }],
    [
      "reasignar",
      (a: Api) => a.reasignar(7, 1, 2, "V1 sin sistema"),
      { url: "/api/supervision/turnos/7/reasignacion/", method: "POST", body: { desde: 1, hacia: 2, motivo: "V1 sin sistema" } },
    ],
    [
      "cancelar",
      (a: Api) => a.cancelar(7, "Se retiró"),
      { url: "/api/supervision/turnos/7/cancelacion/", method: "POST", body: { motivo: "Se retiró" } },
    ],
  ])("%s", async (_nombre, operar, esperado) => {
    const { fetchFn, api } = cliente();
    expect((await operar(api)).ok).toBe(true);
    expect(llamada(fetchFn)).toEqual(esperado);
  });
});
