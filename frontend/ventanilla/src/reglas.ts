/** Reglas de presentación de la ventanilla. Las valida el servidor; aquí solo guían al operador. */
import type { AccionTurno, EstadoTurno } from "./tipos";

const ACCIONES: Record<EstadoTurno, AccionTurno[]> = {
  asignado: ["llamar"],
  llamado: ["repetir", "iniciar", "ausente"],
  en_atencion: ["finalizar"],
};

export function accionesPara(estado: EstadoTurno): AccionTurno[] {
  return ACCIONES[estado];
}

export const ETIQUETA_ACCION: Record<AccionTurno, string> = {
  llamar: "Llamar",
  repetir: "Repetir llamado",
  iniciar: "Iniciar atención",
  finalizar: "Finalizar atención",
  ausente: "No se presentó",
};

export const ETIQUETA_ESTADO: Record<EstadoTurno, string> = {
  asignado: "Asignado, sin llamar",
  llamado: "Llamado",
  en_atencion: "En atención",
};

/** Tiempo de espera del turno más antiguo, en minutos o en horas y minutos. */
export function esperaTexto(desde: string | null, ahora: Date): string {
  if (desde === null) return "—";
  const minutos = Math.max(0, Math.floor((ahora.getTime() - new Date(desde).getTime()) / 60_000));
  if (minutos < 60) return `${minutos} min`;
  return `${Math.floor(minutos / 60)} h ${String(minutos % 60).padStart(2, "0")} min`;
}
