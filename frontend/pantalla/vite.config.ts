import react from "@vitejs/plugin-react";
import { loadEnv } from "vite";
import { defineConfig } from "vitest/config";

export default defineConfig(({ mode }) => {
  // Django al que se redirige /api (y /ws); las pruebas e2e usan otro servidor.
  const API = loadEnv(mode, ".", "TURNOS_").TURNOS_API ?? "127.0.0.1:8000";
  return {
    plugins: [react()],
    base: "/pantalla/",
    server: {
      proxy: {
        "/api": `http://${API}`,
        "/ws": { target: `ws://${API}`, ws: true },
      },
    },
    test: { environment: "jsdom", setupFiles: ["./src/preparar-pruebas.ts"] },
  };
});
