import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { clienteVentanilla } from "./api";
import { clienteSupervision } from "./apiSupervision";
import { App } from "./App";
import "./estilos.css";

const raiz = document.getElementById("raiz");
if (!raiz) throw new Error("Falta el elemento #raiz en index.html.");
createRoot(raiz).render(
  <StrictMode>
    <App cliente={clienteVentanilla()} supervision={clienteSupervision()} />
  </StrictMode>,
);
