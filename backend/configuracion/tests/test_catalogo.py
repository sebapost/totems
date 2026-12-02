"""TD-07: servicios, horarios, prefijos, colas compartidas y elegibilidad de puestos."""

from datetime import time

import pytest
from django.core.exceptions import ValidationError
from django.db import DataError, IntegrityError

from configuracion.models import Cola, Servicio, Ventanilla

pytestmark = pytest.mark.django_db


def nuevo_servicio(**campos: object) -> Servicio:
    valores: dict[str, object] = {
        "nombre_publico": "Toma de muestras",
        "prefijo": "A",
        "hora_apertura": time(8, 0),
        "hora_cierre": time(17, 0),
    }
    valores.update(campos)
    if "cola" not in valores:
        valores["cola"] = Cola.objects.create(nombre=f"Cola {valores['prefijo']}")
    return Servicio.objects.create(**valores)


class TestEmision:
    def test_admite_emision_dentro_del_horario(self) -> None:
        servicio = nuevo_servicio()
        assert servicio.admite_emision(time(8, 0))
        assert servicio.admite_emision(time(16, 59))

    def test_rechaza_emision_fuera_del_horario(self) -> None:
        servicio = nuevo_servicio()
        assert not servicio.admite_emision(time(7, 59))
        assert not servicio.admite_emision(time(17, 0))

    def test_servicio_deshabilitado_no_admite_emision(self) -> None:
        servicio = nuevo_servicio(habilitado=False)
        assert not servicio.admite_emision(time(10, 0))

    def test_horario_debe_abrir_antes_de_cerrar(self) -> None:
        with pytest.raises(IntegrityError):
            nuevo_servicio(hora_apertura=time(17, 0), hora_cierre=time(8, 0))


class TestPrefijo:
    @pytest.mark.parametrize("prefijo", ["A", "AB", "ABC"])
    def test_acepta_una_a_tres_mayusculas(self, prefijo: str) -> None:
        servicio = nuevo_servicio(prefijo=prefijo)
        servicio.full_clean()

    @pytest.mark.parametrize("prefijo", ["", "a", "A1", "ABCD", "Ñ"])
    def test_la_base_rechaza_prefijos_invalidos(self, prefijo: str) -> None:
        with pytest.raises((IntegrityError, DataError)):
            nuevo_servicio(prefijo=prefijo)

    def test_el_formulario_explica_el_prefijo_invalido(self) -> None:
        servicio = Servicio(
            nombre_publico="X",
            prefijo="a1",
            cola=Cola.objects.create(nombre="C"),
            hora_apertura=time(8, 0),
            hora_cierre=time(9, 0),
        )
        with pytest.raises(ValidationError) as error:
            servicio.full_clean()
        assert "prefijo" in error.value.message_dict

    def test_dos_servicios_no_comparten_prefijo(self) -> None:
        nuevo_servicio(prefijo="A")
        with pytest.raises(IntegrityError):
            nuevo_servicio(prefijo="A")


def test_varios_servicios_comparten_una_cola() -> None:
    cola = Cola.objects.create(nombre="Admisión")
    a = nuevo_servicio(prefijo="A", cola=cola)
    b = nuevo_servicio(prefijo="B", cola=cola)
    assert set(cola.servicios.all()) == {a, b}


class TestElegibilidad:
    def test_ventanilla_atiende_solo_servicios_autorizados(self) -> None:
        a = nuevo_servicio(prefijo="A")
        b = nuevo_servicio(prefijo="B")
        v1 = Ventanilla.objects.create(nombre="V1", rotulo_publico="Ventanilla 1")
        v1.servicios.add(a)
        assert v1.atiende(a)
        assert not v1.atiende(b)

    def test_una_cola_puede_ser_atendida_por_varias_ventanillas(self) -> None:
        a = nuevo_servicio(prefijo="A")
        v1 = Ventanilla.objects.create(nombre="V1", rotulo_publico="Ventanilla 1")
        v2 = Ventanilla.objects.create(nombre="V2", rotulo_publico="Ventanilla 2")
        v1.servicios.add(a)
        v2.servicios.add(a)
        assert set(a.ventanillas.all()) == {v1, v2}
