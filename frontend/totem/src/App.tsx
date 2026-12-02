import { useEffect, useReducer } from "react";
import type { Ticket } from "@turnos/shared/tipos";
import type { ClienteTotem } from "./api";
import { type Estado, type Navegando, inicial, pantallaActual, reducir } from "./sesion";

export interface PropiedadesApp {
  cliente: ClienteTotem;
  /** Envía el ticket a la impresora; devuelve false si el navegador informó un error. */
  imprimir: () => boolean;
  generarClave: () => string;
}

const SEGUNDOS_TICKET = 15;
const SEGUNDOS_AVISO = 8;
const SEGUNDOS_REINTENTO = 2;
const INACTIVIDAD_POR_OMISION = 60;

/** "2026-12-02T10:00:00-03:00" → "02-12-2026 10:00", en la hora local que informa el servidor. */
export function horaDelTicket(iso: string): string {
  const [fecha = "", hora = ""] = iso.split("T");
  const [anio, mes, dia] = fecha.split("-");
  return `${dia}-${mes}-${anio} ${hora.slice(0, 5)}`;
}

function useTemporizador(activo: boolean, segundos: number, accion: () => void, clave: unknown) {
  useEffect(() => {
    if (!activo) return;
    const id = setTimeout(accion, segundos * 1000);
    return () => clearTimeout(id);
    // `clave` reinicia la cuenta; `accion` solo despacha eventos, así que no se observa.
  }, [activo, segundos, clave]);
}

export function App({ cliente, imprimir, generarClave }: PropiedadesApp) {
  const [estado, despachar] = useReducer(reducir, inicial);

  useEffect(() => {
    if (estado.fase !== "cargando") return;
    let vigente = true;
    void cliente.obtenerFlujo().then((r) => {
      if (!vigente) return;
      despachar(r.ok ? { tipo: "flujo_cargado", flujo: r.flujo } : { tipo: "flujo_no_disponible", mensaje: r.mensaje });
    });
    return () => {
      vigente = false;
    };
  }, [estado, cliente]);

  useEffect(() => {
    if (estado.fase !== "emitiendo") return;
    let vigente = true;
    const enviar = () =>
      void cliente.emitir(estado.pedido).then((r) => {
        if (!vigente) return;
        if (r.tipo === "confirmado") despachar({ tipo: "emision_confirmada", ticket: r.ticket });
        else if (r.tipo === "sin_respuesta") despachar({ tipo: "emision_sin_respuesta" });
        else despachar({ tipo: "emision_rechazada", mensaje: r.mensaje, ...(r.campos ? { campos: r.campos } : {}) });
      });
    const id = setTimeout(enviar, estado.sinRespuesta ? SEGUNDOS_REINTENTO * 1000 : 0);
    return () => {
      vigente = false;
      clearTimeout(id);
    };
  }, [estado, cliente]);

  useEffect(() => {
    if (estado.fase === "confirmado" && estado.impresion === "imprimiendo") {
      despachar({ tipo: "impresion_terminada", ok: imprimir() });
    }
  }, [estado, imprimir]);

  const inactividad =
    estado.fase === "navegando" ? (estado.flujo.definicion.inactividad_segundos ?? INACTIVIDAD_POR_OMISION) : 0;
  useTemporizador(estado.fase === "navegando", inactividad, () => despachar({ tipo: "inactividad" }), estado);
  useTemporizador(estado.fase === "confirmado", SEGUNDOS_TICKET, () => despachar({ tipo: "terminar" }), estado.fase);
  useTemporizador(
    estado.fase === "rechazado" || estado.fase === "sin_flujo",
    SEGUNDOS_AVISO,
    () => despachar({ tipo: "terminar" }),
    estado.fase,
  );

  return (
    <main className="totem">
      <Vista estado={estado} despachar={despachar} generarClave={generarClave} />
    </main>
  );
}

type Despachar = (evento: Parameters<typeof reducir>[1]) => void;

function Vista({ estado, despachar, generarClave }: { estado: Estado; despachar: Despachar; generarClave: () => string }) {
  switch (estado.fase) {
    case "cargando":
      return <p className="aviso">Cargando…</p>;
    case "sin_flujo":
      return <p className="aviso" role="alert">{estado.mensaje}</p>;
    case "navegando":
      return <PantallaFlujo estado={estado} despachar={despachar} generarClave={generarClave} />;
    case "emitiendo":
      return (
        <p className="aviso" role="status">
          {estado.sinRespuesta
            ? "El servidor aún no confirma su turno. Reintentando…"
            : "Solicitando su turno…"}
        </p>
      );
    case "confirmado":
      return <Confirmacion ticket={estado.ticket} impresion={estado.impresion} despachar={despachar} />;
    case "rechazado":
      return (
        <section className="aviso">
          <p role="alert">{estado.mensaje}</p>
          <button type="button" onClick={() => despachar({ tipo: "terminar" })}>Volver al inicio</button>
        </section>
      );
  }
}

function PantallaFlujo({ estado, despachar, generarClave }: { estado: Navegando; despachar: Despachar; generarClave: () => string }) {
  const pantalla = pantallaActual(estado);
  return (
    <section className="pantalla">
      <h1>{pantalla.titulo}</h1>
      {(pantalla.campos ?? []).map((campo) => (
        <label key={campo.id} className="campo">
          <span>{campo.etiqueta}{campo.obligatorio ? " *" : ""}</span>
          <input
            inputMode="text"
            autoComplete="off"
            value={estado.datos[campo.id] ?? ""}
            aria-invalid={Boolean(estado.errores[campo.id])}
            onChange={(e) => despachar({ tipo: "escribir", campo: campo.id, valor: e.target.value })}
          />
          {estado.errores[campo.id] && <span role="alert" className="error">{estado.errores[campo.id]}</span>}
        </label>
      ))}
      <div className="opciones">
        {pantalla.botones.map((boton) => (
          <button
            key={boton.id}
            type="button"
            className={boton.emitir ? "opcion final" : "opcion"}
            onClick={() => despachar({ tipo: "pulsar", boton: boton.id, clave: generarClave() })}
          >
            {boton.texto}
          </button>
        ))}
      </div>
      <nav className="navegacion">
        {estado.pila.length > 1 && (
          <button type="button" onClick={() => despachar({ tipo: "volver" })}>Volver</button>
        )}
        {estado.pila.length > 1 && (
          <button type="button" onClick={() => despachar({ tipo: "cancelar" })}>Cancelar</button>
        )}
      </nav>
    </section>
  );
}

function Confirmacion({ ticket, impresion, despachar }: { ticket: Ticket; impresion: "imprimiendo" | "ok" | "fallo"; despachar: Despachar }) {
  return (
    <section className="confirmacion">
      <p>Su número de atención es</p>
      <h1 className="codigo">{ticket.codigo}</h1>
      <p>{ticket.servicio}</p>
      {ticket.ventanilla && <p>Diríjase a {ticket.ventanilla}</p>}
      {impresion === "fallo" && (
        <p role="alert" className="error">
          No se pudo imprimir el comprobante. Su número es válido: anótelo o pida ayuda.
        </p>
      )}
      <div className="navegacion">
        <button type="button" onClick={() => despachar({ tipo: "reimprimir" })}>Reimprimir</button>
        <button type="button" onClick={() => despachar({ tipo: "terminar" })}>Terminar</button>
      </div>
      {/* Solo para la impresora (ver estilos @media print). */}
      <div className="ticket-impreso" data-testid="ticket-impreso" aria-hidden="true">
        <p>{ticket.servicio}</p>
        <p className="codigo">{ticket.codigo}</p>
        {ticket.ventanilla && <p>{ticket.ventanilla}</p>}
        <p>{horaDelTicket(ticket.emitido_en)}</p>
      </div>
    </section>
  );
}
