/** Contrato de la API del operador (ver /api/docs/ del servidor). */

export type EstadoTurno = "asignado" | "llamado" | "en_atencion";
export type AccionTurno = "llamar" | "repetir" | "iniciar" | "finalizar" | "ausente";

export interface Usuario {
  username: string;
  roles: string[];
}

export interface ServicioResumen {
  id: number;
  prefijo: string;
  nombre_publico: string;
}

export interface Puesto {
  id: number;
  nombre: string;
  rotulo_publico: string;
  servicios: ServicioResumen[];
  pausado: boolean;
  en_uso?: boolean;
}

export interface Jornada {
  id: number;
  dia: string;
  abierta_en: string;
  abierta_por: string;
  cerrada_en?: string | null;
}

export interface ColaDelPuesto {
  servicio: string;
  nombre: string;
  pendientes: number;
  espera_desde: string | null;
}

export interface TurnoEnCurso {
  id: number;
  codigo: string;
  servicio: string;
  estado: EstadoTurno;
  preferencial: boolean;
  emitido_en: string;
  llamado_en: string | null;
}

export interface Panel {
  puesto: Puesto;
  jornada: Jornada | null;
  colas: ColaDelPuesto[];
  turno: TurnoEnCurso | null;
  puede_abrir_jornada: boolean;
}
