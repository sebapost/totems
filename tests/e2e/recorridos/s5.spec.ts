/**
 * S5 entre aplicaciones: reasignación por el supervisor (CP-16) y cierre de la
 * jornada con resolución de turnos activos e indicadores (CP-17).
 * Los tiempos exactos de CP-17 (4, 1 y 5 minutos) se prueban con reloj
 * controlado en backend/atencion/tests/test_indicadores.py.
 */
import type { Page } from "@playwright/test";
import { emitirConRut, expect, test } from "./actores";

const turno = (pagina: Page, codigo: string) => pagina.getByRole("listitem", { name: `Turno ${codigo}` });

async function atenderHastaLlamar(ventanilla: Page) {
  await ventanilla.getByRole("button", { name: "Solicitar siguiente turno" }).click();
  await ventanilla.getByRole("button", { name: "Llamar" }).click();
  await expect(ventanilla.getByRole("region", { name: "Turno en curso" })).toContainText("Llamado");
}

test("cp16: el supervisor reasigna de V1 a V2 y una acción sobre un turno cambiado se rechaza", async ({
  totem,
  pantalla,
  operador,
  supervisor,
}) => {
  await pantalla.goto("http://localhost:6174/pantalla/");
  expect(await emitirConRut(totem)).toBe("A001");
  expect(await emitirConRut(totem, "11.111.111-1")).toBe("A002");
  const v1 = await operador("operador1", "Ventanilla 1");
  await v1.getByRole("button", { name: "Abrir jornada" }).click();
  await atenderHastaLlamar(v1);
  const v2 = await operador("operador2", "Ventanilla 2");
  await expect(pantalla.getByRole("region", { name: "Llamados" })).toContainText("A001");

  await supervisor.reload();
  await turno(supervisor, "A001").getByRole("button", { name: "Reasignar" }).click();
  const destino = turno(supervisor, "A001").getByLabel("Nuevo puesto");
  // V3 no atiende Toma de muestras: no se ofrece.
  await expect(destino.getByRole("option")).toHaveText(["Ventanilla 2"]);
  await turno(supervisor, "A001").getByLabel("Motivo de la reasignación").fill("V1 sin sistema");
  await turno(supervisor, "A001").getByRole("button", { name: "Confirmar reasignación" }).click();

  await expect(turno(supervisor, "A001")).toContainText("V2");
  await expect(v2.getByRole("region", { name: "Turno en curso" })).toContainText("A001", { timeout: 8_000 });
  // El llamado a V1 ya no vale: la pantalla lo retira hasta que V2 lo llame.
  await expect(pantalla.getByRole("region", { name: "Llamados" })).not.toContainText("A001");

  // Reasignación abierta mientras el operador termina el turno en otra sesión.
  await atenderHastaLlamar(v1);
  await expect(v1.getByRole("region", { name: "Turno en curso" })).toContainText("A002");
  await v2.getByRole("button", { name: "Llamar" }).click();
  await v2.getByRole("button", { name: "Iniciar atención" }).click();
  await v2.getByRole("button", { name: "Finalizar atención" }).click();
  await supervisor.reload();
  await turno(supervisor, "A002").getByRole("button", { name: "Reasignar" }).click();
  await turno(supervisor, "A002").getByLabel("Motivo de la reasignación").fill("V1 sin sistema");
  await v1.getByRole("button", { name: "No se presentó" }).click();
  await turno(supervisor, "A002").getByRole("button", { name: "Confirmar reasignación" }).click();

  await expect(supervisor.getByRole("alert")).toHaveText("El turno cambió de estado o de puesto. Actualice la vista.");
  await expect(turno(supervisor, "A002")).toHaveCount(0);
});

test("cp17: el cierre se bloquea con turnos activos, se resuelven y se consultan los resultados", async ({
  totem,
  operador,
  supervisor,
}) => {
  expect(await emitirConRut(totem)).toBe("A001");
  expect(await emitirConRut(totem, "11.111.111-1")).toBe("A002");
  const v1 = await operador("operador1", "Ventanilla 1");
  await v1.getByRole("button", { name: "Abrir jornada" }).click();
  await atenderHastaLlamar(v1);
  await v1.getByRole("button", { name: "Iniciar atención" }).click();

  await supervisor.reload();
  await supervisor.getByRole("button", { name: "Cerrar jornada" }).click();
  await expect(supervisor.getByRole("alert")).toHaveText("Resuelva los turnos activos antes de cerrar la jornada.");

  await turno(supervisor, "A002").getByRole("button", { name: "Cancelar turno" }).click();
  await turno(supervisor, "A002").getByLabel("Motivo de la cancelación").fill("Paciente se retiró");
  await turno(supervisor, "A002").getByRole("button", { name: "Confirmar cancelación" }).click();
  await expect(turno(supervisor, "A002")).toHaveCount(0);
  await v1.getByRole("button", { name: "Finalizar atención" }).click();
  await expect(v1.getByRole("button", { name: "Solicitar siguiente turno" })).toBeVisible();

  await supervisor.getByRole("button", { name: "Cerrar jornada" }).click();

  await expect(supervisor.getByText("No hay una jornada abierta.")).toBeVisible();
  const indicadores = supervisor.getByRole("region", { name: "Indicadores por jornada" });
  await expect(indicadores.getByRole("combobox")).toContainText("cerrada");
  await expect(indicadores.getByRole("row", { name: /^A · Toma de muestras 2 1 0 1 / })).toBeVisible();
  await expect(v1.getByText("No hay una jornada abierta.")).toBeVisible({ timeout: 8_000 });
});
