import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { App } from "./App";
import type { EstadoPantalla } from "./conexion";

const vista = {
  llamados: [
    { codigo: "A003", destino: "Ventanilla 2", llamado_en: "2026-12-02T12:07:00Z" },
    { codigo: "A002", destino: "Ventanilla 1", llamado_en: "2026-12-02T12:06:00Z" },
  ],
  proximos: [
    { cola: "Laboratorio", codigos: ["A004", "A005"] },
    { cola: "Farmacia", codigos: [] },
  ],
  historial: [
    { codigo: "A003", destino: "Ventanilla 2", llamado_en: "2026-12-02T12:07:00Z" },
    { codigo: "A001", destino: "Ventanilla 1", llamado_en: "2026-12-02T12:04:00Z" },
  ],
  generado_en: "2026-12-02T12:08:00Z",
};

function pintar(estado: Partial<EstadoPantalla>) {
  return render(<App estado={{ vista, conexion: "en_vivo", mensaje: null, ...estado }} />);
}

describe("App de sala", () => {
  it("cp15: muestra cada llamado con su destino y destaca el más reciente", () => {
    pintar({});
    const llamados = within(screen.getByRole("region", { name: "Llamando" })).getAllByRole("listitem");
    expect(llamados.map((l) => l.textContent)).toEqual(["A003Ventanilla 2", "A002Ventanilla 1"]);
    expect(llamados[0]).toHaveClass("reciente");
    expect(llamados[1]).not.toHaveClass("reciente");
  });

  it("muestra los próximos por cola y avisa la cola vacía", () => {
    pintar({});
    const proximos = screen.getByRole("region", { name: "Próximos" });
    expect(within(proximos).getByText("A004")).toBeInTheDocument();
    expect(within(proximos).getByText("Sin turnos en espera.")).toBeInTheDocument();
  });

  it("muestra el historial con destino y hora", () => {
    pintar({});
    const filas = within(screen.getByRole("region", { name: "Últimos llamados" })).getAllByRole("row");
    expect(filas).toHaveLength(2);
    expect(filas[1]?.textContent).toBe("A001Ventanilla 112:04");
  });

  it("sin llamados lo dice", () => {
    pintar({ vista: { ...vista, llamados: [] } });
    expect(screen.getByText("Sin llamados en este momento.")).toBeInTheDocument();
  });

  it("en vivo no muestra aviso de conexión", () => {
    pintar({});
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });

  it("cp18: desconectada avisa que puede estar desactualizada, con el motivo", () => {
    pintar({ conexion: "desactualizada", mensaje: "Sin conexión con el servidor." });
    expect(screen.getByRole("status")).toHaveTextContent(
      "Sin conexión: la información puede estar desactualizada. Sin conexión con el servidor.",
    );
    expect(screen.getByText("A003", { selector: ".codigo" })).toBeInTheDocument();
  });

  it("mientras conecta lo informa sin vista", () => {
    pintar({ vista: null, conexion: "conectando" });
    expect(screen.getByRole("status")).toHaveTextContent("Conectando con el servidor…");
    expect(screen.queryByRole("region")).not.toBeInTheDocument();
  });

  it("si nunca obtuvo la vista muestra el motivo", () => {
    pintar({ vista: null, conexion: "desactualizada", mensaje: "Esta pantalla aún no tiene colas configuradas." });
    expect(screen.getAllByText(/aún no tiene colas configuradas/)).toHaveLength(2);
  });
});
