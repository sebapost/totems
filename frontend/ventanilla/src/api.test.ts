import { describe, expect, it, vi } from "vitest";
import { clienteVentanilla, leerCookie, SIN_RED } from "./api";

function respuesta(status: number, cuerpo?: unknown): Response {
  return new Response(cuerpo === undefined ? null : JSON.stringify(cuerpo), { status });
}

function cliente(...respuestas: Response[]) {
  const fetchFn = vi.fn<typeof fetch>();
  for (const r of respuestas) fetchFn.mockResolvedValueOnce(r);
  return { fetchFn, api: clienteVentanilla(fetchFn, () => "otra=1; csrftoken=abc%3D; x=2") };
}

function pedido(fetchFn: ReturnType<typeof vi.fn<typeof fetch>>, n = 0) {
  const [url, opciones] = fetchFn.mock.calls[n] ?? [];
  return { url, opciones: opciones as RequestInit & { headers: Record<string, string> } };
}

describe("leerCookie", () => {
  it("encuentra la cookie y decodifica su valor", () => {
    expect(leerCookie("csrftoken", "a=1; csrftoken=x%3Dy=z")).toBe("x=y=z");
    expect(leerCookie("csrftoken", "a=1")).toBeNull();
    expect(leerCookie("csrftoken", "")).toBeNull();
  });
});

describe("clienteVentanilla", () => {
  it("una consulta usa la sesión y no envía CSRF ni cuerpo", async () => {
    const { fetchFn, api } = cliente(respuesta(200, { username: "op1", roles: [] }));
    expect(await api.yo()).toEqual({ ok: true, datos: { username: "op1", roles: [] } });
    expect(pedido(fetchFn)).toEqual({
      url: "/api/auth/yo/",
      opciones: { method: "GET", headers: {}, credentials: "same-origin" },
    });
  });

  it("una acción envía CSRF y JSON", async () => {
    const { fetchFn, api } = cliente(respuesta(200, { turno: null }));
    await api.actuar("llamar", 7);
    expect(pedido(fetchFn)).toEqual({
      url: "/api/operador/atencion/llamar/",
      opciones: {
        method: "POST",
        headers: { "X-CSRFToken": "abc=", "Content-Type": "application/json" },
        credentials: "same-origin",
        body: JSON.stringify({ turno: 7 }),
      },
    });
  });

  it("sin cookie CSRF envía el encabezado vacío y el servidor decide", async () => {
    const fetchFn = vi.fn<typeof fetch>().mockResolvedValue(respuesta(200, {}));
    await clienteVentanilla(fetchFn, () => "").siguiente();
    expect(pedido(fetchFn).opciones.headers).toEqual({ "X-CSRFToken": "" });
  });

  it("iniciar sesión pide primero la cookie CSRF", async () => {
    const { fetchFn, api } = cliente(respuesta(204), respuesta(200, { username: "op1", roles: ["operador"] }));
    const resultado = await api.iniciarSesion("op1", "secreta");
    expect(resultado).toEqual({ ok: true, datos: { username: "op1", roles: ["operador"] } });
    expect(pedido(fetchFn, 0).url).toBe("/api/auth/csrf/");
    expect(pedido(fetchFn, 1).url).toBe("/api/auth/login/");
    expect(pedido(fetchFn, 1).opciones.body).toBe(JSON.stringify({ username: "op1", password: "secreta" }));
  });

  it("credenciales incorrectas dan un mensaje claro", async () => {
    const { api } = cliente(respuesta(204), respuesta(400, { non_field_errors: ["x"] }));
    expect(await api.iniciarSesion("op1", "mal")).toEqual({
      ok: false,
      status: 400,
      mensaje: "Usuario o clave incorrectos.",
    });
  });

  it("si no obtiene CSRF no intenta iniciar sesión", async () => {
    const { fetchFn, api } = cliente(respuesta(503));
    const resultado = await api.iniciarSesion("op1", "x");
    expect(resultado.ok).toBe(false);
    expect(fetchFn).toHaveBeenCalledTimes(1);
  });

  it("un error del servidor trae su motivo y su status", async () => {
    const { api } = cliente(respuesta(409, { detail: "No hay una jornada abierta." }));
    expect(await api.siguiente()).toEqual({ ok: false, status: 409, mensaje: "No hay una jornada abierta." });
  });

  it("un error sin motivo informa el status", async () => {
    const { api } = cliente(new Response("<html>", { status: 502 }));
    expect(await api.panel()).toEqual({
      ok: false,
      status: 502,
      mensaje: "El servidor respondió con error 502.",
    });
  });

  it("sin red lo informa con status 0", async () => {
    const fetchFn = vi.fn<typeof fetch>().mockRejectedValue(new TypeError("Failed to fetch"));
    expect(await clienteVentanilla(fetchFn, () => "").panel()).toEqual({
      ok: false,
      status: SIN_RED,
      mensaje: "Sin conexión con el servidor.",
    });
  });

  it.each([
    ["cerrarSesion", [], "POST", "/api/auth/logout/", undefined],
    ["puestos", [], "GET", "/api/operador/puestos/", undefined],
    ["elegirPuesto", [3], "PUT", "/api/operador/puesto/", { ventanilla: 3 }],
    ["dejarPuesto", [], "DELETE", "/api/operador/puesto/", undefined],
    ["abrirJornada", [], "POST", "/api/jornada/", undefined],
    ["siguiente", [], "POST", "/api/operador/atencion/siguiente/", undefined],
    ["pausar", [], "POST", "/api/operador/puesto/pausa/", undefined],
    ["reanudar", [], "DELETE", "/api/operador/puesto/pausa/", undefined],
    ["devolver", [4, "Sin orden"], "POST", "/api/operador/atencion/devolver/", { turno: 4, motivo: "Sin orden" }],
  ] as const)("%s llama a %s %s", async (metodo, args, verbo, url, datos) => {
    const { fetchFn, api } = cliente(respuesta(204));
    const llamar = api[metodo] as (...a: readonly unknown[]) => Promise<unknown>;
    expect(await llamar(...args)).toEqual({ ok: true, datos: null });
    expect(pedido(fetchFn).url).toBe(url);
    expect(pedido(fetchFn).opciones.method).toBe(verbo);
    expect(pedido(fetchFn).opciones.body).toBe(datos === undefined ? undefined : JSON.stringify(datos));
  });
});
