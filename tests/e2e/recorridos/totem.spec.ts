/** CP-05 y CP-06 en el tótem real: navegación, RUT, emisión, impresión y limpieza. */
import { expect, impresiones, test } from "./actores";

test("cp05: el RUT inválido bloquea y el válido emite con su ticket", async ({ totem }) => {
  await totem.getByRole("button", { name: "Laboratorio" }).click();
  await totem.getByRole("button", { name: "Toma de muestras" }).click();
  await totem.getByLabel("Ingrese su RUT").fill("12.345.678-9");
  await totem.getByRole("button", { name: "Toma de muestras en Ventanilla 1" }).click();
  await expect(totem.getByRole("alert")).toHaveText("El dígito verificador no corresponde.");
  await expect(totem.getByRole("heading", { name: "Identificación" })).toBeVisible();

  await totem.getByLabel("Ingrese su RUT").fill("12.345.678-5");
  await totem.getByRole("button", { name: "Toma de muestras en Ventanilla 1" }).click();

  await expect(totem.locator("h1.codigo")).toHaveText("A001");
  await expect(totem.getByText("Diríjase a Ventanilla 1")).toBeVisible();
  await expect.poll(() => impresiones(totem)).toBe(1);
  await expect(totem.getByTestId("ticket-impreso")).not.toContainText("12.345.678");
});

test("cp06: reimprimir conserva el código y no emite otro turno", async ({ totem }) => {
  await totem.getByRole("button", { name: "Farmacia" }).click();
  await expect(totem.locator("h1.codigo")).toHaveText("B001");
  await expect.poll(() => impresiones(totem)).toBe(1);

  await totem.getByRole("button", { name: "Reimprimir" }).click();

  await expect.poll(() => impresiones(totem)).toBe(2);
  await expect(totem.locator("h1.codigo")).toHaveText("B001");
  await totem.getByRole("button", { name: "Terminar" }).click();
  await totem.getByRole("button", { name: "Farmacia" }).click();
  await expect(totem.locator("h1.codigo")).toHaveText("B002");
});

test("cp05: volver permite cambiar la selección y cancelar limpia los datos", async ({ totem }) => {
  await totem.getByRole("button", { name: "Laboratorio" }).click();
  await totem.getByRole("button", { name: "Volver" }).click();
  await expect(totem.getByRole("heading", { name: "¿Qué necesita?" })).toBeVisible();

  await totem.getByRole("button", { name: "Laboratorio" }).click();
  await totem.getByRole("button", { name: "Toma de muestras" }).click();
  await totem.getByLabel("Ingrese su RUT").fill("12.345.678-5");
  await totem.getByRole("button", { name: "Cancelar" }).click();
  await expect(totem.getByRole("heading", { name: "¿Qué necesita?" })).toBeVisible();

  await totem.getByRole("button", { name: "Laboratorio" }).click();
  await totem.getByRole("button", { name: "Toma de muestras" }).click();
  await expect(totem.getByLabel("Ingrese su RUT")).toHaveValue("");
});

test("cp05: la sesión vence por inactividad y vuelve al inicio", async ({ totem }) => {
  await totem.clock.install();
  await totem.reload();
  await totem.getByRole("button", { name: "Laboratorio" }).click();
  await totem.getByRole("button", { name: "Toma de muestras" }).click();
  await totem.getByLabel("Ingrese su RUT").fill("12.345.678-5");

  await totem.clock.fastForward(61_000);

  await expect(totem.getByRole("heading", { name: "¿Qué necesita?" })).toBeVisible();
});
