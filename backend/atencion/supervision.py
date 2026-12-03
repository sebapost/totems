"""Vista de supervisión (TD-26, sección 6): colas, tiempos, puestos, turnos y equipos.

Las consultas son fijas: no crecen con la cantidad de puestos o turnos.
"""

from dataclasses import dataclass
from datetime import datetime

from django.db.models import Count, Min, Prefetch, Q, TextChoices

from atencion import jornada
from atencion.models import Jornada
from configuracion.models import Cola, Servicio, Ventanilla
from dispositivos.conexion import Conexion, conexion
from dispositivos.models import Dispositivo
from turnos import reloj
from turnos.models import EN_CURSO, EstadoTurno, Turno

ACTIVOS = [EstadoTurno.PENDIENTE, *EN_CURSO]


class EstadoPuesto(TextChoices):
    CERRADO = "cerrado", "Cerrado"
    LIBRE = "libre", "Libre"
    ATENDIENDO = "atendiendo", "Atendiendo"
    PAUSADO = "pausado", "En pausa"


def estado_puesto(en_uso: bool, pausado: bool, con_turno: bool) -> EstadoPuesto:
    if not en_uso:
        return EstadoPuesto.CERRADO
    if pausado:
        return EstadoPuesto.PAUSADO
    return EstadoPuesto.ATENDIENDO if con_turno else EstadoPuesto.LIBRE


@dataclass(frozen=True)
class Puesto:
    ventanilla: Ventanilla
    estado: EstadoPuesto
    operador: str | None
    turno: Turno | None


@dataclass(frozen=True)
class Equipo:
    dispositivo: Dispositivo
    conexion: Conexion


@dataclass(frozen=True)
class Vista:
    generado_en: datetime
    jornada: Jornada | None
    colas: list[Cola]
    puestos: list[Puesto]
    turnos: list[Turno]
    equipos: list[Equipo]


def activos() -> list[Turno]:
    return list(
        Turno.objects.filter(estado__in=ACTIVOS)
        .select_related("servicio", "ventanilla")
        .order_by("emitido_en", "pk")
    )


def _colas() -> list[Cola]:
    servicios = Servicio.objects.order_by("prefijo").annotate(
        pendientes=Count("turnos", filter=Q(turnos__estado=EstadoTurno.PENDIENTE)),
        espera_desde=Min("turnos__emitido_en", filter=Q(turnos__estado=EstadoTurno.PENDIENTE)),
    )
    return list(Cola.objects.order_by("nombre").prefetch_related(Prefetch("servicios", servicios)))


def _puestos(turnos: list[Turno]) -> list[Puesto]:
    en_curso = {t.ventanilla_id: t for t in turnos if t.estado in EN_CURSO}
    ventanillas = Ventanilla.objects.order_by("nombre").annotate(
        operador=Min("autorizaciones__usuario__username", filter=Q(autorizaciones__en_uso=True))
    )
    return [
        Puesto(
            v,
            estado_puesto(v.operador is not None, v.pausada, v.pk in en_curso),
            v.operador,
            en_curso.get(v.pk),
        )
        for v in ventanillas
    ]


def vista() -> Vista:
    ahora = reloj.ahora()
    turnos = activos()
    equipos = [Equipo(d, conexion(d.ultima_comunicacion, ahora)) for d in Dispositivo.objects.all()]
    return Vista(ahora, jornada.activa(), _colas(), _puestos(turnos), turnos, equipos)
