"""TD-23: reglas de transición, como función pura."""

import pytest

from atencion.transiciones import Accion, Aplicar, NoPermitida, YaAplicada, resolver
from turnos.models import EstadoTurno as E


@pytest.mark.parametrize(
    ("accion", "desde", "hacia"),
    [
        (Accion.LLAMAR, E.ASIGNADO, E.LLAMADO),
        (Accion.REPETIR, E.LLAMADO, E.LLAMADO),
        (Accion.INICIAR, E.LLAMADO, E.EN_ATENCION),
        (Accion.FINALIZAR, E.EN_ATENCION, E.FINALIZADO),
        (Accion.AUSENTE, E.LLAMADO, E.AUSENTE),
        (Accion.DEVOLVER, E.ASIGNADO, E.PENDIENTE),
        (Accion.DEVOLVER, E.LLAMADO, E.PENDIENTE),
        (Accion.DEVOLVER, E.EN_ATENCION, E.PENDIENTE),
    ],
)
def test_transiciones_validas(accion: Accion, desde: E, hacia: E) -> None:
    assert resolver(accion, desde) == Aplicar(hacia)


@pytest.mark.parametrize(
    ("accion", "estado"),
    [
        (Accion.LLAMAR, E.LLAMADO),
        (Accion.INICIAR, E.EN_ATENCION),
        (Accion.FINALIZAR, E.FINALIZADO),
        (Accion.AUSENTE, E.AUSENTE),
    ],
)
def test_repetir_una_accion_ya_aplicada_no_cambia_nada(accion: Accion, estado: E) -> None:
    assert resolver(accion, estado) == YaAplicada()


@pytest.mark.parametrize(
    ("accion", "estado"),
    [
        (Accion.LLAMAR, E.PENDIENTE),
        (Accion.REPETIR, E.ASIGNADO),
        (Accion.REPETIR, E.EN_ATENCION),
        (Accion.INICIAR, E.ASIGNADO),
        (Accion.FINALIZAR, E.LLAMADO),
        (Accion.AUSENTE, E.EN_ATENCION),
        (Accion.LLAMAR, E.FINALIZADO),
        (Accion.INICIAR, E.AUSENTE),
        (Accion.DEVOLVER, E.FINALIZADO),
        (Accion.DEVOLVER, E.AUSENTE),
    ],
)
def test_transiciones_no_permitidas(accion: Accion, estado: E) -> None:
    assert resolver(accion, estado) == NoPermitida()


def test_cada_accion_registra_su_propio_evento() -> None:
    from atencion.transiciones import EVENTO_DE

    assert len(set(EVENTO_DE.values())) == len(Accion)
