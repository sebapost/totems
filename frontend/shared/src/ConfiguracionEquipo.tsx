import { useState } from "react";
import { guardarToken } from "./equipo";

interface Props {
  titulo: string;
  claveToken: string;
  alGuardar: (token: string) => void;
}

/** Mantenimiento: se pega el token que entregó `registrar_dispositivo`. */
export function ConfiguracionEquipo({ titulo, claveToken, alGuardar }: Props) {
  const [token, setToken] = useState("");
  const limpio = token.trim();
  return (
    <form
      className="configuracion"
      onSubmit={(e) => {
        e.preventDefault();
        guardarToken(claveToken, limpio);
        alGuardar(limpio);
      }}
    >
      <h1>{titulo}</h1>
      <label className="campo">
        <span>Token del equipo</span>
        <input value={token} onChange={(e) => setToken(e.target.value)} autoComplete="off" />
      </label>
      <button type="submit" disabled={!limpio}>
        Guardar
      </button>
    </form>
  );
}
