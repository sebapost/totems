/** Contrato y reglas de presentación de la vista del supervisor (TD-26 a TD-29, TD-32). */
import type { Jornada } from "./tipos";

export type EstadoPuesto = "cerrado" | "libre" | "atendiendo" | "pausado";
export type EstadoActivo = "pendiente" | "asignado" | "llamado" | "en_atencion";
export type Conexion = "en_linea" | "sin_comunicacion" | "nunca";

export interface ServicioSupervision {
  servicio: string;
  nombre: string;
  pendientes: number;
  espera_desde: string | null;
}

export interface ColaSupervision {
  id: number;
  nombre: string;
  servicios: ServicioSupervision[];
}

export interface PuestoSupervision {
  id: number;
  nombre: string;
  rotulo: string;
  estado: EstadoPuesto;
  servicios: string[];
  operador: string | null;
  turno: { id: number; codigo: string; estado: EstadoActivo } | null;
}

export interface TurnoActivo {
  id: number;
  codigo: string;
  servicio: string;
  estado: EstadoActivo;
  ventanilla: { id: number; nombre: string } | null;
  preferencial: boolean;
  emitido_en: string;
  llamado_en: string | null;
}

export interface Equipo {
  id: number;
  nombre: string;
  tipo: "totem" | "pantalla";
  activo: boolean;
  ultima_comunicacion: string | null;
  conexion: Conexion;
}

export interface VistaSupervision {
  generado_en: string;
  jornada: Jornada | null;
  colas: ColaSupervision[];
  puestos: PuestoSupervision[];
  turnos: TurnoActivo[];
  equipos: Equipo[];
}

export interface IndicadoresServicio {
  servicio: string;
  nombre: string;
  emitidos: number;
  atendidos: number;
  ausentes: number;
  cancelados: number;
  hasta_llamado_s: number | null;
  hasta_inicio_s: number | null;
  atencion_s: number | null;
}

export interface IndicadoresJornada {
  jornada: Jornada;
  servicios: IndicadoresServicio[];
}

export const ETIQUETA_PUESTO: Record<EstadoPuesto, string> = {
  cerrado: "Cerrado",
  libre: "Libre",
  atendiendo: "Atendiendo",
  pausado: "En pausa",
};

export const ETIQUETA_TURNO: Record<EstadoActivo, string> = {
  pendiente: "En espera",
  asignado: "Asignado",
  llamado: "Llamado",
  en_atencion: "En atención",
};

export const ETIQUETA_CONEXION: Record<Conexion, string> = {
  en_linea: "En línea",
  sin_comunicacion: "Sin comunicación",
  nunca: "Nunca se ha conectado",
};

/** Puestos que el servidor aceptaría como destino; él vuelve a validarlo al reasignar. */
export function destinosPara(turno: TurnoActivo, puestos: PuestoSupervision[]): PuestoSupervision[] {
  if (turno.estado !== "asignado" && turno.estado !== "llamado") return [];
  return puestos.filter(
    (p) => p.estado === "libre" && p.servicios.includes(turno.servicio) && p.id !== turno.ventanilla?.id,
  );
}

const MINUTOS = new Intl.NumberFormat("es-CL", { maximumFractionDigits: 1 });

export function duracion(segundos: number | null): string {
  return segundos === null ? "—" : `${MINUTOS.format(segundos / 60)} min`;
}
