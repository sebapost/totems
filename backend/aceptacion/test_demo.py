"""Datos de demostración para recorrer el sistema en desarrollo."""

from io import StringIO

import pytest
from django.contrib.auth.models import User
from django.core.management import CommandError, call_command
from django.test import override_settings

from accesos.models import AutorizacionPuesto
from accesos.roles import roles_de
from configuracion.management.commands.cargar_demo import CLAVE_DEMO
from configuracion.models import Cola, Servicio, Ventanilla
from conftest import equipo
from dispositivos.models import Dispositivo

pytestmark = pytest.mark.django_db


def cargar() -> str:
    salida = StringIO()
    with override_settings(DEBUG=True):
        call_command("cargar_demo", stdout=salida)
    return salida.getvalue()


def conteos() -> dict[str, int]:
    modelos = (Cola, Servicio, Ventanilla, User, AutorizacionPuesto, Dispositivo)
    return {m.__name__: m.objects.count() for m in modelos}


def test_reproduce_el_escenario_de_la_seccion_16() -> None:
    cargar()
    atiende = {
        v.nombre: set(v.servicios.values_list("prefijo", flat=True))
        for v in Ventanilla.objects.all()
    }
    assert atiende == {"V1": {"A", "R"}, "V2": {"A", "R"}, "V3": {"B"}}
    assert set(
        Cola.objects.get(nombre="Laboratorio").servicios.values_list("prefijo", flat=True)
    ) == {"A", "R"}


def test_crea_cuentas_con_su_rol_y_puestos() -> None:
    cargar()
    operador = User.objects.get(username="operador1")
    assert roles_de(operador) == ["operador"]
    assert operador.check_password(CLAVE_DEMO)
    assert set(operador.autorizaciones.values_list("ventanilla__nombre", flat=True)) == {"V1", "V2"}
    assert roles_de(User.objects.get(username="supervisor1")) == ["supervisor"]
    admin = User.objects.get(username="admin-demo")
    assert admin.is_superuser and admin.is_staff


def test_los_tokens_impresos_identifican_a_cada_equipo() -> None:
    salida = cargar()
    tokens = dict(
        linea.removeprefix("token ").split(": ", 1)
        for linea in salida.splitlines()
        if linea.startswith("token ")
    )
    assert set(tokens) == {"Tótem hall", "Pantalla laboratorio"}
    for nombre, token in tokens.items():
        assert equipo(token).get("/api/dispositivos/yo/").json()["nombre"] == nombre


def test_cargar_dos_veces_deja_el_mismo_estado_y_conserva_los_tokens() -> None:
    primera = cargar()
    antes = conteos()
    segunda = cargar()
    assert conteos() == antes
    assert "token " in primera
    assert "token " not in segunda


def test_se_niega_fuera_de_desarrollo() -> None:
    with override_settings(DEBUG=False), pytest.raises(CommandError, match="DEBUG"):
        call_command("cargar_demo", stdout=StringIO())
    assert Servicio.objects.count() == 0


def test_el_totem_de_la_demo_tiene_un_flujo_publicado_y_valido() -> None:
    salida = cargar()
    token = dict(
        linea.removeprefix("token ").split(": ", 1)
        for linea in salida.splitlines()
        if linea.startswith("token ")
    )["Tótem hall"]
    flujo = equipo(token).get("/api/totem/flujo/").json()
    titulos = [p["titulo"] for p in flujo["definicion"]["pantallas"]]
    assert titulos == ["¿Qué necesita?", "Laboratorio", "Identificación"]
    cargar()
    assert equipo(token).get("/api/totem/flujo/").json()["numero"] == flujo["numero"]
