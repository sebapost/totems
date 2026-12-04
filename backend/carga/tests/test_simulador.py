"""El operador simulado retoma un turno desde el estado en que quedó."""

import pytest

from carga.simulador import pasos_desde, rut_aleatorio
from pacientes.rut import parsear_rut


@pytest.mark.parametrize(
    ("estado", "pasos"),
    [
        ("asignado", ["llamar", "iniciar", "finalizar"]),
        ("llamado", ["iniciar", "finalizar"]),
        ("en_atencion", ["finalizar"]),
    ],
)
def test_pasos_que_faltan(estado: str, pasos: list[str]) -> None:
    assert pasos_desde(estado) == pasos


def test_un_estado_desconocido_no_se_atiende() -> None:
    with pytest.raises(ValueError):
        pasos_desde("finalizado")


def test_el_rut_aleatorio_es_valido() -> None:
    for _ in range(50):
        parsear_rut(rut_aleatorio())
