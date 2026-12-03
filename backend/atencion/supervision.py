"""Supervisión (sección 6): vista general (TD-26), reasignación (TD-27) y
cancelación de turnos activos para cerrar la jornada (TD-28).

Las consultas de la vista son fijas: no crecen con la cantidad de puestos o turnos.
"""

from dataclasses import dataclass
from datetime import datetime

from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Count, Min, Prefetch, Q, TextChoices

from atencion import asignacion, jornada, seleccion
from atencion.models import Jornada
from atencion.operacion import liberar
from auditoria.models import Evento, TipoEvento
from configuracion.models import Cola, Servicio, Ventanilla
from dispositivos.conexion import Conexion, conexion
from dispositivos.models import Dispositivo
from sala.avisos import avisar_cambio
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
    ventanillas = (
        Ventanilla.objects.order_by("nombre")
        .prefetch_related(Prefetch("servicios", Servicio.objects.order_by("prefijo")))
        .annotate(
            operador=Min("autorizaciones__usuario__username", filter=Q(autorizaciones__en_uso=True))
        )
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


# Se puede mover un turno que el puesto aún no empieza a atender.
REASIGNABLES = [EstadoTurno.ASIGNADO, EstadoTurno.LLAMADO]


class TurnoCambio(Exception):
    """El turno ya no está en el puesto de origen o su estado no admite moverlo."""


class DestinoInelegible(Exception):
    def __init__(self, ventanilla: Ventanilla) -> None:
        self.ventanilla = ventanilla


def reasignar(usuario: User, turno_id: int, desde_id: int, hacia_id: int, motivo: str) -> Turno:
    """Mueve un turno asignado o llamado de un puesto a otro elegible.

    `desde_id` es el puesto que el supervisor vio: si el turno cambió desde
    entonces, se rechaza en vez de actuar sobre un estado distinto.
    """
    turno = Turno.objects.filter(pk=turno_id).first()
    if turno is None:
        raise Turno.DoesNotExist
    with transaction.atomic():
        ventanillas = Ventanilla.objects.filter(pk__in=[desde_id, hacia_id])
        seleccion.bloquear_colas(
            Cola.objects.filter(servicios__ventanillas__in=ventanillas).values_list("pk", flat=True)
        )
        list(ventanillas.select_for_update().order_by("pk"))
        turno = (
            Turno.objects.select_for_update(of=("self",))
            .select_related("ventanilla")
            .get(pk=turno_id)
        )
        desde = turno.ventanilla
        if desde is None or desde.pk != desde_id or turno.estado not in REASIGNABLES:
            raise TurnoCambio
        hacia = asignacion.libres().filter(pk=hacia_id, servicios=turno.servicio_id).first()
        # El origen nunca está libre: tiene este turno en curso.
        if hacia is None:
            raise DestinoInelegible(Ventanilla.objects.get(pk=hacia_id))
        turno.ventanilla, turno.estado, turno.llamado_en = hacia, EstadoTurno.ASIGNADO, None
        turno.save(update_fields=["ventanilla", "estado", "llamado_en"])
        avisar_cambio([turno.cola_id])
        Evento.registrar(
            TipoEvento.REASIGNACION,
            momento=reloj.ahora(),
            usuario=usuario,
            turno=turno,
            detalle={"desde": desde.pk, "hacia": hacia.pk, "motivo": motivo},
        )
        liberar(desde, usuario)
    return turno


def cancelar(usuario: User, turno_id: int, motivo: str) -> Turno:
    """Resuelve un turno activo sin atenderlo. Si estaba en un puesto, lo libera."""
    turno = Turno.objects.filter(pk=turno_id).first()
    if turno is None:
        raise Turno.DoesNotExist
    with transaction.atomic():
        # Las colas de todo puesto que pueda tenerlo: sea cual sea su puesto al
        # bloquearlo, liberar ese puesto no pide colas fuera del orden común.
        seleccion.bloquear_colas(
            Cola.objects.filter(
                Q(pk=turno.cola_id) | Q(servicios__ventanillas__servicios=turno.servicio_id)
            ).values_list("pk", flat=True)
        )
        turno = (
            Turno.objects.select_for_update(of=("self",))
            .select_related("ventanilla")
            .get(pk=turno_id)
        )
        if turno.estado not in ACTIVOS:
            raise TurnoCambio
        ventanilla = turno.ventanilla
        turno.estado = EstadoTurno.CANCELADO
        turno.save(update_fields=["estado"])
        avisar_cambio([turno.cola_id])
        Evento.registrar(
            TipoEvento.CANCELACION,
            momento=reloj.ahora(),
            usuario=usuario,
            turno=turno,
            detalle={"motivo": motivo, "ventanilla": ventanilla.pk if ventanilla else None},
        )
        if ventanilla is not None:  # Solo los turnos en curso tienen puesto.
            liberar(ventanilla, usuario)
    return turno
