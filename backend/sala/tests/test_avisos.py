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
from django.db import transaction

from config.asgi import application
from conftest import Escenario
from dispositivos.models import Dispositivo, TipoDispositivo
from sala.avisos import avisar_cambio, avisar_reconfiguracion
from sala.models import VistaSala

pytestmark = pytest.mark.django_db(transaction=True)

SUBPROTOCOLO = "turnos.dispositivo"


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
