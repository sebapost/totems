"""Respalda la base completa en un archivo con fecha y hora (TD-03).

Se escribe primero un archivo temporal y se renombra al terminar: un respaldo
interrumpido nunca queda con nombre de respaldo. Con --conservar N se borran
los respaldos más antiguos del directorio y quedan los N más recientes.
"""

from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import connection
from django.utils import timezone

from respaldo import postgres
from turnos import reloj

PATRON = "turnos-*.dump"


class Command(BaseCommand):
    help = "Respalda datos, configuración y bitácora con pg_dump."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--directorio", required=True, type=Path)
        parser.add_argument("--conservar", type=int, help="Respaldos a conservar en el directorio.")

    def handle(self, *args: Any, directorio: Path, conservar: int | None, **opciones: Any) -> None:
        if conservar is not None and conservar < 1:
            raise CommandError("--conservar debe ser al menos 1.")
        directorio.mkdir(parents=True, exist_ok=True)
        nombre = f"turnos-{timezone.localtime(reloj.ahora()):%Y%m%d-%H%M%S}.dump"
        archivo, temporal = directorio / nombre, directorio / f".{nombre}.parcial"
        try:
            postgres.ejecutar(*postgres.comando_respaldo(connection.settings_dict, temporal))
        except postgres.FalloHerramienta as error:
            temporal.unlink(missing_ok=True)
            raise CommandError(str(error)) from error
        temporal.rename(archivo)
        if conservar is not None:
            for antiguo in sorted(directorio.glob(PATRON))[:-conservar]:
                antiguo.unlink()
        self.stdout.write(f"Respaldo: {archivo}")
