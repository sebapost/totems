"""Restaura un respaldo en una base vacía (TD-03, PR-15).

Por omisión se niega a tocar la base en uso: la demostración de la
recuperación se hace en otra base. Para recuperar el servidor real, detener
Uvicorn y usar --sobre-la-base-en-uso.
"""

from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import connection

from respaldo import postgres


class Command(BaseCommand):
    help = "Restaura un respaldo de `respaldar` en la base indicada, que queda reemplazada."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("archivo", type=Path)
        parser.add_argument("--base", required=True)
        parser.add_argument("--sobre-la-base-en-uso", action="store_true")

    def handle(
        self, *args: Any, archivo: Path, base: str, sobre_la_base_en_uso: bool, **opciones: Any
    ) -> None:
        datos = connection.settings_dict
        if base == datos["NAME"] and not sobre_la_base_en_uso:
            raise CommandError(
                f"{base} es la base en uso. Restaure en otra base o, con el servidor "
                "detenido, use --sobre-la-base-en-uso."
            )
        if not archivo.is_file():
            raise CommandError(f"No existe el respaldo {archivo}.")
        if base == datos["NAME"]:
            connection.close()
        postgres.crear_base_vacia(datos, base)
        try:
            postgres.ejecutar(*postgres.comando_restauracion(datos, base, archivo))
        except postgres.FalloHerramienta as error:
            raise CommandError(str(error)) from error
        self.stdout.write(f"Restaurado {archivo} en {base}.")
