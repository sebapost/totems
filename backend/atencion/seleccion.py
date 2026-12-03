"""Une el motor puro (atencion.motor) con la base: lee candidatos y reglas,
toma el turno elegido con bloqueo y registra la asignación.

Orden de bloqueo en toda la atención: colas (por id) → ventanilla → turno.
Así la asignación manual y la automática nunca se bloquean en cruz.
"""

from collections.abc import Iterable

from django.contrib.auth.models import User
from django.db.models import QuerySet

from atencion.motor import Candidato, Eleccion, ReglaCola, ciclo_de, elegir
from auditoria.models import Evento, TipoEvento
from configuracion.models import Cola, OrdenCola, Ventanilla
from sala.avisos import avisar_cambio
from turnos import reloj
from turnos.models import EstadoTurno, Turno


def regla_de(cola: Cola) -> ReglaCola:
    ciclo: tuple[str, ...] = ()
    if cola.orden == OrdenCola.ALTERNANCIA:
        ciclo = ciclo_de({s.prefijo: s.peso for s in cola.servicios.all()})
    return ReglaCola(cola.regla_preferencial, ciclo, cola.posicion_ciclo)


def candidatos(turnos: QuerySet[Turno]) -> list[Candidato]:
    filas = turnos.values_list("pk", "cola_id", "servicio__prefijo", "preferencial", "emitido_en")
    return [Candidato(*fila) for fila in filas]


def bloquear_colas(cola_ids: Iterable[int]) -> dict[int, ReglaCola]:
    colas = Cola.objects.select_for_update().filter(pk__in=set(cola_ids)).order_by("pk")
    return {cola.pk: regla_de(cola) for cola in colas}


def tomar(
    pendientes: QuerySet[Turno], reglas: dict[int, ReglaCola]
) -> tuple[Turno, Eleccion] | None:
    """Elige según el motor y bloquea el turno; si otro lo está tomando, elige el siguiente."""
    restantes = candidatos(pendientes)
    while (eleccion := elegir(restantes, reglas)) is not None:
        turno = (
            Turno.objects.select_for_update(skip_locked=True)
            .filter(pk=eleccion.turno, estado=EstadoTurno.PENDIENTE)
            .first()
        )
        if turno is not None:
            return turno, eleccion
        restantes = [c for c in restantes if c.id != eleccion.turno]
    return None


def asignar(
    turno: Turno,
    ventanilla: Ventanilla,
    eleccion: Eleccion,
    asignacion: str,
    usuario: User | None = None,
) -> None:
    turno.estado, turno.ventanilla = EstadoTurno.ASIGNADO, ventanilla
    turno.save(update_fields=["estado", "ventanilla"])
    if eleccion.posicion is not None:
        Cola.objects.filter(pk=eleccion.cola).update(posicion_ciclo=eleccion.posicion)
    avisar_cambio([turno.cola_id])
    Evento.registrar(
        TipoEvento.ASIGNACION,
        momento=reloj.ahora(),
        usuario=usuario,
        turno=turno,
        detalle={"ventanilla": ventanilla.pk, "asignacion": asignacion, "orden": eleccion.regla},
    )
