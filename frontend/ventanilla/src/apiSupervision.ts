/** Cliente de la API del supervisor. Las operaciones responden la vista actualizada. */
import { crearPedir, type Resultado } from "./api";
import type { IndicadoresJornada, VistaSupervision } from "./supervision";
import type { Jornada } from "./tipos";

export interface ClienteSupervision {
  vista(): Promise<Resultado<VistaSupervision>>;
  jornadas(): Promise<Resultado<Jornada[]>>;
  indicadores(jornada: number): Promise<Resultado<IndicadoresJornada>>;
  abrirJornada(): Promise<Resultado<Jornada>>;
  cerrarJornada(jornada: number): Promise<Resultado<Jornada>>;
  reasignar(turno: number, desde: number, hacia: number, motivo: string): Promise<Resultado<VistaSupervision>>;
  cancelar(turno: number, motivo: string): Promise<Resultado<VistaSupervision>>;
}

export function clienteSupervision(
  fetchFn: typeof fetch = fetch,
  cookies: () => string = () => document.cookie,
): ClienteSupervision {
  const pedir = crearPedir(fetchFn, cookies);
  return {
    vista: () => pedir("GET", "/api/supervision/"),
    jornadas: () => pedir("GET", "/api/jornadas/"),
    indicadores: (jornada) => pedir("GET", `/api/jornada/${jornada}/indicadores/`),
    abrirJornada: () => pedir("POST", "/api/jornada/"),
    cerrarJornada: (jornada) => pedir("POST", `/api/jornada/${jornada}/cierre/`),
    reasignar: (turno, desde, hacia, motivo) =>
      pedir("POST", `/api/supervision/turnos/${turno}/reasignacion/`, { desde, hacia, motivo }),
    cancelar: (turno, motivo) => pedir("POST", `/api/supervision/turnos/${turno}/cancelacion/`, { motivo }),
  };
}
