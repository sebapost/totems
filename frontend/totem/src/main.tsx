import { StrictMode, useState } from "react";
import { createRoot } from "react-dom/client";
import { ConfiguracionEquipo } from "@turnos/shared/ConfiguracionEquipo";
import { leerToken } from "@turnos/shared/equipo";
import { clienteTotem } from "./api";
import { App } from "./App";
import "./estilos.css";

const CLAVE_TOKEN = "turnos.totem.token";

/**
 * Envía la página a la impresora. En el quiosco (Chrome/Edge con --kiosk-printing)
 * no hay diálogo. El navegador no informa falta de papel: solo se detecta un error
 * al invocar la impresión.
 */
function imprimir(): boolean {
  try {
    window.print();
    return true;
  } catch {
    return false;
  }
}

function Raiz() {
  const [token, setToken] = useState(() => leerToken(CLAVE_TOKEN));
  if (!token)
    return (
      <main className="totem">
        <ConfiguracionEquipo titulo="Configurar tótem" claveToken={CLAVE_TOKEN} alGuardar={setToken} />
      </main>
    );
  return <App cliente={clienteTotem(token)} imprimir={imprimir} generarClave={() => crypto.randomUUID()} />;
}

const raiz = document.getElementById("raiz");
if (!raiz) throw new Error("Falta el elemento #raiz en index.html.");
createRoot(raiz).render(
  <StrictMode>
    <Raiz />
  </StrictMode>,
);
