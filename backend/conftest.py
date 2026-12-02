"""Datos sintéticos comunes a las pruebas (escenario base de la sección 16 de la EETT).

V1 y V2 atienden el servicio A; V3 atiende solo el servicio B.
"""

import threading
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import datetime, time
from zoneinfo import ZoneInfo

import pytest
from django.contrib.auth.models import User
from django.db import connection
from rest_framework.test import APIClient

from accesos.models import AutorizacionPuesto, Rol
from accesos.roles import asignar_rol
from configuracion.models import Cola, Servicio, Ventanilla
from turnos import reloj

CLAVE = "clave-de-prueba-123"


@dataclass(frozen=True)
class Escenario:
    servicio_a: Servicio
    servicio_b: Servicio
    v1: Ventanilla
    v2: Ventanilla
    v3: Ventanilla


@pytest.fixture
def escenario(db: None) -> Escenario:
    def servicio(prefijo: str) -> Servicio:
        return Servicio.objects.create(
            nombre_publico=f"Servicio {prefijo}",
            prefijo=prefijo,
            cola=Cola.objects.create(nombre=f"Cola {prefijo}"),
            hora_apertura=time(8, 0),
            hora_cierre=time(17, 0),
        )

    a, b = servicio("A"), servicio("B")
    v1, v2, v3 = (
        Ventanilla.objects.create(nombre=n, rotulo_publico=f"Ventanilla {n[1]}")
        for n in ("V1", "V2", "V3")
    )
    v1.servicios.add(a)
    v2.servicios.add(a)
    v3.servicios.add(b)
    return Escenario(a, b, v1, v2, v3)


CrearUsuario = Callable[..., User]


@pytest.fixture
def crear_usuario(db: None) -> CrearUsuario:
    def crear(
        nombre: str, rol: Rol | None = Rol.OPERADOR, puestos: tuple[Ventanilla, ...] = ()
    ) -> User:
        usuario = User.objects.create_user(nombre, password=CLAVE)
        if rol is not None:
            asignar_rol(usuario, rol)
        for ventanilla in puestos:
            AutorizacionPuesto.objects.create(usuario=usuario, ventanilla=ventanilla)
        return usuario

    return crear


@pytest.fixture
def cliente() -> APIClient:
    return APIClient()


def sesion(usuario: User) -> APIClient:
    """Cliente con la sesión iniciada por la API de login, como lo haría la SPA."""
    cliente = APIClient()
    respuesta = cliente.post(
        "/api/auth/login/", {"username": usuario.username, "password": CLAVE}, format="json"
    )
    assert respuesta.status_code == 200, respuesta.content
    return cliente


def equipo(token: str) -> APIClient:
    """Cliente que se identifica como tótem o pantalla, como lo hará su SPA."""
    cliente = APIClient()
    cliente.credentials(HTTP_AUTHORIZATION=f"Dispositivo {token}")
    return cliente


SANTIAGO = ZoneInfo("America/Santiago")
FijarHora = Callable[[int, int, int], None]


@pytest.fixture
def hora(monkeypatch: pytest.MonkeyPatch) -> Iterator[FijarHora]:
    """Reloj controlado. Por omisión, 2 de diciembre a las 10:00 en Santiago."""
    actual = [datetime(2026, 12, 2, 10, 0, tzinfo=SANTIAGO)]
    monkeypatch.setattr(reloj, "ahora", lambda: actual[0])

    def fijar(dia: int, horas: int, minutos: int) -> None:
        actual[0] = datetime(2026, 12, dia, horas, minutos, tzinfo=SANTIAGO)

    yield fijar


def simultaneamente[R](acciones: list[Callable[[], R]]) -> list[R]:
    """Ejecuta las acciones en hilos que parten a la vez, cada uno con su conexión."""
    barrera = threading.Barrier(len(acciones))
    resultados: list[R] = []

    def correr(accion: Callable[[], R]) -> None:
        barrera.wait()
        try:
            resultados.append(accion())
        finally:
            connection.close()

    hilos = [threading.Thread(target=correr, args=(a,)) for a in acciones]
    for hilo in hilos:
        hilo.start()
    for hilo in hilos:
        hilo.join()
    return resultados
