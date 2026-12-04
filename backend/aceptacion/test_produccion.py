"""Sin DEBUG, el servidor no arranca con valores de desarrollo (TD-04)."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parent.parent
CLAVE_BUENA = "k" * 20 + "una-clave-larga-y-variada-0123456789-XYZ"


def arrancar(**variables: str) -> subprocess.CompletedProcess[str]:
    entorno = {k: v for k, v in os.environ.items() if not k.startswith("TURNOS_")}
    return subprocess.run(
        [sys.executable, "manage.py", "check"],
        cwd=BACKEND,
        env={**entorno, **variables},
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize("clave", [None, "corta"])
def test_sin_debug_exige_una_clave_secreta_propia(clave: str | None) -> None:
    variables = {"TURNOS_DEBUG": "0"} | ({"TURNOS_SECRET_KEY": clave} if clave else {})
    resultado = arrancar(**variables)
    assert resultado.returncode != 0
    assert "TURNOS_SECRET_KEY" in resultado.stderr


def test_sin_debug_arranca_con_clave_propia() -> None:
    resultado = arrancar(TURNOS_DEBUG="0", TURNOS_SECRET_KEY=CLAVE_BUENA)
    assert resultado.returncode == 0, resultado.stderr


def test_en_desarrollo_no_hace_falta_clave() -> None:
    assert arrancar(TURNOS_DEBUG="1").returncode == 0


@pytest.mark.django_db
def test_la_documentacion_de_la_api_no_depende_de_internet() -> None:
    """PR-22: sin Internet todo funciona en la red interna, incluida /api/docs/."""
    import re

    from django.test import Client

    pagina = Client().get("/api/docs/").content.decode()
    externas = re.findall(r"https?://(?!localhost|127\.0\.0\.1)[^\"' ]+", pagina)
    assert externas == []


@pytest.mark.django_db
def test_un_error_500_queda_en_el_registro_con_su_traza() -> None:
    """Sin DEBUG, la traza va a stderr: journalctl -u turnos.service la muestra."""
    import io
    import logging
    from unittest import mock

    from django.test import Client

    from dispositivos.models import Dispositivo, TipoDispositivo
    from sala.models import VistaSala

    pantalla, token = Dispositivo.registrar("Pantalla 1", TipoDispositivo.PANTALLA)
    VistaSala.objects.create(dispositivo=pantalla)
    cliente = Client(raise_request_exception=False, HTTP_AUTHORIZATION=f"Dispositivo {token}")

    # El handler configurado escribe en stderr; aquí se lee lo que escribiría.
    (handler,) = [h for h in logging.getLogger().handlers if h.name == "stderr"]
    assert isinstance(handler, logging.StreamHandler)
    # Se cambia el stream sin setStream: este vacía el anterior, que bajo otros
    # ejecutores de pruebas (mutmut) puede estar ya cerrado.
    capturado = io.StringIO()
    with (
        mock.patch.object(handler, "stream", capturado),
        mock.patch("sala.api.estado_de", side_effect=RuntimeError("falla de prueba")),
    ):
        respuesta = cliente.get("/api/pantalla/estado/")

    assert respuesta.status_code == 500
    salida = capturado.getvalue()
    assert "Internal Server Error: /api/pantalla/estado/" in salida
    assert "RuntimeError: falla de prueba" in salida
