"""Cada cambio visible en la sala avisa a las pantallas de esa cola, tras confirmarse."""

import asyncio
from collections.abc import Callable
from typing import Any

import pytest
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from rest_framework.test import APIClient

from accesos.models import Rol
from accesos.puestos import elegir_puesto
from atencion import jornada, operacion
from atencion.transiciones import Accion
from conftest import CrearUsuario, Escenario, FijarHora, turno_en_cola
from dispositivos.models import Dispositivo, TipoDispositivo
from flujos.models import Flujo
from flujos.publicacion import publicar
from flujos.tests.test_definicion import flujo_valido
from sala.avisos import grupo_de_cola, grupo_de_dispositivo
from sala.models import VistaSala
from turnos import reloj
from turnos.tests.test_emision import RUTA_MUESTRAS, Totem

pytestmark = pytest.mark.django_db

Capturar = Callable[..., Any]


@pytest.fixture
def capa() -> Any:
    return get_channel_layer()


@pytest.fixture
def escucha_a(capa: Any, escenario: Escenario) -> Callable[[], list[Any]]:
    canal = async_to_sync(capa.new_channel)()
    async_to_sync(capa.group_add)(grupo_de_cola(escenario.servicio_a.cola_id), canal)

    def mensajes() -> list[Any]:
        recibidos = []
        while capa.channels.get(canal) and not capa.channels[canal].empty():
            recibidos.append(async_to_sync(capa.receive)(canal))
        return recibidos

    return mensajes


@pytest.fixture
def operador(escenario: Escenario, crear_usuario: CrearUsuario) -> User:
    jornada.abrir(crear_usuario("sup", Rol.SUPERVISOR))
    usuario = crear_usuario("op", Rol.OPERADOR, (escenario.v1,))
    elegir_puesto(usuario, escenario.v1.pk)
    return usuario


CAMBIO = {"type": "sala.cambio"}


def recibir(capa: Any, canal: str) -> Any:
    """Espera el aviso a lo más un segundo: si no llega, la prueba falla en vez de colgarse."""

    async def con_plazo() -> Any:
        return await asyncio.wait_for(capa.receive(canal), timeout=1)

    return async_to_sync(con_plazo)()


def test_asignar_y_cada_accion_avisan(
    escenario: Escenario,
    operador: User,
    escucha_a: Callable[[], list[Any]],
    django_capture_on_commit_callbacks: Capturar,
) -> None:
    turno = turno_en_cola(escenario.servicio_a, reloj.ahora())
    pasos: list[Callable[[], object]] = [
        lambda: operacion.solicitar_siguiente(operador),
        *(
            (lambda a=accion: operacion.actuar(operador, turno.pk, a))
            for accion in (Accion.LLAMAR, Accion.REPETIR, Accion.INICIAR, Accion.FINALIZAR)
        ),
    ]
    for paso in pasos:
        with django_capture_on_commit_callbacks(execute=True):
            paso()
        assert escucha_a() == [CAMBIO]


def test_una_accion_ya_aplicada_no_avisa(
    escenario: Escenario,
    operador: User,
    escucha_a: Callable[[], list[Any]],
    django_capture_on_commit_callbacks: Capturar,
) -> None:
    turno = turno_en_cola(escenario.servicio_a, reloj.ahora())
    operacion.solicitar_siguiente(operador)
    operacion.actuar(operador, turno.pk, Accion.LLAMAR)
    with django_capture_on_commit_callbacks(execute=True):
        operacion.actuar(operador, turno.pk, Accion.LLAMAR)
    assert escucha_a() == []


def test_la_emision_avisa(
    escenario: Escenario,
    hora: FijarHora,
    escucha_a: Callable[[], list[Any]],
    django_capture_on_commit_callbacks: Capturar,
) -> None:
    flujo = Flujo.objects.create(nombre="Hall", borrador=flujo_valido())
    publicar(flujo.pk, User.objects.create_superuser("admin"))
    totem = Totem("T1", flujo)
    with django_capture_on_commit_callbacks(execute=True):
        assert totem.emitir(RUTA_MUESTRAS, {"rut": "12.345.678-5"}).status_code == 201
    assert escucha_a() == [CAMBIO]


def test_guardar_la_vista_en_el_admin_reconfigura_la_pantalla(
    escenario: Escenario, capa: Any, django_capture_on_commit_callbacks: Capturar
) -> None:
    dispositivo, _ = Dispositivo.registrar("Sala A", TipoDispositivo.PANTALLA)
    canal = async_to_sync(capa.new_channel)()
    async_to_sync(capa.group_add)(grupo_de_dispositivo(dispositivo.pk), canal)
    admin = APIClient()
    admin.force_login(User.objects.create_superuser("admin"))

    with django_capture_on_commit_callbacks(execute=True):
        respuesta = admin.post(
            "/admin/sala/vistasala/add/",
            {
                "dispositivo": dispositivo.pk,
                "colas": [escenario.servicio_a.cola_id],
                "proximos": 3,
                "historial": 4,
            },
        )

    assert respuesta.status_code == 302, respuesta.content.decode()[:2000]
    assert list(VistaSala.objects.get().colas.all()) == [escenario.servicio_a.cola]
    assert recibir(capa, canal) == {"type": "sala.reconfigurada"}
    assert str(VistaSala.objects.get()) == "Sala A (Pantalla informativa)"


def test_un_totem_no_recibe_vista_de_sala(escenario: Escenario) -> None:
    totem, _ = Dispositivo.registrar("Tótem", TipoDispositivo.TOTEM)
    with pytest.raises(ValidationError) as error:
        VistaSala(dispositivo=totem).full_clean()
    assert set(error.value.message_dict) == {"dispositivo"}
