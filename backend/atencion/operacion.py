"""Asignación manual y atención en ventanilla (TD-15, TD-16, TD-22, TD-23).

El operador solicita el siguiente turno elegible para su puesto; el orden lo
decide atencion.motor según las reglas de cada cola. La selección y la
asignación ocurren en una sola transacción y la base impide que un puesto
tenga dos turnos en curso.
"""

from dataclasses import dataclass
from datetime import datetime

from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Count, Min

from accesos.puestos import puesto_en_uso
from atencion import asignacion, jornada, seleccion
from atencion.models import Jornada
from atencion.transiciones import EVENTO_DE, LLAMADAS, Accion, Aplicar, NoPermitida, resolver
from auditoria.models import Evento
from configuracion.models import Servicio, Ventanilla
from sala.avisos import avisar_cambio
from turnos import reloj
from turnos.models import EN_CURSO, EstadoTurno, Turno

SOLICITUD = "solicitud"


class SinPuesto(Exception):
    pass


class SinJornada(Exception):
    pass


class PuestoPausado(Exception):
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


def panel(usuario: User) -> Panel:
    ventanilla = _puesto(usuario)
    pendientes: dict[int, tuple[int, datetime]] = {
        fila["servicio"]: (fila["pendientes"], fila["espera_desde"])
        for fila in seleccion.elegibles(ventanilla)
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
    if ventanilla.pausada:
        raise PuestoPausado
    if jornada.activa() is None:
        raise SinJornada
    with transaction.atomic():
        reglas = seleccion.bloquear_colas_de(ventanilla)
        # Un solo escritor por puesto: una solicitud repetida espera y recupera la primera.
        Ventanilla.objects.select_for_update().filter(pk=ventanilla.pk).first()
        actual = en_curso(ventanilla)
        if actual:
            return actual
        tomado = seleccion.tomar(seleccion.elegibles(ventanilla), reglas)
        if tomado is None:
            return None
        turno, eleccion = tomado
        seleccion.asignar(turno, ventanilla, eleccion, SOLICITUD, usuario)
    return turno


def liberar(ventanilla: Ventanilla, usuario: User) -> None:
    """El puesto queda libre desde ahora y, si su cola es automática, recibe el siguiente."""
    Ventanilla.objects.filter(pk=ventanilla.pk).update(libre_desde=reloj.ahora())
    asignacion.repartir(seleccion.bloquear_colas_de(ventanilla), usuario=usuario)


def actuar(usuario: User, turno_id: int, accion: Accion, motivo: str = "") -> Turno:
    """Aplica la acción al turno del puesto. `motivo` solo se usa al devolver."""
    ventanilla = _puesto(usuario)
    with transaction.atomic():
        # Terminar un turno puede repartir otro: se bloquea en el orden común.
        seleccion.bloquear_colas_de(ventanilla)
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
            _aplicar(usuario, turno, accion, resolucion.hacia, motivo)
    return turno


def _aplicar(usuario: User, turno: Turno, accion: Accion, hacia: EstadoTurno, motivo: str) -> None:
    ahora = reloj.ahora()
    ventanilla = turno.ventanilla
    assert ventanilla is not None, "actuar solo trae turnos del puesto"
    turno.estado = hacia
    if accion in LLAMADAS:
        turno.llamado_en = ahora
    if hacia == EstadoTurno.PENDIENTE:
        # Devuelto: vuelve a su cola con su código, prioridad y hora de emisión.
        turno.ventanilla = None
    turno.save(update_fields=["estado", "llamado_en", "ventanilla"])
    avisar_cambio([turno.cola_id])
    detalle: dict[str, int | str] = {"ventanilla": ventanilla.pk}
    if accion == Accion.DEVOLVER:
        detalle["motivo"] = motivo
    Evento.registrar(
        EVENTO_DE[accion], momento=ahora, usuario=usuario, turno=turno, detalle=detalle
    )
    if hacia not in EN_CURSO:
        liberar(ventanilla, usuario)
