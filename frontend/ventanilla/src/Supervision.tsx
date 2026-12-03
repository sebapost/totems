/**
 * Vista del supervisor (TD-26 a TD-29, TD-32): jornada, colas, puestos, turnos
 * activos con reasignación y cancelación, equipos e indicadores por jornada.
 * El servidor valida cada operación con el estado vigente; si algo cambió, se
 * muestra el motivo y se recarga la vista.
 */
import { horaMinutos } from "@turnos/shared/hora";
import { useCallback, useEffect, useState } from "react";
import type { Resultado } from "./api";
import type { ClienteSupervision } from "./apiSupervision";
import { esperaTexto } from "./reglas";
import {
  destinosPara,
  duracion,
  ETIQUETA_CONEXION,
  ETIQUETA_PUESTO,
  ETIQUETA_TURNO,
  type IndicadoresJornada,
  type PuestoSupervision,
  type TurnoActivo,
  type VistaSupervision,
} from "./supervision";
import type { Jornada, Usuario } from "./tipos";

interface Props {
  cliente: ClienteSupervision;
  usuario: Usuario;
  alSalir: () => Promise<void>;
  intervaloMs?: number;
}

export function Supervision({ cliente, usuario, alSalir, intervaloMs = 5000 }: Props) {
  const [vista, setVista] = useState<VistaSupervision | null>(null);
  const [jornadas, setJornadas] = useState<Jornada[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);

  const recargar = useCallback(async () => {
    const [actual, recientes] = await Promise.all([cliente.vista(), cliente.jornadas()]);
    if (actual.ok) setVista(actual.datos);
    else setError(actual.mensaje);
    if (recientes.ok) setJornadas(recientes.datos);
  }, [cliente]);

  useEffect(() => {
    void recargar();
    const id = window.setInterval(() => {
      void cliente.vista().then((actual) => actual.ok && setVista(actual.datos));
    }, intervaloMs);
    return () => window.clearInterval(id);
  }, [cliente, recargar, intervaloMs]);

  /** Ejecuta la operación, muestra su error si lo hay y recarga la vista en ambos casos. */
  const operar = async (operacion: () => Promise<Resultado<unknown>>): Promise<boolean> => {
    setOcupado(true);
    setError(null);
    const resultado = await operacion();
    if (!resultado.ok) setError(resultado.mensaje);
    await recargar();
    setOcupado(false);
    return resultado.ok;
  };

  if (!vista) return error ? <p className="error" role="alert">{error}</p> : <p>Cargando…</p>;
  const ahora = new Date(vista.generado_en);
  const { jornada } = vista;

  return (
    <>
      <header className="cabecera">
        <strong>Supervisión</strong>
        <span>{usuario.username}</span>
        <button type="button" className="secundario" onClick={() => void alSalir()}>
          Cerrar sesión
        </button>
      </header>

      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}

      {jornada ? (
        <div className="jornada abierta">
          <span>
            Jornada abierta por {jornada.abierta_por} a las {horaMinutos(jornada.abierta_en)}
          </span>
          <button type="button" disabled={ocupado} onClick={() => void operar(() => cliente.cerrarJornada(jornada.id))}>
            Cerrar jornada
          </button>
        </div>
      ) : (
        <div className="jornada cerrada" role="status">
          <span>No hay una jornada abierta.</span>
          <button type="button" disabled={ocupado} onClick={() => void operar(cliente.abrirJornada)}>
            Abrir jornada
          </button>
        </div>
      )}

      <section className="tarjeta" aria-labelledby="t-colas">
        <h2 id="t-colas">Colas</h2>
        <table className="colas">
          <thead>
            <tr>
              <th>Cola</th>
              <th>Servicio</th>
              <th>En espera</th>
              <th>Espera mayor</th>
            </tr>
          </thead>
          <tbody>
            {vista.colas.flatMap((cola) =>
              cola.servicios.map((s) => (
                <tr key={`${cola.id}-${s.servicio}`}>
                  <td>{cola.nombre}</td>
                  <td>
                    {s.servicio} · {s.nombre}
                  </td>
                  <td>{s.pendientes}</td>
                  <td>{esperaTexto(s.espera_desde, ahora)}</td>
                </tr>
              )),
            )}
          </tbody>
        </table>
      </section>

      <section className="tarjeta" aria-labelledby="t-puestos">
        <h2 id="t-puestos">Puestos</h2>
        <table className="colas">
          <thead>
            <tr>
              <th>Puesto</th>
              <th>Estado</th>
              <th>Operador</th>
              <th>Turno</th>
            </tr>
          </thead>
          <tbody>
            {vista.puestos.map((p) => (
              <tr key={p.id}>
                <td>{p.rotulo}</td>
                <td>{ETIQUETA_PUESTO[p.estado]}</td>
                <td>{p.operador ?? "—"}</td>
                <td>{p.turno ? `${p.turno.codigo} · ${ETIQUETA_TURNO[p.turno.estado]}` : "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="tarjeta" aria-labelledby="t-turnos">
        <h2 id="t-turnos">Turnos activos</h2>
        {vista.turnos.length === 0 ? (
          <p>No hay turnos activos.</p>
        ) : (
          <ul className="activos">
            {vista.turnos.map((t) => (
              <FilaTurno
                key={t.id}
                turno={t}
                puestos={vista.puestos}
                ahora={ahora}
                ocupado={ocupado}
                alReasignar={(desde, hacia, motivo) => operar(() => cliente.reasignar(t.id, desde, hacia, motivo))}
                alCancelar={(motivo) => operar(() => cliente.cancelar(t.id, motivo))}
              />
            ))}
          </ul>
        )}
      </section>

      <section className="tarjeta" aria-labelledby="t-equipos">
        <h2 id="t-equipos">Equipos</h2>
        <table className="colas">
          <thead>
            <tr>
              <th>Equipo</th>
              <th>Conexión</th>
              <th>Última comunicación</th>
            </tr>
          </thead>
          <tbody>
            {vista.equipos.map((e) => (
              <tr key={e.id} className={e.conexion === "sin_comunicacion" ? "alerta" : undefined}>
                <td>
                  {e.nombre}
                  {!e.activo && " (revocado)"}
                </td>
                <td>{ETIQUETA_CONEXION[e.conexion]}</td>
                <td>{e.ultima_comunicacion ? horaMinutos(e.ultima_comunicacion) : "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <Indicadores cliente={cliente} jornadas={jornadas} />
    </>
  );
}

type Formulario = { tipo: "reasignar"; hacia: string } | { tipo: "cancelar" } | null;

function FilaTurno(props: {
  turno: TurnoActivo;
  puestos: PuestoSupervision[];
  ahora: Date;
  ocupado: boolean;
  alReasignar: (desde: number, hacia: number, motivo: string) => Promise<boolean>;
  alCancelar: (motivo: string) => Promise<boolean>;
}) {
  const { turno } = props;
  const [formulario, setFormulario] = useState<Formulario>(null);
  const [motivo, setMotivo] = useState("");
  const destinos = destinosPara(turno, props.puestos);
  const abrir = (nuevo: Formulario) => {
    setMotivo("");
    setFormulario(nuevo);
  };
  const confirmar = async () => {
    const listo =
      formulario?.tipo === "reasignar" && turno.ventanilla
        ? await props.alReasignar(turno.ventanilla.id, Number(formulario.hacia), motivo.trim())
        : await props.alCancelar(motivo.trim());
    if (listo) setFormulario(null);
  };
  const etiqueta = `Turno ${turno.codigo}`;

  return (
    <li aria-label={etiqueta}>
      <div className="fila">
        <strong>{turno.codigo}</strong>
        {turno.preferencial && <span className="preferencial">Preferencial</span>}
        <span>{ETIQUETA_TURNO[turno.estado]}</span>
        <span>{turno.ventanilla?.nombre ?? "En cola"}</span>
        <span>espera {esperaTexto(turno.emitido_en, props.ahora)}</span>
        {destinos.length > 0 && (
          <button type="button" className="secundario" disabled={props.ocupado} onClick={() => abrir({ tipo: "reasignar", hacia: String(destinos[0]?.id) })}>
            Reasignar
          </button>
        )}
        <button type="button" className="secundario" disabled={props.ocupado} onClick={() => abrir({ tipo: "cancelar" })}>
          Cancelar turno
        </button>
      </div>
      {formulario && (
        <form
          className="devolucion"
          onSubmit={(e) => {
            e.preventDefault();
            void confirmar();
          }}
        >
          {formulario.tipo === "reasignar" && (
            <label>
              Nuevo puesto
              <select value={formulario.hacia} onChange={(e) => setFormulario({ tipo: "reasignar", hacia: e.target.value })}>
                {destinos.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.rotulo}
                  </option>
                ))}
              </select>
            </label>
          )}
          <label>
            {formulario.tipo === "reasignar" ? "Motivo de la reasignación" : "Motivo de la cancelación"}
            <textarea value={motivo} maxLength={200} onChange={(e) => setMotivo(e.target.value)} />
          </label>
          <div className="acciones">
            <button type="submit" disabled={props.ocupado || !motivo.trim()}>
              {formulario.tipo === "reasignar" ? "Confirmar reasignación" : "Confirmar cancelación"}
            </button>
            <button type="button" className="secundario" onClick={() => setFormulario(null)}>
              Volver
            </button>
          </div>
        </form>
      )}
    </li>
  );
}

function Indicadores({ cliente, jornadas }: { cliente: ClienteSupervision; jornadas: Jornada[] }) {
  const [elegida, setElegida] = useState<number | null>(null);
  const [datos, setDatos] = useState<IndicadoresJornada | null>(null);
  const id = elegida ?? jornadas[0]?.id ?? null;
  // Se recarga cuando cambia la jornada o la lista (por ejemplo, al cerrar una).
  const ultimoCambio = jornadas.map((j) => `${j.id}:${j.cerrada_en ?? ""}`).join(",");

  useEffect(() => {
    if (id === null) return;
    void cliente.indicadores(id).then((r) => r.ok && setDatos(r.datos));
  }, [cliente, id, ultimoCambio]);

  if (id === null) return null;
  return (
    <section className="tarjeta" aria-labelledby="t-indicadores">
      <h2 id="t-indicadores">Indicadores por jornada</h2>
      <label>
        Jornada{" "}
        <select value={id} onChange={(e) => setElegida(Number(e.target.value))}>
          {jornadas.map((j) => (
            <option key={j.id} value={j.id}>
              {j.dia} · {j.cerrada_en ? "cerrada" : "abierta"}
            </option>
          ))}
        </select>
      </label>
      {datos && (
        <table className="colas">
          <thead>
            <tr>
              <th>Servicio</th>
              <th>Emitidos</th>
              <th>Atendidos</th>
              <th>Ausentes</th>
              <th>Cancelados</th>
              <th>Hasta el llamado</th>
              <th>Del llamado al inicio</th>
              <th>Atención</th>
            </tr>
          </thead>
          <tbody>
            {datos.servicios.map((s) => (
              <tr key={s.servicio}>
                <td>
                  {s.servicio} · {s.nombre}
                </td>
                <td>{s.emitidos}</td>
                <td>{s.atendidos}</td>
                <td>{s.ausentes}</td>
                <td>{s.cancelados}</td>
                <td>{duracion(s.hasta_llamado_s)}</td>
                <td>{duracion(s.hasta_inicio_s)}</td>
                <td>{duracion(s.atencion_s)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
