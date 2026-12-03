"""preparar_e2e deja la base de las pruebas extremo a extremo en el estado de la demo.

Como vacía la base, se niega a correr fuera de una base `*_e2e`.
"""

import json
from io import StringIO

import pytest
from django.core.management import CommandError, call_command
from django.test import override_settings
from django.utils import timezone

from configuracion.management.commands import preparar_e2e
from configuracion.models import Servicio
from conftest import equipo, turno_en_cola
from turnos.models import Turno

pytestmark = pytest.mark.django_db


def preparar() -> dict[str, str]:
    salida = StringIO()
    with override_settings(DEBUG=True):
        call_command("preparar_e2e", stdout=salida)
    tokens: dict[str, str] = json.loads(salida.getvalue())
    return tokens


def test_se_niega_con_una_base_que_no_es_de_e2e() -> None:
    with override_settings(DEBUG=True), pytest.raises(CommandError, match="_e2e"):
        call_command("preparar_e2e", stdout=StringIO())


def test_se_niega_fuera_de_desarrollo(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(preparar_e2e, "nombre_de_la_base", lambda: "turnos_e2e")
    with override_settings(DEBUG=False), pytest.raises(CommandError, match="DEBUG"):
        call_command("preparar_e2e", stdout=StringIO())


@pytest.mark.django_db(transaction=True)
def test_vacia_la_base_y_entrega_tokens_que_funcionan(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(preparar_e2e, "nombre_de_la_base", lambda: "turnos_e2e")
    primera = preparar()

    turno_en_cola(Servicio.objects.get(prefijo="A"), timezone.now())

    tokens = preparar()

    assert not Turno.objects.exists()
    assert set(tokens) == {"totem", "pantalla"}
    assert tokens != primera
    assert equipo(tokens["totem"]).get("/api/totem/flujo/").status_code == 200
    assert equipo(tokens["pantalla"]).get("/api/pantalla/estado/").status_code == 200
