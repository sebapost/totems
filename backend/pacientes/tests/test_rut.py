"""TD-11: el RUT se acepta con o sin separadores, se normaliza y se verifica su dígito.

Los casos viven en tests/contratos/rut.json y la SPA los comparte, para que
ambas validaciones acepten y rechacen exactamente lo mismo.
"""

import json
from pathlib import Path

import pytest

from pacientes.rut import RutInvalido, parsear_rut


def _contrato(nombre: str) -> Path:
    """Busca tests/contratos/<nombre> subiendo desde aquí; funciona también en copias."""
    for carpeta in Path(__file__).resolve().parents:
        ruta = carpeta / "tests" / "contratos" / nombre
        if ruta.is_file():
            return ruta
    raise FileNotFoundError(f"No se encontró el contrato {nombre}.")


CASOS = json.loads(_contrato("rut.json").read_text())


@pytest.mark.parametrize(("entrada", "normalizado"), CASOS["validos"])
def test_acepta_formatos_con_y_sin_separadores(entrada: str, normalizado: str) -> None:
    assert str(parsear_rut(entrada)) == normalizado


@pytest.mark.parametrize("entrada", CASOS["invalidos"])
def test_rechaza_ruts_invalidos(entrada: str) -> None:
    with pytest.raises(RutInvalido):
        parsear_rut(entrada)


def test_dos_formatos_del_mismo_rut_son_iguales() -> None:
    assert parsear_rut("12.345.678-5") == parsear_rut("123456785")
