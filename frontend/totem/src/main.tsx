import { StrictMode, useState } from "react";
import { createRoot } from "react-dom/client";
import { clienteTotem } from "./api";
import { App } from "./App";
import "./estilos.css";

const CLAVE_TOKEN = "turnos.totem.token";

function leerToken(): string | null {
  try {
    return localStorage.getItem(CLAVE_TOKEN);
  } catch {
    return null;
  }
}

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

/** Mantenimiento: se pega el token que entregó `registrar_dispositivo`. */
function Configuracion({ alGuardar }: { alGuardar: (token: string) => void }) {
  const [token, setToken] = useState("");
  return (
    <main className="totem">
      <form
        className="pantalla"
        onSubmit={(e) => {
          e.preventDefault();
          try {
            localStorage.setItem(CLAVE_TOKEN, token.trim());
          } catch {
            /* Sin almacenamiento: el token dura hasta recargar. */
          }
          alGuardar(token.trim());
        }}
      >
        <h1>Configurar tótem</h1>
        <label className="campo">
          <span>Token del equipo</span>
          <input value={token} onChange={(e) => setToken(e.target.value)} autoComplete="off" />
        </label>
        <button type="submit" className="opcion final" disabled={!token.trim()}>
          Guardar
        </button>
      </form>
    </main>
  );
}

function Raiz() {
  const [token, setToken] = useState(leerToken);
  if (!token) return <Configuracion alGuardar={setToken} />;
  return <App cliente={clienteTotem(token)} imprimir={imprimir} generarClave={() => crypto.randomUUID()} />;
}

const raiz = document.getElementById("raiz");
if (!raiz) throw new Error("Falta el elemento #raiz en index.html.");
createRoot(raiz).render(
  <StrictMode>
    <Raiz />
  </StrictMode>,
);
