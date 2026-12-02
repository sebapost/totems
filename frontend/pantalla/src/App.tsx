/** Vista pública de la sala (sección 5.2): llamados vigentes, próximos e historial. */
import { horaMinutos } from "@turnos/shared/hora";
import type { LlamadoSala } from "@turnos/shared/tipos";
import type { EstadoPantalla } from "./conexion";

const AVISO: Record<EstadoPantalla["conexion"], string | null> = {
  conectando: "Conectando con el servidor…",
  en_vivo: null,
  desactualizada: "Sin conexión: la información puede estar desactualizada.",
};

function Llamados({ llamados }: { llamados: LlamadoSala[] }) {
  if (llamados.length === 0) return <p className="vacio">Sin llamados en este momento.</p>;
  return (
    <ol className="llamados">
      {llamados.map((l, i) => (
        // La clave incluye la hora: un llamado repetido se vuelve a destacar.
        <li key={`${l.codigo}-${l.llamado_en}`} className={i === 0 ? "llamado reciente" : "llamado"}>
          <span className="codigo">{l.codigo}</span>
          <span className="destino">{l.destino}</span>
        </li>
      ))}
    </ol>
  );
}

export function App({ estado }: { estado: EstadoPantalla }) {
  const { vista, conexion, mensaje } = estado;
  const aviso = AVISO[conexion];
  return (
    <main className="sala" data-conexion={conexion}>
      {aviso && (
        <p className="estado-conexion" role="status">
          {aviso}
          {mensaje && conexion === "desactualizada" ? ` ${mensaje}` : ""}
        </p>
      )}
      {vista && (
        <div className="paneles">
          <section className="panel principal" aria-labelledby="t-llamados">
            <h2 id="t-llamados">Llamando</h2>
            <Llamados llamados={vista.llamados} />
          </section>
          <section className="panel" aria-labelledby="t-proximos">
            <h2 id="t-proximos">Próximos</h2>
            {vista.proximos.map((p) => (
              <div key={p.cola} className="cola">
                <h3>{p.cola}</h3>
                {p.codigos.length > 0 ? (
                  <ul className="codigos">
                    {p.codigos.map((c) => (
                      <li key={c}>{c}</li>
                    ))}
                  </ul>
                ) : (
                  <p className="vacio">Sin turnos en espera.</p>
                )}
              </div>
            ))}
          </section>
          <section className="panel" aria-labelledby="t-historial">
            <h2 id="t-historial">Últimos llamados</h2>
            <table className="historial">
              <tbody>
                {vista.historial.map((l) => (
                  <tr key={`${l.codigo}-${l.llamado_en}`}>
                    <td className="codigo-chico">{l.codigo}</td>
                    <td>{l.destino}</td>
                    <td className="hora">{horaMinutos(l.llamado_en)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        </div>
      )}
      {!vista && mensaje && <p className="vacio">{mensaje}</p>}
    </main>
  );
}
