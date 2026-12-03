"""TD-30: la pantalla recibe un aviso tras cada cambio confirmado en sus colas.

Cada prueba corre como un guion asíncrono en un solo bucle de eventos; las
operaciones de base se ejecutan en un hilo, como en el servidor.
"""

from collections.abc import Callable, Coroutine
from typing import Any

import pytest
from asgiref.sync import async_to_sync
from channels.db import database_sync_to_async
from channels.testing.websocket import WebsocketCommunicator
from django.contrib.auth.models import User
from django.db import transaction

from accesos.models import AutorizacionPuesto, Rol
from accesos.puestos import elegir_puesto
from accesos.roles import asignar_rol
from atencion import jornada, operacion
from config.asgi import application
from conftest import Escenario, turno_en_cola
from dispositivos.models import Dispositivo, TipoDispositivo
from sala.avisos import avisar_cambio, avisar_reconfiguracion
from sala.models import VistaSala
from turnos import reloj
from turnos.models import EstadoTurno

pytestmark = pytest.mark.django_db(transaction=True)

SUBPROTOCOLO = "turnos.dispositivo"
REDIS_CAIDO = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {"hosts": ["redis://127.0.0.1:1/0"]},  # puerto sin servidor
    }
}


def pantalla(nombre: str, *colas: int) -> tuple[Dispositivo, str]:
    dispositivo, token = Dispositivo.registrar(nombre, TipoDispositivo.PANTALLA)
    VistaSala.objects.create(dispositivo=dispositivo).colas.set(colas)
    return dispositivo, token


def comunicador(*subprotocolos: str, origen: bytes = b"https://localhost") -> WebsocketCommunicator:
    return WebsocketCommunicator(
        application,
        "/ws/pantalla/",
        headers=[(b"origin", origen)],
        subprotocols=list(subprotocolos),
    )


def correr(guion: Callable[[], Coroutine[Any, Any, None]]) -> None:
    async_to_sync(guion)()


@database_sync_to_async
def confirmar(accion: Callable[[], None]) -> None:
    with transaction.atomic():
        accion()


@database_sync_to_async
def revertir(accion: Callable[[], None]) -> None:
    class Revertir(Exception):
        pass

    with pytest.raises(Revertir), transaction.atomic():
        accion()
        raise Revertir


def test_la_pantalla_recibe_solo_los_cambios_de_sus_colas(escenario: Escenario) -> None:
    cola_a, cola_b = escenario.servicio_a.cola_id, escenario.servicio_b.cola_id
    _, token = pantalla("Sala A", cola_a)

    async def guion() -> None:
        ws = comunicador(SUBPROTOCOLO, token)
        assert await ws.connect() == (True, SUBPROTOCOLO)
        await confirmar(lambda: avisar_cambio([cola_b]))
        assert await ws.receive_nothing(timeout=0.2)
        await confirmar(lambda: avisar_cambio([cola_a]))
        assert await ws.receive_json_from(timeout=1) == {"tipo": "cambio"}
        await ws.disconnect()

    correr(guion)


def test_sin_confirmar_no_se_avisa(escenario: Escenario) -> None:
    cola_a = escenario.servicio_a.cola_id
    _, token = pantalla("Sala A", cola_a)

    async def guion() -> None:
        ws = comunicador(SUBPROTOCOLO, token)
        await ws.connect()
        await revertir(lambda: avisar_cambio([cola_a]))
        assert await ws.receive_nothing(timeout=0.2)
        await ws.disconnect()

    correr(guion)


def test_reconfigurar_la_pantalla_la_obliga_a_reconectar(escenario: Escenario) -> None:
    dispositivo, token = pantalla("Sala A", escenario.servicio_a.cola_id)

    async def guion() -> None:
        ws = comunicador(SUBPROTOCOLO, token)
        await ws.connect()
        await confirmar(lambda: avisar_reconfiguracion(dispositivo.pk))
        assert await ws.receive_json_from(timeout=1) == {"tipo": "reconfigurada"}
        assert (await ws.receive_output(timeout=1))["type"] == "websocket.close"

    correr(guion)


def rechazada(*subprotocolos: str, origen: bytes = b"https://localhost") -> bool:
    resultado: list[bool] = []

    async def guion() -> None:
        conectado, _ = await comunicador(*subprotocolos, origen=origen).connect()
        resultado.append(not conectado)

    correr(guion)
    return resultado == [True]


@pytest.mark.parametrize("subprotocolos", [(), (SUBPROTOCOLO,), (SUBPROTOCOLO, "x"), ("otro", "x")])
def test_sin_token_valido_se_rechaza(escenario: Escenario, subprotocolos: tuple[str, ...]) -> None:
    assert rechazada(*subprotocolos)


def test_el_token_debe_ir_con_el_subprotocolo_propio(escenario: Escenario) -> None:
    _, token = pantalla("Sala A", escenario.servicio_a.cola_id)
    assert rechazada("otro", token)


def test_un_totem_no_se_conecta(escenario: Escenario) -> None:
    _, token = Dispositivo.registrar("Tótem", TipoDispositivo.TOTEM)
    assert rechazada(SUBPROTOCOLO, token)


def test_una_pantalla_revocada_no_se_conecta(escenario: Escenario) -> None:
    dispositivo, token = pantalla("Sala A", escenario.servicio_a.cola_id)
    Dispositivo.objects.filter(pk=dispositivo.pk).update(activo=False)
    assert rechazada(SUBPROTOCOLO, token)


def test_una_pantalla_sin_configurar_no_se_conecta(escenario: Escenario) -> None:
    _, token = Dispositivo.registrar("Pantalla nueva", TipoDispositivo.PANTALLA)
    assert rechazada(SUBPROTOCOLO, token)


def test_una_pagina_de_otro_origen_no_se_conecta(escenario: Escenario) -> None:
    _, token = pantalla("Sala A", escenario.servicio_a.cola_id)
    assert rechazada(SUBPROTOCOLO, token, origen=b"https://otro.example")


def test_si_redis_falla_la_operacion_igual_se_confirma(
    escenario: Escenario, settings: Any, caplog: pytest.LogCaptureFixture
) -> None:
    """El aviso es accesorio: el estado ya quedó en PostgreSQL y la pantalla se pone al día."""
    settings.CHANNEL_LAYERS = REDIS_CAIDO
    sup = User.objects.create_superuser("sup")
    asignar_rol(sup, Rol.SUPERVISOR)
    jornada.abrir(sup)
    operador = User.objects.create_user("op")
    asignar_rol(operador, Rol.OPERADOR)
    AutorizacionPuesto.objects.create(usuario=operador, ventanilla=escenario.v1)
    elegir_puesto(operador, escenario.v1.pk)
    turno = turno_en_cola(escenario.servicio_a, reloj.ahora())

    operacion.solicitar_siguiente(operador)

    turno.refresh_from_db()
    assert turno.estado == EstadoTurno.ASIGNADO
    assert "on_commit" in caplog.text


def test_reconfigurar_una_pantalla_sin_redis_no_falla(
    escenario: Escenario, settings: Any, caplog: pytest.LogCaptureFixture
) -> None:
    settings.CHANNEL_LAYERS = REDIS_CAIDO
    dispositivo, _ = pantalla("Sala A", escenario.servicio_a.cola_id)
    with transaction.atomic():
        avisar_reconfiguracion(dispositivo.pk)
    assert "on_commit" in caplog.text


def test_conectarse_registra_la_comunicacion_de_la_pantalla(escenario: Escenario) -> None:
    dispositivo, token = pantalla("Sala A", escenario.servicio_a.cola_id)

    async def guion() -> None:
        ws = comunicador(SUBPROTOCOLO, token)
        assert (await ws.connect())[0]
        await ws.disconnect()

    correr(guion)
    dispositivo.refresh_from_db()
    assert dispositivo.ultima_comunicacion is not None
