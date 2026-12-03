/**
 * Criterio de salida de S3 y CP-15: del ticket al llamado visible en la sala,
 * con dos puestos, repetición, fin de atención e inasistencia.
 */
import { emitirConRut, expect, test } from "./actores";

test("cp15: emitir, asignar, llamar, repetir, finalizar y ausente en las tres SPA", async ({
  totem,
  pantalla,
  operador,
}) => {
  const sala = pantalla;
  await sala.goto("http://localhost:6174/pantalla/");
  // Marca para comprobar que la pantalla se actualiza sin recargar.
  await sala.evaluate(() => ((window as unknown as { sinRecargar: boolean }).sinRecargar = true));
  const llamando = sala.getByRole("region", { name: "Llamando" });
  const proximos = sala.getByRole("region", { name: "Próximos" });
  const historial = sala.getByRole("region", { name: "Últimos llamados" });

  expect(await emitirConRut(totem)).toBe("A001");
  expect(await emitirConRut(totem, "11.111.111-1")).toBe("A002");
  await expect(proximos).toContainText("A001");
  await expect(proximos).toContainText("A002");

  const v1 = await operador("operador1", "Ventanilla 1");
  await v1.getByRole("button", { name: "Abrir jornada" }).click();
  await v1.getByRole("button", { name: "Solicitar siguiente turno" }).click();
  await expect(v1.getByRole("region", { name: "Turno en curso" })).toContainText("A001");

  const v2 = await operador("operador2", "Ventanilla 2");
  await v2.getByRole("button", { name: "Solicitar siguiente turno" }).click();
  await expect(v2.getByRole("region", { name: "Turno en curso" })).toContainText("A002");
  // Asignado no es llamado: la sala aún no lo anuncia.
  await expect(llamando).toContainText("Sin llamados en este momento.");

  await v1.getByRole("button", { name: "Llamar" }).click();
  await expect(llamando.getByRole("listitem").first()).toHaveText("A001Ventanilla 1");
  await v2.getByRole("button", { name: "Llamar" }).click();
  await expect(llamando.getByRole("listitem")).toHaveText(["A002Ventanilla 2", "A001Ventanilla 1"]);
  await expect(llamando.getByRole("listitem").first()).toHaveClass(/reciente/);

  await v1.getByRole("button", { name: "Repetir llamado" }).click();
  await expect(llamando.getByRole("listitem")).toHaveText(["A001Ventanilla 1", "A002Ventanilla 2"]);

  await v1.getByRole("button", { name: "Iniciar atención" }).click();
  await v1.getByRole("button", { name: "Finalizar atención" }).click();
  await v2.getByRole("button", { name: "No se presentó" }).click();

  await expect(llamando).toContainText("Sin llamados en este momento.");
  await expect(historial.getByRole("row")).toHaveCount(2);
  await expect(historial).toContainText("A001");
  await expect(historial).toContainText("A002");
  await expect(proximos).toContainText("Sin turnos en espera.");
  await expect(v1.getByRole("button", { name: "Solicitar siguiente turno" })).toBeEnabled();
  await expect(sala.getByRole("status")).toHaveCount(0);
  expect(await sala.evaluate(() => (window as unknown as { sinRecargar?: boolean }).sinRecargar)).toBe(true);
  await expect(sala.locator("body")).not.toContainText("12.345.678");
});

test("cp10: dos puestos piden a la vez el único turno y solo uno lo recibe", async ({
  totem,
  operador,
}) => {
  await emitirConRut(totem);
  const v1 = await operador("operador1", "Ventanilla 1");
  await v1.getByRole("button", { name: "Abrir jornada" }).click();
  const v2 = await operador("operador2", "Ventanilla 2");

  await Promise.all([
    v1.getByRole("button", { name: "Solicitar siguiente turno" }).click(),
    v2.getByRole("button", { name: "Solicitar siguiente turno" }).click(),
  ]);

  const recibido = [v1, v2].map((p) => p.getByRole("region", { name: "Turno en curso" }));
  const sinTurno = [v1, v2].map((p) => p.getByText("No hay turnos en espera para su puesto."));
  await expect(async () => {
    const conTurno = await Promise.all(recibido.map((r) => r.count()));
    const avisados = await Promise.all(sinTurno.map((r) => r.count()));
    expect(conTurno.reduce((a, b) => a + b)).toBe(1);
    expect(avisados.reduce((a, b) => a + b)).toBe(1);
  }).toPass();
});
