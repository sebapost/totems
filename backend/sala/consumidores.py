"""WebSocket de la pantalla. Se identifica con su token como subprotocolo.

El navegador no permite encabezados en un WebSocket; el subprotocolo evita
poner el token en la URL, donde quedaría en los registros del proxy.
"""

from typing import Any

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from dispositivos.models import Dispositivo, TipoDispositivo
from sala.avisos import grupo_de_cola, grupo_de_dispositivo
from sala.models import VistaSala

SUBPROTOCOLO = "turnos.dispositivo"


def _grupos_de(token: str) -> list[str] | None:
    dispositivo = Dispositivo.autenticar(token)
    if dispositivo is None or dispositivo.tipo != TipoDispositivo.PANTALLA:
        return None
    vista = VistaSala.objects.filter(dispositivo=dispositivo).first()
    if vista is None:
        return None
    colas = vista.colas.values_list("pk", flat=True)
    return [grupo_de_dispositivo(dispositivo.pk), *(grupo_de_cola(c) for c in colas)]


class PantallaConsumer(AsyncJsonWebsocketConsumer):
    grupos: list[str]

    async def connect(self) -> None:
        self.grupos = []
        subprotocolos = list(self.scope.get("subprotocols", []))
        if len(subprotocolos) != 2 or subprotocolos[0] != SUBPROTOCOLO:
            await self.close()
            return
        grupos = await database_sync_to_async(_grupos_de)(subprotocolos[1])
        if grupos is None:
            await self.close()
            return
        self.grupos = grupos
        for grupo in grupos:
            await self.channel_layer.group_add(grupo, self.channel_name)
        await self.accept(subprotocol=SUBPROTOCOLO)

    async def disconnect(self, code: int) -> None:
        for grupo in self.grupos:
            await self.channel_layer.group_discard(grupo, self.channel_name)

    async def sala_cambio(self, mensaje: dict[str, Any]) -> None:
        await self.send_json({"tipo": "cambio"})

    async def sala_reconfigurada(self, mensaje: dict[str, Any]) -> None:
        await self.send_json({"tipo": "reconfigurada"})
        await self.close()
