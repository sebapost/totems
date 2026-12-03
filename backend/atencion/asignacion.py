"""Asignación automática a un puesto libre (TD-16, sección 7.3).

Un puesto está libre si su operador lo tiene en uso, no está en pausa y no
tiene un turno en curso. `repartir` asigna, en colas con asignación
automática, mientras haya un puesto libre con un turno elegible. Se llama
dentro de la transacción de cada hecho que agrega trabajo o libera un
puesto: emisión, fin o inasistencia, apertura o reanudación del puesto y
apertura de la jornada. El responsable de ese hecho queda como responsable
de la asignación en la bitácora.
"""

from collections.abc import Iterable
from datetime import UTC, datetime

from django.contrib.auth.models import User
from django.db.models import QuerySet

from atencion import seleccion
from atencion.models import Jornada
from atencion.motor import PuestoLibre, ordenar_puestos
from atencion.motor import SeleccionPuesto as MotorSeleccion
from configuracion.models import AsignacionCola, Cola, SeleccionPuesto, Ventanilla
from dispositivos.models import Dispositivo
from turnos.models import EN_CURSO

_NUNCA = datetime.min.replace(tzinfo=UTC)


def libres() -> QuerySet[Ventanilla]:
    """Puestos en uso, sin pausa y sin turno en curso."""
    return Ventanilla.objects.filter(autorizaciones__en_uso=True, pausada=False).exclude(
        turnos_asignados__estado__in=EN_CURSO
    )


def puestos_libres(cola: Cola) -> list[PuestoLibre]:
    ventanillas = libres().filter(servicios__cola=cola).distinct()
    return [PuestoLibre(v.pk, v.nombre, v.libre_desde or _NUNCA) for v in ventanillas]


def _seleccion(cola: Cola) -> MotorSeleccion:
    # La base solo admite estos dos valores (restricción cola_seleccion_valida).
    return "rotacion" if cola.seleccion_puesto == SeleccionPuesto.ROTACION else "mayor_tiempo"


def _asignar_uno(
    cola: Cola, usuario: User | None, dispositivo: Dispositivo | None
) -> Ventanilla | None:
    ultimo = cola.ultima_ventanilla.nombre if cola.ultima_ventanilla else None
    for libre in ordenar_puestos(puestos_libres(cola), _seleccion(cola), ultimo):
        # skip_locked: si su operador está pidiendo un turno a mano, se lo deja.
        ventanilla = (
            Ventanilla.objects.select_for_update(skip_locked=True).filter(pk=libre.id).first()
        )
        if ventanilla is None:
            continue
        pendientes = seleccion.elegibles(ventanilla).filter(cola=cola)
        tomado = seleccion.tomar(pendientes, {cola.pk: seleccion.regla_de(cola)})
        if tomado is not None:
            turno, eleccion = tomado
            seleccion.asignar(
                turno,
                ventanilla,
                eleccion,
                f"automatica_{cola.seleccion_puesto}",
                usuario=usuario,
                dispositivo=dispositivo,
            )
            return ventanilla
    return None


def repartir(
    cola_ids: Iterable[int],
    *,
    usuario: User | None = None,
    dispositivo: Dispositivo | None = None,
) -> None:
    if not Jornada.objects.filter(cerrada_en__isnull=True).exists():
        return
    seleccion.bloquear_colas(cola_ids)
    automaticas = Cola.objects.filter(
        pk__in=set(cola_ids), asignacion=AsignacionCola.AUTOMATICA
    ).order_by("pk")
    for cola in automaticas:
        while (recibio := _asignar_uno(cola, usuario, dispositivo)) is not None:
            Cola.objects.filter(pk=cola.pk).update(ultima_ventanilla=recibio)
            cola.refresh_from_db()
