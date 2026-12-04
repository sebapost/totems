"""Actores de la prueba de carga: tótems, operadores y pantallas contra un servidor real.

Cada actor usa la API igual que su SPA. El servidor se trata como si estuviera
detrás de Caddy (X-Forwarded-Proto: https), así corre sin DEBUG, con cookies
seguras y la validación CSRF de producción.
"""

import asyncio
import json
import random
import time
import uuid
from collections.abc import Awaitable
from dataclasses import dataclass, field
from typing import Any

import httpx
import websockets
from websockets.typing import Origin, Subprotocol

from carga.metricas import Medicion
from pacientes.rut import digito_verificador


@dataclass
class Ritmo:
    """Segundos medios entre emisiones por tótem y de atención por turno."""

    emision: float
    atencion: float
    espera_sin_turnos: float = 0.5


@dataclass
class Registro:
    medicion: Medicion = field(default_factory=Medicion)
    emitidos: list[str] = field(default_factory=list)
    atendidos: list[str] = field(default_factory=list)
    llamado_en: dict[str, float] = field(default_factory=dict)
    vistos: set[tuple[int, str]] = field(default_factory=set)
    # Fases: los tótems paran; los operadores drenan la cola; las pantallas cierran.
    emision_terminada: asyncio.Event = field(default_factory=asyncio.Event)
    atencion_terminada: asyncio.Event = field(default_factory=asyncio.Event)


def rut_aleatorio() -> str:
    cuerpo = random.randint(5_000_000, 25_000_000)
    return f"{cuerpo}-{digito_verificador(cuerpo)}"


def ruta_aleatoria() -> tuple[list[str], dict[str, str]]:
    """Siete de cada diez retiran resultados (R); el resto toma muestras con RUT (A)."""
    if random.random() < 0.7:
        return ["lab", "resultados"], {}
    return ["lab", "muestras", "general"], {"rut": rut_aleatorio()}


class Servidor:
    def __init__(self, url: str) -> None:
        self.url = url.rstrip("/")
        self.origen = "https://" + self.url.split("://", 1)[1]

    def cliente(self, **encabezados: str) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self.url,
            timeout=30,
            headers={"X-Forwarded-Proto": "https", "Origin": self.origen, **encabezados},
        )


async def medir(
    registro: Registro, operacion: str, pedido: Awaitable[httpx.Response]
) -> httpx.Response | None:
    """Mide la operación; las respuestas de error y las excepciones cuentan como error.

    El pedido empieza al esperarlo, así que crearlo antes no altera la medición.
    """
    inicio = time.monotonic()
    try:
        respuesta = await pedido
    except httpx.HTTPError as error:
        registro.medicion.error(operacion, type(error).__name__)
        return None
    if respuesta.status_code >= 400:
        registro.medicion.error(operacion, str(respuesta.status_code))
        return None
    registro.medicion.tiempo(operacion, time.monotonic() - inicio)
    return respuesta


async def totem(servidor: Servidor, token: str, ritmo: Ritmo, fin: float, r: Registro) -> None:
    async with servidor.cliente(Authorization=f"Dispositivo {token}") as http:
        flujo = await medir(r, "flujo", http.get("/api/totem/flujo/"))
        if flujo is None:
            return
        version = flujo.json()["version"]
        while time.monotonic() < fin:
            await asyncio.sleep(random.expovariate(1 / ritmo.emision))
            ruta, datos = ruta_aleatoria()
            pedido = {"clave": str(uuid.uuid4()), "version": version, "ruta": ruta, "datos": datos}
            respuesta = await medir(r, "emision", http.post("/api/totem/emisiones/", json=pedido))
            if respuesta is not None:
                r.emitidos.append(respuesta.json()["codigo"])


async def iniciar_sesion(http: httpx.AsyncClient, usuario: str, clave: str) -> None:
    """Como la SPA de ventanilla: pide el CSRF, entra y guarda las cookies a mano.

    Las cookies llevan Secure; el cliente no las enviaría sobre HTTP local.
    """
    csrf = (await http.get("/api/auth/csrf/")).cookies["csrftoken"]
    entrada = await http.post(
        "/api/auth/login/",
        json={"username": usuario, "password": clave},
        headers={"X-CSRFToken": csrf, "Cookie": f"csrftoken={csrf}"},
    )
    entrada.raise_for_status()
    csrf = entrada.cookies.get("csrftoken") or csrf  # Django lo rota al entrar
    http.headers["Cookie"] = f"csrftoken={csrf}; sessionid={entrada.cookies['sessionid']}"
    http.headers["X-CSRFToken"] = csrf


async def operador(servidor: Servidor, cuenta: dict[str, Any], ritmo: Ritmo, r: Registro) -> None:
    """Atiende hasta que los tótems terminan y la cola queda vacía."""
    async with servidor.cliente() as http:
        await iniciar_sesion(http, cuenta["usuario"], cuenta["clave"])
        await http.put("/api/operador/puesto/", json={"ventanilla": cuenta["ventanilla"]})
        while True:
            terminaron = r.emision_terminada.is_set()  # antes de pedir: no se pierde un turno
            panel = await medir(r, "siguiente", http.post("/api/operador/atencion/siguiente/"))
            turno = panel.json()["turno"] if panel is not None else None
            if turno is not None:
                await atender(http, turno, ritmo, r)
            elif terminaron:
                return
            else:
                await asyncio.sleep(ritmo.espera_sin_turnos)


CICLO = ["llamar", "iniciar", "finalizar"]
# Acción siguiente según el estado en que quedó el turno del puesto.
_RETOMA = {"asignado": 0, "llamado": 1, "en_atencion": 2}


def pasos_desde(estado: str) -> list[str]:
    """Lo que falta para terminar un turno en curso; un puesto puede retomarlo."""
    if estado not in _RETOMA:
        raise ValueError(f"turno no está en curso: {estado}")
    return CICLO[_RETOMA[estado] :]


async def atender(
    http: httpx.AsyncClient, turno: dict[str, Any], ritmo: Ritmo, r: Registro
) -> None:
    """Termina el turno; si una acción falla, siguiente lo devuelve y se retoma."""
    for paso in pasos_desde(turno["estado"]):
        if paso == "llamar":
            r.llamado_en[turno["codigo"]] = time.monotonic()
        if paso == "finalizar" and ritmo.atencion:
            await asyncio.sleep(random.expovariate(1 / ritmo.atencion))
        pedido = http.post(f"/api/operador/atencion/{paso}/", json={"turno": turno["id"]})
        if await medir(r, paso, pedido) is None:
            return
    r.atendidos.append(turno["codigo"])


async def pantalla(servidor: Servidor, numero: int, token: str, r: Registro) -> None:
    """Como la SPA de pantalla: consulta el estado al conectar y con cada aviso.

    Un llamado cuenta como visto al aparecer vigente o en el historial.
    """
    async with servidor.cliente(Authorization=f"Dispositivo {token}") as http:

        async def consultar() -> None:
            respuesta = await medir(r, "estado_pantalla", http.get("/api/pantalla/estado/"))
            if respuesta is None:
                return
            ahora = time.monotonic()
            estado = respuesta.json()
            for llamado in [*estado["llamados"], *estado["historial"]]:
                codigo = llamado["codigo"]
                if codigo in r.llamado_en and (numero, codigo) not in r.vistos:
                    r.vistos.add((numero, codigo))
                    r.medicion.tiempo("llamado_visible", ahora - r.llamado_en[codigo])

        url = "ws" + servidor.url.removeprefix("http") + "/ws/pantalla/"
        async with websockets.connect(
            url,
            subprotocols=[Subprotocol("turnos.dispositivo"), Subprotocol(token)],
            origin=Origin(servidor.origen),
        ) as socket:
            consultas = {asyncio.create_task(consultar())}
            cierre = asyncio.create_task(_un_segundo_despues(r.atencion_terminada))
            while True:
                recibir = asyncio.create_task(socket.recv())
                await asyncio.wait({recibir, cierre}, return_when=asyncio.FIRST_COMPLETED)
                if cierre.done():
                    recibir.cancel()
                    break
                if json.loads(recibir.result()).get("tipo") == "cambio":
                    consultas.add(asyncio.create_task(consultar()))
            await asyncio.gather(*consultas)


async def _un_segundo_despues(evento: asyncio.Event) -> None:
    """Margen para que las pantallas reciban los avisos de las últimas atenciones."""
    await evento.wait()
    await asyncio.sleep(1)
