"""TD-11: el RUT se acepta con o sin separadores, se normaliza y se verifica su dígito."""

import pytest

from pacientes.rut import RutInvalido, parsear_rut


@pytest.mark.parametrize(
    ("entrada", "normalizado"),
    [
        ("12.345.678-5", "12345678-5"),
        ("12345678-5", "12345678-5"),
        ("123456785", "12345678-5"),
        (" 12.345.678 - 5 ", "12345678-5"),
        ("6-k", "6-K"),
        ("6K", "6-K"),
        ("15.000.013-0", "15000013-0"),
        ("1-9", "1-9"),
        ("011.111.111-1", "11111111-1"),
    ],
)
def test_acepta_formatos_con_y_sin_separadores(entrada: str, normalizado: str) -> None:
    assert str(parsear_rut(entrada)) == normalizado


@pytest.mark.parametrize(
    "entrada",
    [
        "12.345.678-4",  # dígito verificador incorrecto
        "15000013-1",
        "6-0",
        "",
        "-",
        "5",  # sin cuerpo
        "0-0",  # cuerpo cero
        "12.345.678-X",
        "ABC-5",
        "123456789-0",  # más de 8 dígitos en el cuerpo
        "12-345-678-5",
    ],
)
def test_rechaza_ruts_invalidos(entrada: str) -> None:
    with pytest.raises(RutInvalido):
        parsear_rut(entrada)


def test_dos_formatos_del_mismo_rut_son_iguales() -> None:
    assert parsear_rut("12.345.678-5") == parsear_rut("123456785")
