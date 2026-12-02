"""Carga datos sintéticos para recorrer el sistema en desarrollo.

Reproduce el escenario de la sección 16 de la EETT: V1 y V2 atienden A, V3
atiende solo B. Agrega R, que comparte la cola Laboratorio con A, y un recorrido
publicado para el Tótem hall. Los servicios atienden todo el día.
Se puede ejecutar varias veces: deja siempre el mismo estado y no regenera
los tokens de los equipos ya registrados. Solo funciona con DEBUG activo.

Todas las cuentas de demostración usan CLAVE_DEMO.
"""

from datetime import time
from typing import Any

from django.conf import settings
from django.contrib.auth.models import Permission, User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accesos.models import AutorizacionPuesto, Rol
from accesos.roles import asignar_rol
from configuracion.models import Cola, Servicio, Ventanilla
from dispositivos.models import Dispositivo, TipoDispositivo
from flujos.models import Flujo
from flujos.publicacion import publicar
from sala.models import VistaSala

CLAVE_DEMO = "demo-turnos-2026"

COLAS = {
    "Laboratorio": [("A", "Toma de muestras"), ("R", "Entrega de resultados")],
    "Farmacia": [("B", "Farmacia")],
}
VENTANILLAS = {
    "V1": ("Ventanilla 1", ("A", "R")),
    "V2": ("Ventanilla 2", ("A", "R")),
    "V3": ("Ventanilla 3", ("B",)),
}
CUENTAS = {
    "operador1": (Rol.OPERADOR, ("V1", "V2")),
    "operador2": (Rol.OPERADOR, ("V2",)),
    "operador3": (Rol.OPERADOR, ("V3",)),
    "supervisor1": (Rol.SUPERVISOR, ()),
    "admin-demo": (Rol.ADMINISTRADOR, ()),
}
OPERADOR_QUE_ABRE = "operador1"
EQUIPOS = {"Tótem hall": TipoDispositivo.TOTEM, "Pantalla laboratorio": TipoDispositivo.PANTALLA}

# Recorrido del Tótem hall: categoría con RUT y botón directo (CP-05).
FLUJO_HALL: dict[str, Any] = {
    "inicio": "inicio",
    "inactividad_segundos": 60,
    "pantallas": [
        {
            "id": "inicio",
            "titulo": "¿Qué necesita?",
            "botones": [
                {"id": "lab", "texto": "Laboratorio", "ir_a": "lab"},
                {"id": "farmacia", "texto": "Farmacia", "emitir": {"servicio": "B"}},
            ],
        },
        {
            "id": "lab",
            "titulo": "Laboratorio",
            "botones": [
                {"id": "muestras", "texto": "Toma de muestras", "ir_a": "rut"},
                {"id": "resultados", "texto": "Entrega de resultados", "emitir": {"servicio": "R"}},
            ],
        },
        {
            "id": "rut",
            "titulo": "Identificación",
            "campos": [
                {"id": "rut", "tipo": "rut", "etiqueta": "Ingrese su RUT", "obligatorio": True}
            ],
            "botones": [
                {"id": "general", "texto": "Toma de muestras", "emitir": {"servicio": "A"}},
                {
                    "id": "v1",
                    "texto": "Toma de muestras en Ventanilla 1",
                    "emitir": {"servicio": "A", "ventanilla": "V1"},
                },
            ],
        },
    ],
}


class Command(BaseCommand):
    help = "Carga datos de demostración (solo en desarrollo)."

    def handle(self, *args: Any, **opciones: Any) -> None:
        if not settings.DEBUG:
            raise CommandError("cargar_demo solo se ejecuta con DEBUG activo.")
        with transaction.atomic():
            _catalogo()
            _cuentas()
            tokens = _equipos()
            _flujo()
            _vista_de_sala()
        self.stdout.write(f"Demo cargada. Clave de las cuentas: ver CLAVE_DEMO en {__file__}")
        for nombre, token in tokens.items():
            self.stdout.write(f"token {nombre}: {token}")


def _catalogo() -> None:
    for nombre_cola, servicios in COLAS.items():
        cola, _ = Cola.objects.get_or_create(nombre=nombre_cola)
        for prefijo, nombre in servicios:
            Servicio.objects.update_or_create(
                prefijo=prefijo,
                defaults={
                    "nombre_publico": nombre,
                    "cola": cola,
                    "habilitado": True,
                    "hora_apertura": time(0, 0),
                    "hora_cierre": time(23, 59, 59),
                },
            )
    for nombre, (rotulo, prefijos) in VENTANILLAS.items():
        ventanilla, _ = Ventanilla.objects.update_or_create(
            nombre=nombre, defaults={"rotulo_publico": rotulo}
        )
        ventanilla.servicios.set(Servicio.objects.filter(prefijo__in=prefijos))


def _cuentas() -> None:
    for nombre, (rol, puestos) in CUENTAS.items():
        usuario, _ = User.objects.get_or_create(username=nombre)
        usuario.set_password(CLAVE_DEMO)
        usuario.is_staff = usuario.is_superuser = rol is Rol.ADMINISTRADOR
        usuario.save()
        asignar_rol(usuario, rol)
        for ventanilla in Ventanilla.objects.filter(nombre__in=puestos):
            AutorizacionPuesto.objects.get_or_create(usuario=usuario, ventanilla=ventanilla)
    # Operador con el permiso de abrir la jornada desde su ventanilla (sección 3).
    User.objects.get(username=OPERADOR_QUE_ABRE).user_permissions.add(
        Permission.objects.get(codename="abrir_jornada")
    )


def _equipos() -> dict[str, str]:
    """Registra los equipos que falten y devuelve solo los tokens nuevos."""
    tokens = {}
    for nombre, tipo in EQUIPOS.items():
        if not Dispositivo.objects.filter(nombre=nombre).exists():
            _, tokens[nombre] = Dispositivo.registrar(nombre, tipo)
    return tokens


def _flujo() -> None:
    """Publica el recorrido del hall (sin versión nueva si no cambió) y lo asigna al tótem."""
    flujo, _ = Flujo.objects.update_or_create(nombre="Hall", defaults={"borrador": FLUJO_HALL})
    publicar(flujo.pk, User.objects.get(username="admin-demo"))
    Dispositivo.objects.filter(nombre="Tótem hall").update(flujo=flujo)


def _vista_de_sala() -> None:
    """La pantalla del laboratorio muestra la cola Laboratorio."""
    pantalla = Dispositivo.objects.get(nombre="Pantalla laboratorio")
    vista, _ = VistaSala.objects.get_or_create(dispositivo=pantalla)
    vista.colas.set(Cola.objects.filter(nombre="Laboratorio"))
