/**
 * Token de un tótem o pantalla. Se guarda en el navegador del equipo al
 * configurarlo y viaja como `Authorization: Dispositivo <token>`.
 */

export function leerToken(clave: string): string | null {
  try {
    return localStorage.getItem(clave);
  } catch {
    return null;
  }
}

export function guardarToken(clave: string, token: string): void {
  try {
    localStorage.setItem(clave, token);
  } catch {
    /* Sin almacenamiento: el token dura hasta recargar. */
  }
}

export function olvidarToken(clave: string): void {
  try {
    localStorage.removeItem(clave);
  } catch {
    /* Nada que olvidar. */
  }
}

/** Lee el cuerpo JSON de una respuesta; si no es JSON, un objeto vacío. */
export async function cuerpo(respuesta: Response): Promise<Record<string, unknown>> {
  try {
    return (await respuesta.json()) as Record<string, unknown>;
  } catch {
    return {};
  }
}

export function texto(valor: unknown, porOmision: string): string {
  return typeof valor === "string" ? valor : porOmision;
}
