import { ConfiguracionEquipo } from "@turnos/shared/ConfiguracionEquipo";
import { leerToken } from "@turnos/shared/equipo";
import { iniciarLatido } from "@turnos/shared/latido";
import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { obtenerEstado, SUBPROTOCOLO, urlAvisos } from "./api";
import { App } from "./App";
import { conectar, type EstadoPantalla } from "./conexion";
import "./estilos.css";

const CLAVE_TOKEN = "turnos.pantalla.token";

function Sala({ token }: { token: string }) {
  const [estado, setEstado] = useState<EstadoPantalla>({
    vista: null,
    conexion: "conectando",
    mensaje: null,
  });
  useEffect(
    () =>
      conectar({
        obtenerEstado: () => obtenerEstado(token),
        abrirSocket: () => new WebSocket(urlAvisos(window.location), [SUBPROTOCOLO, token]),
        programar: (accion, ms) => {
          const id = window.setTimeout(accion, ms);
          return () => window.clearTimeout(id);
        },
        alCambiar: setEstado,
      }),
    [token],
  );
  useEffect(() => iniciarLatido(token), [token]);
  return <App estado={estado} />;
}

function Raiz() {
  const [token, setToken] = useState(() => leerToken(CLAVE_TOKEN));
  if (!token)
    return (
      <main className="sala">
        <ConfiguracionEquipo titulo="Configurar pantalla" claveToken={CLAVE_TOKEN} alGuardar={setToken} />
      </main>
    );
  return <Sala token={token} />;
}

const raiz = document.getElementById("raiz");
if (!raiz) throw new Error("Falta el elemento #raiz en index.html.");
createRoot(raiz).render(
  <StrictMode>
    <Raiz />
  </StrictMode>,
);
