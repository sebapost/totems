"""Indicadores por jornada y servicio (TD-29, sección 6).

Los tiempos salen de la bitácora: emisión → primer llamado, primer llamado →
primer inicio de atención, y primer inicio → primer fin. Un tiempo se promedia
solo entre los turnos que tienen ambos eventos.

Cada turno pertenece a la jornada que lo cerró: la primera que se cerró
después de su emisión, o la activa. Como el cierre exige resolver todos los
turnos activos, cada turno cuenta en exactamente una jornada.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import groupby

from django.db.models import Max, Min, Q

from atencion.models import Jornada
from auditoria.models import TipoEvento
from turnos.models import EstadoTurno, Turno


@dataclass(frozen=True)
class Recorrido:
    servicio: str
    estado: EstadoTurno
    emitido_en: datetime
    llamado: datetime | None
    inicio: datetime | None
    fin: datetime | None


@dataclass(frozen=True)
class Indicadores:
    servicio: str
    emitidos: int
    atendidos: int
    ausentes: int
    cancelados: int
    hasta_llamado: timedelta | None
    hasta_inicio: timedelta | None
    atencion: timedelta | None


def _promedio(tramos: Iterable[tuple[datetime | None, datetime | None]]) -> timedelta | None:
    duraciones = [fin - inicio for inicio, fin in tramos if inicio and fin]
    return sum(duraciones, timedelta()) / len(duraciones) if duraciones else None


def _resumen(servicio: str, recorridos: list[Recorrido]) -> Indicadores:
    def contar(estado: EstadoTurno) -> int:
        return sum(1 for r in recorridos if r.estado == estado)

    return Indicadores(
        servicio=servicio,
        emitidos=len(recorridos),
        atendidos=contar(EstadoTurno.FINALIZADO),
        ausentes=contar(EstadoTurno.AUSENTE),
        cancelados=contar(EstadoTurno.CANCELADO),
        hasta_llamado=_promedio((r.emitido_en, r.llamado) for r in recorridos),
        hasta_inicio=_promedio((r.llamado, r.inicio) for r in recorridos),
        atencion=_promedio((r.inicio, r.fin) for r in recorridos),
    )


def resumir(recorridos: Iterable[Recorrido]) -> list[Indicadores]:
    ordenados = sorted(recorridos, key=lambda r: r.servicio)
    return [_resumen(s, list(grupo)) for s, grupo in groupby(ordenados, key=lambda r: r.servicio)]


def _primer(tipo: TipoEvento) -> Min:
    return Min("eventos__momento", filter=Q(eventos__tipo=tipo))


def turnos_de(jornada: Jornada) -> Q:
    """Turnos emitidos después del cierre anterior y hasta el cierre de esta jornada."""
    anterior = Jornada.objects.filter(cerrada_en__lte=jornada.abierta_en).aggregate(
        hasta=Max("cerrada_en")
    )["hasta"]
    filtro = Q()
    if anterior is not None:
        filtro &= Q(emitido_en__gt=anterior)
    if jornada.cerrada_en is not None:
        filtro &= Q(emitido_en__lte=jornada.cerrada_en)
    return filtro


def de_la_jornada(jornada: Jornada) -> list[Indicadores]:
    filas = (
        Turno.objects.filter(turnos_de(jornada))
        .annotate(
            llamado=_primer(TipoEvento.LLAMADO),
            inicio=_primer(TipoEvento.INICIO_ATENCION),
            fin=_primer(TipoEvento.FIN_ATENCION),
        )
        .values_list("servicio__prefijo", "estado", "emitido_en", "llamado", "inicio", "fin")
    )
    return resumir(
        Recorrido(servicio, EstadoTurno(estado), emitido, llamado, inicio, fin)
        for servicio, estado, emitido, llamado, inicio, fin in filas
    )
