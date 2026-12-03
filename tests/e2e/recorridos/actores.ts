/**
 * Actores de los recorridos: tótem, pantalla y operadores, cada uno en su
 * propio contexto de navegador (cookies y almacenamiento separados), como en
 * equipos distintos. Cada prueba parte de la demo recién cargada.
 */
import { type Browser, type Page, test as base, expect } from "@playwright/test";
import { CLAVE_DEMO, prepararDatos, type Tokens, url } from "../ambiente";

async function paginaDeEquipo(browser: Browser, clave: string, token: string): Promise<Page> {
  const contexto = await browser.newContext();
  await contexto.addInitScript(
    ([c, t]) => {
      localStorage.setItem(c as string, t as string);
      // El quiosco imprime sin diálogo; aquí se cuentan las impresiones.
      const w = window as unknown as { impresiones: number };
      w.impresiones = 0;
      window.print = () => {
        w.impresiones++;
      };
    },
    [clave, token],
  );
  return contexto.newPage();
}

export async function impresiones(pagina: Page): Promise<number> {
  return pagina.evaluate(() => (window as unknown as { impresiones: number }).impresiones);
}

interface Actores {
  tokens: Tokens;
  totem: Page;
  pantalla: Page;
  operador: (usuario: string, puesto: string) => Promise<Page>;
  supervisor: Page;
}

export const test = base.extend<Actores>({
  tokens: async ({}, usar) => {
    await usar(prepararDatos());
  },
  totem: async ({ browser, tokens }, usar) => {
    const pagina = await paginaDeEquipo(browser, "turnos.totem.token", tokens.totem);
    await pagina.goto(url("totem"));
    await usar(pagina);
    await pagina.context().close();
  },
  pantalla: async ({ browser, tokens }, usar) => {
    const pagina = await paginaDeEquipo(browser, "turnos.pantalla.token", tokens.pantalla);
    await usar(pagina);
    await pagina.context().close();
  },
  operador: async ({ browser, tokens: _ }, usar) => {
    const abiertas: Page[] = [];
    await usar(async (usuario, puesto) => {
      const pagina = await (await browser.newContext()).newPage();
      abiertas.push(pagina);
      await pagina.goto(url("ventanilla"));
      await pagina.getByLabel("Usuario").fill(usuario);
      await pagina.getByLabel("Clave").fill(CLAVE_DEMO);
      await pagina.getByRole("button", { name: "Ingresar" }).click();
      await pagina.getByRole("button", { name: new RegExp(`^${puesto}`) }).click();
      await expect(pagina.getByRole("heading", { name: "Colas de su puesto" })).toBeVisible();
      return pagina;
    });
    for (const pagina of abiertas) await pagina.context().close();
  },
  supervisor: async ({ browser, tokens: _ }, usar) => {
    const pagina = await (await browser.newContext()).newPage();
    await pagina.goto(url("ventanilla"));
    await pagina.getByLabel("Usuario").fill("supervisor1");
    await pagina.getByLabel("Clave").fill(CLAVE_DEMO);
    await pagina.getByRole("button", { name: "Ingresar" }).click();
    await expect(pagina.getByRole("heading", { name: "Turnos activos" })).toBeVisible();
    await usar(pagina);
    await pagina.context().close();
  },
});

export { expect };

/** Emite en el tótem por Laboratorio → Toma de muestras con RUT y devuelve el código. */
export async function emitirConRut(totem: Page, rut = "12.345.678-5", boton = "Toma de muestras"): Promise<string> {
  await totem.getByRole("button", { name: "Laboratorio" }).click();
  await totem.getByRole("button", { name: "Toma de muestras" }).click();
  await totem.getByLabel("Ingrese su RUT").fill(rut);
  await totem.getByRole("button", { name: boton, exact: true }).click();
  const codigo = totem.locator("h1.codigo");
  await expect(codigo).toHaveText(/^[A-Z]{1,3}\d{3}$/);
  const texto = (await codigo.textContent()) ?? "";
  await totem.getByRole("button", { name: "Terminar" }).click();
  await expect(totem.getByRole("heading", { name: "¿Qué necesita?" })).toBeVisible();
  return texto;
}
