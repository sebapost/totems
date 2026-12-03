/**
 * S4 entre aplicaciones: devolución (CP-13), política de destino fijo (CP-11) y
 * asignación automática. La configuración se hace en el admin, como en el hospital.
 */
import type { Browser, Page } from "@playwright/test";
import { API, CLAVE_DEMO } from "../ambiente";
import { emitirConRut, expect, test } from "./actores";

async function admin(browser: Browser): Promise<Page> {
  const pagina = await (await browser.newContext()).newPage();
  await pagina.goto(`http://${API}/admin/login/`);
  await pagina.locator("#id_username").fill("admin-demo");
  await pagina.locator("#id_password").fill(CLAVE_DEMO);
  await pagina.locator('input[type="submit"]').click();
  await expect(pagina.locator("#user-tools")).toBeVisible();
  return pagina;
}

async function editar(pagina: Page, listado: string, enlace: string, campos: Record<string, string>) {
  await pagina.goto(`http://${API}/admin/configuracion/${listado}/`);
  await pagina.getByRole("link", { name: enlace, exact: true }).click();
  for (const [campo, valor] of Object.entries(campos)) {
    await pagina.locator(`#id_${campo}`).selectOption(valor);
  }
  await pagina.locator('input[name="_save"]').click();
  await expect(pagina.locator(".messagelist .success")).toBeVisible();
}

test("cp13: el turno devuelto vuelve antes que uno emitido después", async ({
  totem,
  pantalla,
  operador,
}) => {
  await pantalla.goto("http://localhost:6174/pantalla/");
  const proximos = pantalla.getByRole("region", { name: "Próximos" });
  expect(await emitirConRut(totem)).toBe("A001");
  expect(await emitirConRut(totem, "11.111.111-1")).toBe("A002");

  const v1 = await operador("operador1", "Ventanilla 1");
  await v1.getByRole("button", { name: "Abrir jornada" }).click();
  await v1.getByRole("button", { name: "Solicitar siguiente turno" }).click();
  await v1.getByRole("button", { name: "Llamar" }).click();
  await expect(proximos.getByRole("listitem")).toHaveText(["A002"]);

  await v1.getByRole("button", { name: "Devolver a la cola" }).click();
  await v1.getByLabel("Motivo de la devolución").fill("Falta orden médica");
  await v1.getByRole("button", { name: "Confirmar devolución" }).click();

  await expect(proximos.getByRole("listitem")).toHaveText(["A001", "A002"]);
  await expect(pantalla.locator("body")).not.toContainText("Falta orden médica");
  await v1.getByRole("button", { name: "Solicitar siguiente turno" }).click();
  await expect(v1.getByRole("region", { name: "Turno en curso" })).toContainText("A001");
});

test("cp11: con V1 en pausa la política suspender avisa en el tótem y reanudar la restablece", async ({
  browser,
  totem,
  operador,
}) => {
  await editar(await admin(browser), "servicio", "A", {
    politica_destino: "suspender",
  });
  const v1 = await operador("operador1", "Ventanilla 1");
  await v1.getByRole("button", { name: "Pausar puesto" }).click();
  await expect(v1.getByText("Puesto en pausa: no recibe turnos nuevos.")).toBeVisible();

  await totem.getByRole("button", { name: "Laboratorio" }).click();
  await totem.getByRole("button", { name: "Toma de muestras" }).click();
  await totem.getByLabel("Ingrese su RUT").fill("12.345.678-5");
  await totem.getByRole("button", { name: "Toma de muestras en Ventanilla 1" }).click();
  await expect(totem.getByRole("alert")).toHaveText(
    "Ventanilla 1 no está atendiendo en este momento. Elija otra opción.",
  );
  await totem.getByRole("button", { name: "Volver al inicio" }).click();

  await v1.getByRole("button", { name: "Reanudar puesto" }).click();
  expect(await emitirConRut(totem, "12.345.678-5", "Toma de muestras en Ventanilla 1")).toBe("A001");
});

test("asignación automática: el turno emitido llega a la ventanilla sin pedirlo", async ({
  browser,
  totem,
  operador,
}) => {
  await editar(await admin(browser), "cola", "Laboratorio", { asignacion: "automatica" });
  const v1 = await operador("operador1", "Ventanilla 1");
  await v1.getByRole("button", { name: "Abrir jornada" }).click();

  expect(await emitirConRut(totem)).toBe("A001");

  // La ventanilla consulta su panel cada 5 s.
  await expect(v1.getByRole("region", { name: "Turno en curso" })).toContainText("A001", {
    timeout: 8_000,
  });
});
