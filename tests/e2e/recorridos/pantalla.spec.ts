/** CP-18 (PR-13): la pantalla avisa la desconexión y recupera la vista vigente al volver. */
import { emitirConRut, expect, test } from "./actores";

test("cp18: sin conexión avisa y al reconectar recupera llamados y próximos", async ({
  totem,
  pantalla,
  operador,
}) => {
  let cortada = false;
  const abiertos: { close: () => Promise<void> }[] = [];
  // Entre la pantalla y el servidor: permite cortar el WebSocket a voluntad.
  await pantalla.routeWebSocket(/\/ws\/pantalla\//, (ws) => {
    if (cortada) return void ws.close();
    ws.connectToServer();
    abiertos.push(ws);
  });
  await pantalla.goto("http://localhost:6174/pantalla/");
  const llamando = pantalla.getByRole("region", { name: "Llamando" });
  await expect(llamando).toContainText("Sin llamados en este momento.");
  await expect(pantalla.getByRole("status")).toHaveCount(0);

  cortada = true;
  for (const ws of abiertos.splice(0)) await ws.close();
  await expect(pantalla.getByRole("status")).toHaveText(
    "Sin conexión: la información puede estar desactualizada.",
  );

  await emitirConRut(totem);
  const v1 = await operador("operador1", "Ventanilla 1");
  await v1.getByRole("button", { name: "Abrir jornada" }).click();
  await v1.getByRole("button", { name: "Solicitar siguiente turno" }).click();
  await v1.getByRole("button", { name: "Llamar" }).click();
  await expect(llamando).toContainText("Sin llamados en este momento.");

  cortada = false;

  await expect(llamando.getByRole("listitem").first()).toHaveText("A001Ventanilla 1", {
    timeout: 20_000,
  });
  await expect(pantalla.getByRole("status")).toHaveCount(0);
});
