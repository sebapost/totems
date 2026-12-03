"""Deja la base de las pruebas extremo a extremo (tests/e2e) en el estado de la demo.

Vacía la base y vuelve a cargar `cargar_demo`. Imprime en JSON los tokens de
los equipos, que las pruebas inyectan en el tótem y la pantalla.
"""

import json
from io import StringIO
from typing import Any

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connection

EQUIPOS = {"totem": "Tótem hall", "pantalla": "Pantalla laboratorio"}


def nombre_de_la_base() -> str:
    return str(connection.settings_dict["NAME"])


class Command(BaseCommand):
    help = "Vacía la base *_e2e y carga la demo (solo en desarrollo)."

    def handle(self, *args: Any, **opciones: Any) -> None:
        if not nombre_de_la_base().endswith("_e2e"):
            raise CommandError("preparar_e2e solo vacía una base cuyo nombre termina en _e2e.")
        if not settings.DEBUG:
            raise CommandError("preparar_e2e solo se ejecuta con DEBUG activo.")
        call_command("flush", interactive=False, verbosity=0)
        salida = StringIO()
        call_command("cargar_demo", stdout=salida)
        tokens = dict(
            linea.removeprefix("token ").split(": ", 1)
            for linea in salida.getvalue().splitlines()
            if linea.startswith("token ")
        )
        self.stdout.write(json.dumps({clave: tokens[nombre] for clave, nombre in EQUIPOS.items()}))
