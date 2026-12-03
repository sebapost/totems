/**
 * Latido de tótems y pantallas (TD-32): el equipo consulta su identidad cada
 * minuto y así el servidor registra su última comunicación para supervisión.
 */

export const LATIDO_MS = 60_000;

type Programar = (accion: () => void, ms: number) => () => void;

const cadaIntervalo: Programar = (accion, ms) => {
  const id = setInterval(accion, ms);
  return () => clearInterval(id);
};

/** Late de inmediato y luego cada minuto. Devuelve la función que lo detiene. */
export function iniciarLatido(
  token: string,
  fetchFn: typeof fetch = fetch,
  cada: Programar = cadaIntervalo,
): () => void {
  const latir = () => {
    fetchFn("/api/dispositivos/yo/", { headers: { Authorization: `Dispositivo ${token}` } }).catch(
      () => undefined, // Sin red: el servidor lo verá como falta de comunicación.
    );
  };
  latir();
  return cada(latir, LATIDO_MS);
}
