"""Avisos a las pantallas por Channels (sección 19, regla 3).

El aviso sale solo después de confirmar la transacción y no lleva datos: la
pantalla vuelve a consultar su estado por REST. Si Redis falla, la operación ya
confirmada no se revierte (on_commit robusto) y la pantalla se pone al día en
su siguiente consulta o reconexión.
"""

from collections.abc import Iterable

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction


def grupo_de_cola(cola_id: int) -> str:
    return f"cola.{cola_id}"


def grupo_de_dispositivo(dispositivo_id: int) -> str:
    return f"dispositivo.{dispositivo_id}"


def _enviar(grupos: list[str], tipo: str) -> None:
    capa = get_channel_layer()
    assert capa is not None, "CHANNEL_LAYERS no está configurado"
    for grupo in grupos:
        async_to_sync(capa.group_send)(grupo, {"type": tipo})


def avisar_cambio(cola_ids: Iterable[int]) -> None:
    grupos = [grupo_de_cola(c) for c in sorted(set(cola_ids))]
    transaction.on_commit(lambda: _enviar(grupos, "sala.cambio"), robust=True)


def avisar_reconfiguracion(dispositivo_id: int) -> None:
    grupos = [grupo_de_dispositivo(dispositivo_id)]
    transaction.on_commit(lambda: _enviar(grupos, "sala.reconfigurada"), robust=True)
