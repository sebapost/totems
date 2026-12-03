"""Datos sintéticos comunes a las pruebas (escenario base de la sección 16 de la EETT).

V1 y V2 atienden el servicio A; V3 atiende solo el servicio B.
"""

import threading
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import datetime, time
from typing import TYPE_CHECKING, Any
from zoneinfo import ZoneInfo

import pytest
from django.contrib.auth.models import User
from django.db import connection
from pytest_django.fixtures import Settings
from rest_framework.test import APIClient

from accesos.models import AutorizacionPuesto, Rol
from accesos.roles import asignar_rol
from atencion import jornada
from configuracion.models import Cola, Servicio, Ventanilla
from dispositivos.models import Dispositivo, TipoDispositivo
from flujos.models import Flujo
from flujos.publicacion import publicar
from flujos.tests.test_definicion import flujo_valido
from turnos import reloj
from turnos.models import Turno

if TYPE_CHECKING:
    from rest_framework.response import _MonkeyPatchedResponse as Respuesta

CLAVE = "clave-de-prueba-123"


@pytest.fixture(autouse=True)
def capa_en_memoria(settings: Settings) -> None:
    """Las pruebas no dependen de Redis: los avisos viajan por una capa en memoria."""
    settings.CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}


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


def turno_en_cola(
    servicio: Servicio,
    emitido_en: datetime,
    ventanilla_fija: Ventanilla | None = None,
    preferencial: bool = False,
) -> Turno:
    """Turno pendiente sin pasar por el tótem, para probar la atención con horas exactas."""
    from flujos.models import VersionFlujo

    totem, _ = Dispositivo.objects.get_or_create(
        nombre="Tótem de prueba", defaults={"tipo": TipoDispositivo.TOTEM, "huella_token": "0" * 64}
    )
    flujo, _ = Flujo.objects.get_or_create(nombre="Prueba", defaults={"borrador": {}})
    version, _ = VersionFlujo.objects.get_or_create(
        flujo=flujo, numero=1, defaults={"definicion": {}}
    )
    numero = Turno.objects.filter(servicio=servicio).count() + 1
    return Turno.objects.create(
        codigo=f"{servicio.prefijo}{numero:03d}",
        servicio=servicio,
        cola=servicio.cola,
        ventanilla_fija=ventanilla_fija,
        preferencial=preferencial,
        emitido_en=emitido_en,
        dia=emitido_en.date(),
        numero=numero,
        dispositivo=totem,
        clave_emision=uuid.uuid4(),
        version_flujo=version,
    )


def a_las(horas: int, minutos: int, segundos: int = 0) -> datetime:
    return datetime(2026, 12, 2, horas, minutos, segundos, tzinfo=SANTIAGO)


class Operador:
    """Operador con sesión y puesto en uso, como en la SPA de ventanilla."""

    def __init__(self, crear_usuario: CrearUsuario, nombre: str, puesto: Ventanilla) -> None:
        self.usuario = crear_usuario(nombre, Rol.OPERADOR, (puesto,))
        self.puesto = puesto
        self.cliente = sesion(self.usuario)
        assert (
            self.cliente.put("/api/operador/puesto/", {"ventanilla": puesto.pk}).status_code == 200
        )

    def panel(self) -> dict[str, Any]:
        respuesta = self.cliente.get("/api/operador/atencion/")
        assert respuesta.status_code == 200, respuesta.content
        datos: dict[str, Any] = respuesta.json()
        return datos

    def siguiente(self) -> "Respuesta":
        return self.cliente.post("/api/operador/atencion/siguiente/")

    def turno_siguiente(self) -> str | None:
        respuesta = self.siguiente()
        assert respuesta.status_code == 200, respuesta.content
        turno = respuesta.json()["turno"]
        return None if turno is None else str(turno["codigo"])

    def accion(self, accion: str, turno: Turno) -> "Respuesta":
        return self.cliente.post(f"/api/operador/atencion/{accion}/", {"turno": turno.pk})


@pytest.fixture
def abierta(crear_usuario: CrearUsuario) -> None:
    jornada.abrir(crear_usuario("sup", Rol.SUPERVISOR))


@pytest.fixture
def op1(escenario: Escenario, crear_usuario: CrearUsuario, abierta: None) -> Operador:
    return Operador(crear_usuario, "op1", escenario.v1)


@pytest.fixture
def op2(escenario: Escenario, crear_usuario: CrearUsuario, abierta: None) -> Operador:
    return Operador(crear_usuario, "op2", escenario.v2)


@pytest.fixture
def op3(escenario: Escenario, crear_usuario: CrearUsuario, abierta: None) -> Operador:
    return Operador(crear_usuario, "op3", escenario.v3)


# Tótem de prueba con el flujo válido de flujos/tests/test_definicion.py.
RUTA_FARMACIA = ["farmacia"]
RUTA_MUESTRAS = ["lab", "muestras", "general"]
RUTA_V1 = ["lab", "muestras", "v1"]
RUT = {"rut": "12.345.678-5"}


class Totem:
    def __init__(self, nombre: str, flujo: Flujo) -> None:
        self.dispositivo, token = Dispositivo.registrar(nombre, TipoDispositivo.TOTEM)
        self.dispositivo.flujo = flujo
        self.dispositivo.save()
        self.cliente = equipo(token)

    def version(self) -> int:
        version: int = self.cliente.get("/api/totem/flujo/").json()["version"]
        return version

    def emitir(
        self,
        ruta: list[str],
        datos: dict[str, str] | None = None,
        clave: str | None = None,
        version: int | None = None,
    ) -> "Respuesta":
        cuerpo: dict[str, Any] = {
            "clave": clave or str(uuid.uuid4()),
            "version": version or self.version(),
            "ruta": ruta,
            "datos": datos or {},
        }
        return self.cliente.post("/api/totem/emisiones/", cuerpo, format="json")


@pytest.fixture
def admin_user(db: None) -> User:  # reemplaza el de pytest-django: sin correo
    return User.objects.create_superuser("admin", password="x")


@pytest.fixture
def flujo(escenario: Escenario, admin_user: User) -> Flujo:
    flujo = Flujo.objects.create(nombre="Hall", borrador=flujo_valido())
    publicar(flujo.pk, admin_user)
    return flujo


@pytest.fixture
def totem(flujo: Flujo, hora: FijarHora) -> Totem:
    return Totem("Tótem hall", flujo)
