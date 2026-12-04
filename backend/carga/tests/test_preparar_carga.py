"""preparar_carga deja un escenario reproducible para medir la carga (PR-22)."""

import json
from pathlib import Path

import pytest
from django.contrib.auth.models import User
from django.core.management import CommandError, call_command
from django.test import override_settings

from accesos.models import AutorizacionPuesto, Rol
from accesos.roles import tiene_rol
from configuracion.models import Ventanilla
from dispositivos.models import Dispositivo, TipoDispositivo
from sala.models import VistaSala

pytestmark = pytest.mark.django_db


def preparar(salida: Path, **cantidades: int) -> dict[str, object]:
    with override_settings(DEBUG=True):
        call_command("preparar_carga", "--salida", str(salida), **cantidades)
    datos: dict[str, object] = json.loads(salida.read_text())
    return datos


def test_crea_puestos_operadores_y_equipos(tmp_path: Path) -> None:
    escenario = preparar(tmp_path / "e.json", ventanillas=3, totems=2, pantallas=2)

    operadores = escenario["operadores"]
    assert isinstance(operadores, list) and len(operadores) == 3
    for operador in operadores:
        usuario = User.objects.get(username=operador["usuario"])
        assert usuario.check_password(operador["clave"])
        assert tiene_rol(usuario, Rol.OPERADOR)
        (autorizacion,) = AutorizacionPuesto.objects.filter(usuario=usuario)
        assert autorizacion.ventanilla.pk == operador["ventanilla"]
        assert {s.prefijo for s in autorizacion.ventanilla.servicios.all()} == {"A", "R"}
    supervisor = escenario["supervisor"]
    assert isinstance(supervisor, dict)
    assert tiene_rol(User.objects.get(username=supervisor["usuario"]), Rol.SUPERVISOR)

    for clave, tipo in (("totems", TipoDispositivo.TOTEM), ("pantallas", TipoDispositivo.PANTALLA)):
        tokens = escenario[clave]
        assert isinstance(tokens, list) and len(tokens) == 2
        for token in tokens:
            equipo = Dispositivo.autenticar(token)
            assert equipo is not None and equipo.tipo == tipo
    pantalla = Dispositivo.autenticar(escenario["pantallas"][0])  # type: ignore[index]
    assert [c.nombre for c in VistaSala.objects.get(dispositivo=pantalla).colas.all()] == [
        "Laboratorio"
    ]
    totem = Dispositivo.autenticar(escenario["totems"][0])  # type: ignore[index]
    assert totem is not None and totem.flujo is not None


def test_repetir_no_duplica_y_entrega_tokens_validos(tmp_path: Path) -> None:
    primero = preparar(tmp_path / "1.json", ventanillas=2, totems=1, pantallas=1)
    segundo = preparar(tmp_path / "2.json", ventanillas=2, totems=1, pantallas=1)

    assert Ventanilla.objects.filter(nombre__startswith="C").count() == 2
    assert Dispositivo.objects.filter(nombre__startswith="Carga ").count() == 2
    assert Dispositivo.autenticar(segundo["totems"][0]) is not None  # type: ignore[index]
    # El token anterior deja de servir: solo vale el último archivo.
    assert Dispositivo.autenticar(primero["totems"][0]) is None  # type: ignore[index]


def test_solo_en_desarrollo(tmp_path: Path) -> None:
    with override_settings(DEBUG=False), pytest.raises(CommandError, match="DEBUG"):
        call_command("preparar_carga", "--salida", str(tmp_path / "e.json"))
