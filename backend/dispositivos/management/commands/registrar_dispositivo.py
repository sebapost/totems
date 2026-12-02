from typing import Any

from django.core.management.base import BaseCommand, CommandParser

from dispositivos.models import Dispositivo, TipoDispositivo


class Command(BaseCommand):
    help = "Registra un tótem o una pantalla y muestra su token (solo esta vez)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("nombre")
        parser.add_argument("tipo", choices=TipoDispositivo.values)

    def handle(self, *args: Any, nombre: str, tipo: str, **opciones: Any) -> None:
        dispositivo, token = Dispositivo.registrar(nombre, TipoDispositivo(tipo))
        self.stdout.write(f"id: {dispositivo.pk}")
        self.stdout.write(f"token: {token}")
        self.stdout.write("Guarde el token en la configuración del equipo; no se vuelve a mostrar.")
