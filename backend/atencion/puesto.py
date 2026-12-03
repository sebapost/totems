"""Disponibilidad del puesto (TD-25, sección 6). Independiente de la jornada.

- Abrir: el operador elige un puesto autorizado (accesos.puestos).
- Pausar: deja de recibir asignaciones; el turno en curso se puede terminar.
- Cerrar o cambiar de puesto: solo sin turno en curso, para no dejarlo huérfano.

Repetir una acción ya aplicada no registra otro evento.
"""

from django.contrib.auth.models import User
from django.db import transaction

from accesos.puestos import dejar_puesto, elegir_puesto, puesto_en_uso
from atencion import seleccion
from atencion.operacion import SinPuesto, en_curso, liberar
from auditoria.models import Evento, TipoEvento
from configuracion.models import Ventanilla
from turnos import reloj


class ConTurnoEnCurso(Exception):
    pass


def _registrar(tipo: TipoEvento, usuario: User, ventanilla: Ventanilla) -> None:
    Evento.registrar(
        tipo, momento=reloj.ahora(), usuario=usuario, detalle={"ventanilla": ventanilla.pk}
    )


def _bloquear(ventanilla: Ventanilla) -> Ventanilla:
    return Ventanilla.objects.select_for_update().get(pk=ventanilla.pk)


def _dejar(usuario: User, ventanilla: Ventanilla) -> None:
    if en_curso(ventanilla) is not None:
        raise ConTurnoEnCurso
    dejar_puesto(usuario)
    Ventanilla.objects.filter(pk=ventanilla.pk).update(pausada=False)
    _registrar(TipoEvento.CIERRE_PUESTO, usuario, ventanilla)


def abrir(usuario: User, ventanilla_id: int) -> Ventanilla:
    with transaction.atomic():
        actual = puesto_en_uso(usuario)
        if actual is not None and actual.pk == ventanilla_id:
            return actual
        destino = Ventanilla.objects.filter(pk=ventanilla_id).first()
        for puesto in (actual, destino):
            if puesto is not None:
                seleccion.bloquear_colas_de(puesto)
        if actual is not None:
            _dejar(usuario, _bloquear(actual))
        ventanilla = elegir_puesto(usuario, ventanilla_id)
        _registrar(TipoEvento.APERTURA_PUESTO, usuario, ventanilla)
        liberar(ventanilla, usuario)
    return ventanilla


def cerrar(usuario: User) -> None:
    with transaction.atomic():
        actual = puesto_en_uso(usuario)
        if actual is not None:
            _dejar(usuario, _bloquear(actual))


def _cambiar_pausa(usuario: User, pausada: bool, tipo: TipoEvento) -> Ventanilla:
    actual = puesto_en_uso(usuario)
    if actual is None:
        raise SinPuesto
    with transaction.atomic():
        seleccion.bloquear_colas_de(actual)
        ventanilla = _bloquear(actual)
        if ventanilla.pausada != pausada:
            ventanilla.pausada = pausada
            ventanilla.save(update_fields=["pausada"])
            _registrar(tipo, usuario, ventanilla)
            if not pausada and en_curso(ventanilla) is None:
                liberar(ventanilla, usuario)
    return ventanilla


def pausar(usuario: User) -> Ventanilla:
    return _cambiar_pausa(usuario, True, TipoEvento.PAUSA_PUESTO)


def reanudar(usuario: User) -> Ventanilla:
    return _cambiar_pausa(usuario, False, TipoEvento.REANUDACION_PUESTO)
