"""Lo que muestra una pantalla de sala (TD-30, sección 5.2).

Solo datos públicos: código, rótulo del destino y hora del llamado. Se calcula
siempre desde la base, así una pantalla que reconecta recupera la vista vigente.
"""

from dataclasses import dataclass
from datetime import datetime

from django.db.models import QuerySet

from atencion.motor import Candidato, secuencia
from atencion.seleccion import CAMPOS_CANDIDATO, regla_de
from configuracion.models import Cola
from sala.models import VistaSala
from turnos import reloj
from turnos.models import EstadoTurno, Turno


@dataclass(frozen=True)
class Llamado:
    codigo: str
    destino: str
    llamado_en: datetime


@dataclass(frozen=True)
class Proximos:
    cola: str
    codigos: list[str]


@dataclass(frozen=True)
class EstadoSala:
    llamados: list[Llamado]
    proximos: list[Proximos]
    historial: list[Llamado]
    generado_en: datetime


def _llamados(turnos: QuerySet[Turno]) -> list[Llamado]:
    # Un turno llamado siempre tiene ventanilla y hora de llamado: la base lo exige.
    llamados = []
    for codigo, destino, llamado_en in turnos.values_list(
        "codigo", "ventanilla__rotulo_publico", "llamado_en"
    ):
        assert llamado_en is not None, "la consulta solo trae turnos llamados"
        llamados.append(Llamado(codigo, destino, llamado_en))
    return llamados


def _proximos(cola: Cola, cantidad: int) -> Proximos:
    """Los pendientes de la cola en la secuencia que aplicaría el motor.

    Una sola lectura: con dos, un turno emitido entre ambas faltaba en una.
    """
    filas = Turno.objects.filter(cola=cola, estado=EstadoTurno.PENDIENTE).values_list(
        "codigo", *CAMPOS_CANDIDATO
    )
    codigos = {}
    pendientes = []
    for codigo, *campos in filas:
        candidato = Candidato(*campos)
        codigos[candidato.id] = codigo
        pendientes.append(candidato)
    orden = secuencia(pendientes, regla_de(cola), cantidad)
    return Proximos(cola.nombre, [codigos[c.id] for c in orden])


def estado_de(vista: VistaSala) -> EstadoSala:
    colas = list(vista.colas.all())
    llamados = Turno.objects.filter(cola__in=colas, llamado_en__isnull=False).order_by(
        "-llamado_en", "-pk"
    )
    return EstadoSala(
        llamados=_llamados(llamados.filter(estado=EstadoTurno.LLAMADO)),
        proximos=[_proximos(cola, vista.proximos) for cola in colas],
        historial=_llamados(llamados[: vista.historial]),
        generado_en=reloj.ahora(),
    )
