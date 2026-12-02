"""Datos sintéticos comunes a las pruebas (escenario base de la sección 16 de la EETT).

V1 y V2 atienden el servicio A; V3 atiende solo el servicio B.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import time

import pytest
from django.contrib.auth.models import User
from rest_framework.test import APIClient

from accesos.models import AutorizacionPuesto, Rol
from accesos.roles import asignar_rol
from configuracion.models import Cola, Servicio, Ventanilla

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
