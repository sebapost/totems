/**
 * Validación del RUT en la SPA. Debe aceptar y rechazar exactamente lo mismo
 * que backend/pacientes/rut.py: ambos se prueban con tests/contratos/rut.json.
 */

export type ResultadoRut = { ok: true; rut: string } | { ok: false; error: string };

const FORMATO = /^0*(\d{1,8})-?([0-9K])$/;

export function digitoVerificador(cuerpo: number): string {
  const digitos = [...String(cuerpo)].reverse();
  const suma = digitos.reduce((total, d, i) => total + Number(d) * (2 + (i % 6)), 0);
  const resto = 11 - (suma % 11);
  return resto === 11 ? "0" : resto === 10 ? "K" : String(resto);
}

export function parsearRut(texto: string): ResultadoRut {
  const coincidencia = FORMATO.exec(texto.replace(/[.\s]/g, "").toUpperCase());
  if (!coincidencia) return { ok: false, error: "El RUT no tiene un formato válido." };
  const cuerpo = Number(coincidencia[1]);
  const dv = coincidencia[2];
  if (cuerpo === 0 || digitoVerificador(cuerpo) !== dv) {
    return { ok: false, error: "El dígito verificador no corresponde." };
  }
  return { ok: true, rut: `${cuerpo}-${dv}` };
}
