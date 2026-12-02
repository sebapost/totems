"""Asignación manual y atención en ventanilla (TD-15, TD-16, TD-22, TD-23).

Regla inicial: el operador solicita el siguiente turno elegible para su puesto
en orden de emisión; a igual hora gana el registrado primero. La selección y
la asignación ocurren en una sola transacción y la base impide que un puesto
tenga dos turnos en curso.
"""

from dataclasses import dataclass
from datetime import datetime

from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Count, Min, Q, QuerySet

from accesos.puestos import puesto_en_uso
from atencion import jornada
from atencion.models import Jornada
from atencion.transiciones import EVENTO_DE, LLAMADAS, Accion, Aplicar, NoPermitida, resolver
from auditoria.models import Evento, TipoEvento
from configuracion.models import Servicio, Ventanilla
from sala.avisos import avisar_cambio
from turnos import reloj
from turnos.models import EN_CURSO, EstadoTurno, Turno

REGLA_ASIGNACION = "solicitud_cronologica"
ORDEN_DE_COLA = ("emitido_en", "pk")


class SinPuesto(Exception):
    pass


class SinJornada(Exception):
    pass


class TurnoAjeno(Exception):
    pass


class TransicionInvalida(Exception):
    pass


@dataclass(frozen=True)
class ResumenServicio:
    servicio: Servicio
    pendientes: int
    espera_desde: datetime | None


@dataclass(frozen=True)
class Panel:
    puesto: Ventanilla
    jornada: Jornada | None
    servicios: list[ResumenServicio]
    turno: Turno | None
    puede_abrir_jornada: bool


def _puesto(usuario: User) -> Ventanilla:
    ventanilla = puesto_en_uso(usuario)
    if ventanilla is None:
        raise SinPuesto
    return ventanilla


def en_curso(ventanilla: Ventanilla) -> Turno | None:
    return (
        Turno.objects.select_related("servicio")
        .filter(ventanilla=ventanilla, estado__in=EN_CURSO)
        .first()
    )


def elegibles(ventanilla: Ventanilla) -> QuerySet[Turno]:
    """Pendientes de los servicios del puesto, sin las reservas de otros puestos."""
    return Turno.objects.filter(
        Q(ventanilla_fija__isnull=True) | Q(ventanilla_fija=ventanilla),
        estado=EstadoTurno.PENDIENTE,
        servicio__in=ventanilla.servicios.all(),
    ).order_by(*ORDEN_DE_COLA)


def panel(usuario: User) -> Panel:
    ventanilla = _puesto(usuario)
    pendientes: dict[int, tuple[int, datetime]] = {
        fila["servicio"]: (fila["pendientes"], fila["espera_desde"])
        for fila in elegibles(ventanilla)
        .order_by()
        .values("servicio")
        .annotate(pendientes=Count("pk"), espera_desde=Min("emitido_en"))
    }
    servicios = [
        ResumenServicio(servicio, *pendientes.get(servicio.pk, (0, None)))
        for servicio in ventanilla.servicios.all()
    ]
    return Panel(
        ventanilla, jornada.activa(), servicios, en_curso(ventanilla), jornada.puede_abrir(usuario)
    )


def solicitar_siguiente(usuario: User) -> Turno | None:
    """Asigna al puesto el siguiente turno elegible. Si ya tiene uno en curso, lo devuelve."""
    ventanilla = _puesto(usuario)
    if jornada.activa() is None:
        raise SinJornada
    with transaction.atomic():
        # Un solo escritor por puesto: una solicitud repetida espera y recupera la primera.
        Ventanilla.objects.select_for_update().filter(pk=ventanilla.pk).first()
        actual = en_curso(ventanilla)
        if actual:
            return actual
        # skip_locked: otro puesto que está tomando un turno no bloquea al resto.
        turno = elegibles(ventanilla).select_for_update(skip_locked=True).first()
        if turno is None:
            return None
        turno.estado, turno.ventanilla = EstadoTurno.ASIGNADO, ventanilla
        turno.save(update_fields=["estado", "ventanilla"])
        avisar_cambio([turno.cola_id])
        Evento.registrar(
            TipoEvento.ASIGNACION,
            momento=reloj.ahora(),
            usuario=usuario,
            turno=turno,
            detalle={"ventanilla": ventanilla.pk, "regla": REGLA_ASIGNACION},
        )
    return turno


def actuar(usuario: User, turno_id: int, accion: Accion) -> Turno:
    ventanilla = _puesto(usuario)
    with transaction.atomic():
        turno = (
            Turno.objects.select_for_update(of=("self",))
            .select_related("servicio")
            .filter(pk=turno_id, ventanilla=ventanilla)
            .first()
        )
        if turno is None:
            raise TurnoAjeno
        resolucion = resolver(accion, EstadoTurno(turno.estado))
        if isinstance(resolucion, NoPermitida):
            raise TransicionInvalida
        if isinstance(resolucion, Aplicar):
            _aplicar(usuario, turno, accion, resolucion.hacia)
    return turno


def _aplicar(usuario: User, turno: Turno, accion: Accion, hacia: EstadoTurno) -> None:
    ahora = reloj.ahora()
    turno.estado = hacia
    if accion in LLAMADAS:
        turno.llamado_en = ahora
    turno.save(update_fields=["estado", "llamado_en"])
    avisar_cambio([turno.cola_id])
    Evento.registrar(
        EVENTO_DE[accion],
        momento=ahora,
        usuario=usuario,
        turno=turno,
        detalle={"ventanilla": turno.ventanilla_id},
    )
