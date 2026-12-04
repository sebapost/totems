/**
 * SPA del operador (TD-22, TD-24): sesión, puesto, jornada, colas del puesto
 * y ciclo de atención del turno en curso. El servidor valida cada acción; si
 * algo cambió entretanto, se muestra el motivo y se recarga el panel.
 */
import { horaMinutos } from "@turnos/shared/hora";
import { type FormEvent, useCallback, useEffect, useState } from "react";
import type { ClienteVentanilla, Resultado } from "./api";
import type { ClienteSupervision } from "./apiSupervision";
import { accionesPara, ETIQUETA_ACCION, ETIQUETA_ESTADO, esperaTexto } from "./reglas";
import { Supervision } from "./Supervision";
import type { AccionTurno, Panel, Puesto, TurnoEnCurso, Usuario } from "./tipos";

type Vista =
  | { fase: "cargando" }
  | { fase: "login" }
  | { fase: "puestos"; usuario: Usuario; puestos: Puesto[] }
  | { fase: "atencion"; usuario: Usuario; panel: Panel }
  | { fase: "supervision"; usuario: Usuario };

interface Props {
  cliente: ClienteVentanilla;
  supervision: ClienteSupervision;
  intervaloMs?: number;
  ahora?: () => Date;
}

const SIN_TURNOS = "No hay turnos en espera para su puesto.";

export function App({
  cliente,
  supervision,
  intervaloMs = 5000,
  ahora = () => new Date(),
}: Props) {
  const [vista, setVista] = useState<Vista>({ fase: "cargando" });
  const [error, setError] = useState<string | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [momento, setMomento] = useState(ahora);

  /** Lleva al supervisor a la supervisión y al operador a su panel, o a elegir puesto. */
  const entrar = useCallback(
    async (usuario: Usuario) => {
      if (usuario.roles.includes("supervisor")) return setVista({ fase: "supervision", usuario });
      const panel = await cliente.panel();
      if (panel.ok) return setVista({ fase: "atencion", usuario, panel: panel.datos });
      if (panel.status !== 409) {
        setError(panel.mensaje);
        return setVista({ fase: "login" });
      }
      const puestos = await cliente.puestos();
      if (!puestos.ok) return setError(puestos.mensaje);
      setVista({ fase: "puestos", usuario, puestos: puestos.datos });
    },
    [cliente],
  );

  useEffect(() => {
    void cliente.yo().then((yo) => (yo.ok ? entrar(yo.datos) : setVista({ fase: "login" })));
  }, [cliente, entrar]);

  const usuario = vista.fase === "atencion" || vista.fase === "puestos" ? vista.usuario : null;
  const enAtencion = vista.fase === "atencion";

  /** Ejecuta una operación del panel y muestra su resultado; si falla, recarga el panel. */
  const operar = useCallback(
    async (operacion: () => Promise<Resultado<unknown>>, alTerminar?: (datos: unknown) => void) => {
      if (!usuario) return;
      setOcupado(true);
      setError(null);
      setAviso(null);
      const resultado = await operacion();
      if (resultado.ok) alTerminar?.(resultado.datos);
      else setError(resultado.mensaje);
      const panel = await cliente.panel();
      if (panel.ok) setVista({ fase: "atencion", usuario, panel: panel.datos });
      setOcupado(false);
    },
    [cliente, usuario],
  );

  useEffect(() => {
    if (!enAtencion || !usuario) return;
    const id = window.setInterval(() => {
      setMomento(ahora());
      void cliente.panel().then((panel) => {
        if (panel.ok) setVista((v) => (v.fase === "atencion" ? { ...v, panel: panel.datos } : v));
      });
    }, intervaloMs);
    return () => window.clearInterval(id);
  }, [enAtencion, usuario, cliente, intervaloMs, ahora]);

  /** El servidor cierra el puesto al salir; si hay un turno en curso se queda y explica por qué. */
  const salir = async () => {
    const resultado = await cliente.cerrarSesion();
    if (!resultado.ok) {
      setError(resultado.mensaje);
      return;
    }
    setError(null);
    setAviso(null);
    setVista({ fase: "login" });
  };

  return (
    <main className="ventanilla">
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {vista.fase === "cargando" && <p>Cargando…</p>}
      {vista.fase === "login" && (
        <Ingreso
          alIngresar={async (nombre, clave) => {
            setError(null);
            const resultado = await cliente.iniciarSesion(nombre, clave);
            if (resultado.ok) await entrar(resultado.datos);
            else setError(resultado.mensaje);
          }}
        />
      )}
      {vista.fase === "puestos" && (
        <EleccionDePuesto
          puestos={vista.puestos}
          alElegir={async (id) => {
            setError(null);
            const resultado = await cliente.elegirPuesto(id);
            if (resultado.ok) await entrar(vista.usuario);
            else setError(resultado.mensaje);
          }}
          alSalir={salir}
        />
      )}
      {vista.fase === "supervision" && (
        <Supervision cliente={supervision} usuario={vista.usuario} alSalir={salir} intervaloMs={intervaloMs} />
      )}
      {vista.fase === "atencion" && (
        <Atencion
          usuario={vista.usuario}
          panel={vista.panel}
          ahora={momento}
          ocupado={ocupado}
          aviso={aviso}
          alAbrirJornada={() => operar(cliente.abrirJornada)}
          alPedirSiguiente={() =>
            operar(cliente.siguiente, (datos) => {
              if ((datos as Panel).turno === null) setAviso(SIN_TURNOS);
            })
          }
          alActuar={(accion, turno) => operar(() => cliente.actuar(accion, turno))}
          alDevolver={(turno, motivo) => operar(() => cliente.devolver(turno, motivo))}
          alCambiarPausa={() => operar(vista.panel.puesto.pausado ? cliente.reanudar : cliente.pausar)}
          alCambiarPuesto={async () => {
            const resultado = await cliente.dejarPuesto();
            if (!resultado.ok) {
              setError(resultado.mensaje);
              return;
            }
            await entrar(vista.usuario);
          }}
          alSalir={salir}
        />
      )}
    </main>
  );
}

function Ingreso({ alIngresar }: { alIngresar: (usuario: string, clave: string) => Promise<void> }) {
  const [usuario, setUsuario] = useState("");
  const [clave, setClave] = useState("");
  const [enviando, setEnviando] = useState(false);
  const enviar = async (e: FormEvent) => {
    e.preventDefault();
    setEnviando(true);
    await alIngresar(usuario.trim(), clave);
    setEnviando(false);
  };
  return (
    <form className="tarjeta ingreso" onSubmit={enviar}>
      <h1>Ventanilla</h1>
      <label>
        Usuario
        <input value={usuario} onChange={(e) => setUsuario(e.target.value)} autoComplete="username" />
      </label>
      <label>
        Clave
        <input
          type="password"
          value={clave}
          onChange={(e) => setClave(e.target.value)}
          autoComplete="current-password"
        />
      </label>
      <button type="submit" disabled={enviando || !usuario.trim() || !clave}>
        Ingresar
      </button>
    </form>
  );
}

function EleccionDePuesto(props: {
  puestos: Puesto[];
  alElegir: (id: number) => Promise<void>;
  alSalir: () => Promise<void>;
}) {
  return (
    <section className="tarjeta" aria-labelledby="t-puestos">
      <h1 id="t-puestos">Elija su puesto</h1>
      {props.puestos.length === 0 && <p>No tiene puestos autorizados. Consulte al administrador.</p>}
      <div className="puestos">
        {props.puestos.map((p) => (
          <button key={p.id} type="button" onClick={() => void props.alElegir(p.id)}>
            <strong>{p.rotulo_publico}</strong>
            <span>{p.servicios.map((s) => s.nombre_publico).join(", ")}</span>
          </button>
        ))}
      </div>
      <button type="button" className="secundario" onClick={() => void props.alSalir()}>
        Cerrar sesión
      </button>
    </section>
  );
}

function Devolucion(props: {
  ocupado: boolean;
  alConfirmar: (motivo: string) => Promise<void>;
  alCancelar: () => void;
}) {
  const [motivo, setMotivo] = useState("");
  return (
    <form
      className="devolucion"
      onSubmit={(e) => {
        e.preventDefault();
        void props.alConfirmar(motivo.trim());
      }}
    >
      <label>
        Motivo de la devolución
        <textarea value={motivo} maxLength={200} onChange={(e) => setMotivo(e.target.value)} />
      </label>
      <div className="acciones">
        <button type="submit" disabled={props.ocupado || !motivo.trim()}>
          Confirmar devolución
        </button>
        <button type="button" className="secundario" onClick={props.alCancelar}>
          Cancelar
        </button>
      </div>
    </form>
  );
}

function TurnoActual(props: {
  turno: TurnoEnCurso;
  ocupado: boolean;
  alActuar: (accion: AccionTurno, turno: number) => Promise<void>;
  alDevolver: (turno: number, motivo: string) => Promise<void>;
}) {
  const { turno } = props;
  const [devolviendo, setDevolviendo] = useState(false);
  return (
    <section className="tarjeta turno" aria-labelledby="t-turno">
      <h2 id="t-turno">Turno en curso</h2>
      <p className="codigo">
        {turno.codigo}
        {turno.preferencial && <span className="preferencial">Preferencial</span>}
      </p>
      <p>
        {turno.servicio} · emitido {horaMinutos(turno.emitido_en)}
        {turno.llamado_en && ` · llamado ${horaMinutos(turno.llamado_en)}`}
      </p>
      <p className="estado">{ETIQUETA_ESTADO[turno.estado]}</p>
      <div className="acciones">
        {accionesPara(turno.estado).map((accion) => (
          <button
            key={accion}
            type="button"
            className={accion === "ausente" ? "secundario" : undefined}
            disabled={props.ocupado}
            onClick={() => void props.alActuar(accion, turno.id)}
          >
            {ETIQUETA_ACCION[accion]}
          </button>
        ))}
        {!devolviendo && (
          <button
            type="button"
            className="secundario"
            disabled={props.ocupado}
            onClick={() => setDevolviendo(true)}
          >
            Devolver a la cola
          </button>
        )}
      </div>
      {devolviendo && (
        <Devolucion
          ocupado={props.ocupado}
          alConfirmar={(motivo) => props.alDevolver(turno.id, motivo)}
          alCancelar={() => setDevolviendo(false)}
        />
      )}
    </section>
  );
}

function Atencion(props: {
  usuario: Usuario;
  panel: Panel;
  ahora: Date;
  ocupado: boolean;
  aviso: string | null;
  alAbrirJornada: () => Promise<void>;
  alPedirSiguiente: () => Promise<void>;
  alActuar: (accion: AccionTurno, turno: number) => Promise<void>;
  alDevolver: (turno: number, motivo: string) => Promise<void>;
  alCambiarPausa: () => Promise<void>;
  alCambiarPuesto: () => Promise<void>;
  alSalir: () => Promise<void>;
}) {
  const { panel, ocupado } = props;
  return (
    <>
      <header className="cabecera">
        <strong>{panel.puesto.rotulo_publico}</strong>
        <span>{props.usuario.username}</span>
        <button type="button" className="secundario" disabled={ocupado} onClick={() => void props.alCambiarPausa()}>
          {panel.puesto.pausado ? "Reanudar puesto" : "Pausar puesto"}
        </button>
        <button type="button" className="secundario" disabled={ocupado} onClick={() => void props.alCambiarPuesto()}>
          Cambiar puesto
        </button>
        <button type="button" className="secundario" onClick={() => void props.alSalir()}>
          Cerrar sesión
        </button>
      </header>

      {panel.puesto.pausado && (
        <p className="pausa" role="status">
          Puesto en pausa: no recibe turnos nuevos.
        </p>
      )}

      {panel.jornada ? (
        <p className="jornada">Jornada abierta por {panel.jornada.abierta_por} a las {horaMinutos(panel.jornada.abierta_en)}</p>
      ) : (
        <div className="jornada cerrada" role="status">
          <span>No hay una jornada abierta.</span>
          {panel.puede_abrir_jornada && (
            <button type="button" disabled={ocupado} onClick={() => void props.alAbrirJornada()}>
              Abrir jornada
            </button>
          )}
        </div>
      )}

      <section className="tarjeta" aria-labelledby="t-colas">
        <h2 id="t-colas">Colas de su puesto</h2>
        <table className="colas">
          <thead>
            <tr>
              <th>Servicio</th>
              <th>En espera</th>
              <th>Espera mayor</th>
            </tr>
          </thead>
          <tbody>
            {panel.colas.map((c) => (
              <tr key={c.servicio}>
                <td>
                  {c.servicio} · {c.nombre}
                </td>
                <td>{c.pendientes}</td>
                <td>{esperaTexto(c.espera_desde, props.ahora)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      {panel.turno ? (
        <TurnoActual
          key={panel.turno.id}
          turno={panel.turno}
          ocupado={ocupado}
          alActuar={props.alActuar}
          alDevolver={props.alDevolver}
        />
      ) : (
        <section className="tarjeta turno">
          <button
            type="button"
            className="principal"
            disabled={ocupado || !panel.jornada || panel.puesto.pausado}
            onClick={() => void props.alPedirSiguiente()}
          >
            Solicitar siguiente turno
          </button>
          {props.aviso && <p role="status">{props.aviso}</p>}
        </section>
      )}
    </>
  );
}
