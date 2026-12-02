/**
 * El servidor entrega fechas ISO en la hora local del hospital (con su
 * desfase), así que basta leer el texto: no depende del reloj ni de la zona
 * horaria configurada en el equipo.
 */
export function horaMinutos(iso: string): string {
  return (iso.split("T")[1] ?? "").slice(0, 5);
}

export function fechaHora(iso: string): string {
  const [anio, mes, dia] = (iso.split("T")[0] ?? "").split("-");
  return `${dia}-${mes}-${anio} ${horaMinutos(iso)}`;
}
