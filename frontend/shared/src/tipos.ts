/** Contrato de la API del tótem (ver /api/docs/ del servidor). */

export interface Campo {
  id: string;
  tipo: "rut";
  etiqueta: string;
  obligatorio?: boolean;
}

export interface Boton {
  id: string;
  texto: string;
  ir_a?: string;
  emitir?: { servicio: string; ventanilla?: string | null; preferencial?: boolean };
}

export interface Pantalla {
  id: string;
  titulo: string;
  campos?: Campo[];
  botones: Boton[];
}

export interface Definicion {
  inicio: string;
  inactividad_segundos?: number;
  pantallas: Pantalla[];
}

export interface VersionFlujo {
  version: number;
  flujo: string;
  numero: number;
  definicion: Definicion;
}

export interface Ticket {
  codigo: string;
  servicio: string;
  emitido_en: string;
  ventanilla: string | null;
}

export interface PedidoEmision {
  clave: string;
  version: number;
  ruta: string[];
  datos: Record<string, string>;
}

/** Contrato de la pantalla de sala: solo datos públicos. */
export interface LlamadoSala {
  codigo: string;
  destino: string;
  llamado_en: string;
}

export interface ProximosCola {
  cola: string;
  codigos: string[];
}

export interface EstadoSala {
  llamados: LlamadoSala[];
  proximos: ProximosCola[];
  historial: LlamadoSala[];
  generado_en: string;
}
