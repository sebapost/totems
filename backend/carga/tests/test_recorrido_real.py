"""La herramienta de carga completa contra un servidor real (HTTP y WebSocket).

Cubre los actores de red, que las pruebas unitarias no ejecutan: tótems,
operadores y pantallas corren unos segundos, la cola se drena y no hay
problemas de consistencia.
"""

import argparse
import asyncio
import tempfile
from pathlib import Path
from typing import Any

from channels.testing import ChannelsLiveServerTestCase
from django.conf import settings
from django.core.management import call_command
from django.test import override_settings

from carga.__main__ import correr


class TestCargaContraUnServidorReal(ChannelsLiveServerTestCase):
    serve_static = False
    _prueba_anterior: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        # pytest-django ya renombró la base (test_turnos); sin esto, el servidor de
        # Channels le antepone otro "test_" y se conecta a una base distinta.
        base: dict[str, Any] = settings.DATABASES["default"]
        cls._prueba_anterior = dict(base.get("TEST", {}))
        base["TEST"] = {**cls._prueba_anterior, "NAME": base["NAME"]}
        super().setUpClass()

    @classmethod
    def tearDownClass(cls) -> None:
        super().tearDownClass()
        base: dict[str, Any] = settings.DATABASES["default"]
        base["TEST"] = cls._prueba_anterior

    def test_un_recorrido_breve_queda_consistente(self) -> None:
        with tempfile.TemporaryDirectory() as carpeta:
            escenario = Path(carpeta) / "escenario.json"
            with override_settings(DEBUG=True):
                call_command(
                    "preparar_carga", salida=escenario, ventanillas=2, totems=1, pantallas=1
                )
            opciones = argparse.Namespace(
                escenario=escenario, url=self.live_server_url, duracion=3, emision=0.4, atencion=0
            )
            resultado = asyncio.run(correr(opciones))

        self.assertEqual(resultado["problemas"], [])
        self.assertGreater(resultado["emitidos"], 0)
        self.assertEqual(resultado["atendidos"], resultado["emitidos"])
        operaciones = resultado["operaciones"]
        for nombre in ("emision", "siguiente", "llamar", "iniciar", "finalizar", "llamado_visible"):
            self.assertGreater(operaciones[nombre]["n"], 0, nombre)
            self.assertEqual(operaciones[nombre]["errores"], 0, nombre)
        self.assertEqual(resultado["llamados_no_vistos"], 0)
