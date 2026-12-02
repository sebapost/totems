"""HU-18: una sola ficha por RUT, que inicialmente guarda solo el RUT."""

import pytest

from pacientes.models import FichaPaciente
from pacientes.rut import parsear_rut

pytestmark = pytest.mark.django_db


def test_dos_formatos_del_mismo_rut_comparten_ficha() -> None:
    primera = FichaPaciente.para(parsear_rut("12.345.678-5"))
    segunda = FichaPaciente.para(parsear_rut("123456785"))
    assert primera.pk == segunda.pk
    assert FichaPaciente.objects.count() == 1


def test_la_ficha_guarda_solo_el_rut_normalizado() -> None:
    FichaPaciente.para(parsear_rut("6k"))
    columnas = {campo.column for campo in FichaPaciente._meta.concrete_fields}
    assert columnas == {"id", "rut"}
    assert FichaPaciente.objects.get().rut == "6-K"


def test_la_ficha_no_expone_el_rut_al_mostrarse() -> None:
    ficha = FichaPaciente.para(parsear_rut("12.345.678-5"))
    assert "12345678" not in str(ficha)
