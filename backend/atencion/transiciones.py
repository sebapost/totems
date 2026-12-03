"""Ciclo de atención de un turno asignado (TD-23, sección 7.1). Lógica pura.

Repetir una acción ya aplicada no cambia nada, para que un doble clic o un
reintento no dupliquen eventos. Repetir el llamado es una acción propia.
"""

from dataclasses import dataclass
from enum import StrEnum

from auditoria.models import TipoEvento
from turnos.models import EstadoTurno


class Accion(StrEnum):
    LLAMAR = "llamar"
    REPETIR = "repetir"
    INICIAR = "iniciar"
    FINALIZAR = "finalizar"
    AUSENTE = "ausente"
    DEVOLVER = "devolver"


@dataclass(frozen=True)
class Aplicar:
    hacia: EstadoTurno


@dataclass(frozen=True)
class YaAplicada:
    pass


@dataclass(frozen=True)
class NoPermitida:
    pass


type Resolucion = Aplicar | YaAplicada | NoPermitida

_REGLAS: dict[Accion, tuple[frozenset[EstadoTurno], EstadoTurno]] = {
    Accion.LLAMAR: (frozenset({EstadoTurno.ASIGNADO}), EstadoTurno.LLAMADO),
    Accion.REPETIR: (frozenset({EstadoTurno.LLAMADO}), EstadoTurno.LLAMADO),
    Accion.INICIAR: (frozenset({EstadoTurno.LLAMADO}), EstadoTurno.EN_ATENCION),
    Accion.FINALIZAR: (frozenset({EstadoTurno.EN_ATENCION}), EstadoTurno.FINALIZADO),
    Accion.AUSENTE: (frozenset({EstadoTurno.LLAMADO}), EstadoTurno.AUSENTE),
    # Vuelve a su cola con su hora de emisión original (sección 7.4).
    Accion.DEVOLVER: (
        frozenset({EstadoTurno.ASIGNADO, EstadoTurno.LLAMADO, EstadoTurno.EN_ATENCION}),
        EstadoTurno.PENDIENTE,
    ),
}

EVENTO_DE: dict[Accion, TipoEvento] = {
    Accion.LLAMAR: TipoEvento.LLAMADO,
    Accion.REPETIR: TipoEvento.REPETICION_LLAMADO,
    Accion.INICIAR: TipoEvento.INICIO_ATENCION,
    Accion.FINALIZAR: TipoEvento.FIN_ATENCION,
    Accion.AUSENTE: TipoEvento.INASISTENCIA,
    Accion.DEVOLVER: TipoEvento.DEVOLUCION,
}

# Acciones que publican el llamado en la sala y fijan su hora.
LLAMADAS = frozenset({Accion.LLAMAR, Accion.REPETIR})


def resolver(accion: Accion, estado: EstadoTurno) -> Resolucion:
    desde, hacia = _REGLAS[accion]
    if estado in desde:
        return Aplicar(hacia)
    if estado == hacia:
        return YaAplicada()
    return NoPermitida()
