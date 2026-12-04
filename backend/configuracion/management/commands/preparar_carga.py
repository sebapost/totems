"""Prepara el escenario de la prueba de carga (PR-22, CP-02) en una base de prueba.

Usa el catálogo y el recorrido de cargar_demo: N ventanillas que atienden A y R
de la cola Laboratorio, un operador por ventanilla, tótems con el flujo del
hall y pantallas que muestran Laboratorio. Escribe en --salida las cuentas y
los tokens que usa `python -m carga`. Repetirlo deja el mismo escenario y
renueva los tokens. Solo funciona con DEBUG activo.
"""

import json
import secrets
from pathlib import Path
from typing import Any

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction

from accesos.models import AutorizacionPuesto, Rol
from accesos.roles import asignar_rol
from configuracion.management.commands.cargar_demo import FLUJO_HALL, _catalogo
from configuracion.models import Cola, Servicio, Ventanilla
from dispositivos.models import Dispositivo, TipoDispositivo, nuevo_token
from flujos.models import Flujo
from flujos.publicacion import publicar
from sala.models import VistaSala


class Command(BaseCommand):
    help = "Prepara cuentas, puestos y equipos para la prueba de carga (solo en desarrollo)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--salida", required=True, type=Path)
        parser.add_argument("--ventanillas", type=int, default=12)
        parser.add_argument("--totems", type=int, default=4)
        parser.add_argument("--pantallas", type=int, default=6)

    def handle(self, *args: Any, **opciones: Any) -> None:
        if not settings.DEBUG:
            raise CommandError("preparar_carga solo se ejecuta con DEBUG activo.")
        with transaction.atomic():
            _catalogo()
            supervisor = _cuenta("carga-sup", Rol.SUPERVISOR)
            operadores = [_operador(n) for n in range(1, opciones["ventanillas"] + 1)]
            flujo = _flujo(supervisor)
            totems = [
                _equipo(f"Carga tótem {n:02}", TipoDispositivo.TOTEM, flujo)
                for n in range(1, opciones["totems"] + 1)
            ]
            pantallas = [_pantalla(n) for n in range(1, opciones["pantallas"] + 1)]
        escenario = {
            "supervisor": supervisor,
            "operadores": operadores,
            "totems": totems,
            "pantallas": pantallas,
        }
        salida: Path = opciones["salida"]
        salida.write_text(json.dumps(escenario, indent=2))
        salida.chmod(0o600)
        self.stdout.write(f"Escenario de carga en {salida}")


def _cuenta(nombre: str, rol: Rol) -> dict[str, Any]:
    clave = secrets.token_urlsafe(16)
    usuario, _ = User.objects.get_or_create(username=nombre)
    usuario.set_password(clave)
    usuario.save()
    asignar_rol(usuario, rol)
    return {"usuario": nombre, "clave": clave}


def _operador(numero: int) -> dict[str, Any]:
    ventanilla, _ = Ventanilla.objects.update_or_create(
        nombre=f"C{numero:02}", defaults={"rotulo_publico": f"Caja {numero}"}
    )
    ventanilla.servicios.set(Servicio.objects.filter(prefijo__in=["A", "R"]))
    cuenta = _cuenta(f"carga-op{numero:02}", Rol.OPERADOR)
    usuario = User.objects.get(username=cuenta["usuario"])
    AutorizacionPuesto.objects.filter(usuario=usuario).exclude(ventanilla=ventanilla).delete()
    AutorizacionPuesto.objects.get_or_create(usuario=usuario, ventanilla=ventanilla)
    return {**cuenta, "ventanilla": ventanilla.pk}


def _flujo(supervisor: dict[str, Any]) -> Flujo:
    flujo, _ = Flujo.objects.update_or_create(nombre="Hall", defaults={"borrador": FLUJO_HALL})
    publicar(flujo.pk, User.objects.get(username=supervisor["usuario"]))
    return flujo


def _equipo(nombre: str, tipo: TipoDispositivo, flujo: Flujo | None = None) -> str:
    """Registra el equipo o renueva su token: solo vale el último escenario escrito."""
    token, huella = nuevo_token()
    Dispositivo.objects.update_or_create(
        nombre=nombre,
        defaults={"tipo": tipo, "huella_token": huella, "flujo": flujo, "activo": True},
    )
    return token


def _pantalla(numero: int) -> str:
    nombre = f"Carga pantalla {numero:02}"
    token = _equipo(nombre, TipoDispositivo.PANTALLA)
    vista, _ = VistaSala.objects.get_or_create(dispositivo=Dispositivo.objects.get(nombre=nombre))
    vista.colas.set(Cola.objects.filter(nombre="Laboratorio"))
    return token
