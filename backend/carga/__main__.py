"""Prueba de carga (PR-22, CP-02): `uv run --group carga python -m carga --help`.

Corre tótems, operadores y pantallas a la vez contra un servidor preparado con
`manage.py preparar_carga` y muestra los tiempos por operación, el tiempo hasta
que un llamado aparece en las pantallas y la consistencia de los turnos.
"""

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path
from typing import Any

from carga import simulador
from carga.metricas import problemas, resumir


def argumentos() -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="python -m carga", description=__doc__)
    p.add_argument("--escenario", type=Path, required=True, help="archivo de preparar_carga")
    p.add_argument("--url", default="http://127.0.0.1:8200")
    p.add_argument("--duracion", type=float, default=60, help="segundos de carga")
    p.add_argument(
        "--emision", type=float, default=10, help="segundos medios entre emisiones por tótem"
    )
    p.add_argument("--atencion", type=float, default=0, help="segundos medios de atención")
    p.add_argument("--salida", type=Path, help="guarda el resultado en JSON")
    return p.parse_args()


async def abrir_jornada(servidor: simulador.Servidor, cuenta: dict[str, str]) -> None:
    async with servidor.cliente() as http:
        await simulador.iniciar_sesion(http, cuenta["usuario"], cuenta["clave"])
        (await http.post("/api/jornada/")).raise_for_status()


async def indicadores(servidor: simulador.Servidor, cuenta: dict[str, str]) -> dict[str, int]:
    """Lo que el servidor registró en la jornada, para contrastarlo con los actores."""
    async with servidor.cliente() as http:
        await simulador.iniciar_sesion(http, cuenta["usuario"], cuenta["clave"])
        jornada = (await http.get("/api/jornadas/")).json()[0]["id"]
        filas = (await http.get(f"/api/jornada/{jornada}/indicadores/")).json()["servicios"]
    return {c: sum(f[c] for f in filas) for c in ("emitidos", "atendidos")}


async def correr(opciones: argparse.Namespace) -> dict[str, Any]:
    escenario = json.loads(opciones.escenario.read_text())
    servidor = simulador.Servidor(opciones.url)
    ritmo = simulador.Ritmo(emision=opciones.emision, atencion=opciones.atencion)
    registro = simulador.Registro()
    await abrir_jornada(servidor, escenario["supervisor"])
    antes = await indicadores(servidor, escenario["supervisor"])
    fin = time.monotonic() + opciones.duracion

    async def emitir() -> None:
        await asyncio.gather(
            *(simulador.totem(servidor, t, ritmo, fin, registro) for t in escenario["totems"])
        )
        registro.emision_terminada.set()

    async def atender() -> None:
        await asyncio.gather(
            *(simulador.operador(servidor, o, ritmo, registro) for o in escenario["operadores"])
        )
        registro.atencion_terminada.set()

    await asyncio.gather(
        emitir(),
        atender(),
        *(
            simulador.pantalla(servidor, n, t, registro)
            for n, t in enumerate(escenario["pantallas"])
        ),
    )
    despues = await indicadores(servidor, escenario["supervisor"])
    servidor_registro = {c: despues[c] - antes[c] for c in despues}
    llamados = len(registro.llamado_en) * len(escenario["pantallas"])
    hallados = problemas(registro.emitidos, registro.atendidos)
    if servidor_registro != {
        "emitidos": len(registro.emitidos),
        "atendidos": len(registro.atendidos),
    }:
        hallados.append(f"el servidor registró {servidor_registro}")
    return {
        "parametros": {
            "totems": len(escenario["totems"]),
            "operadores": len(escenario["operadores"]),
            "pantallas": len(escenario["pantallas"]),
            "duracion_s": opciones.duracion,
            "emision_media_s": opciones.emision,
            "atencion_media_s": opciones.atencion,
        },
        "emitidos": len(registro.emitidos),
        "atendidos": len(registro.atendidos),
        "emisiones_por_minuto": round(len(registro.emitidos) / opciones.duracion * 60, 1),
        "llamados_no_vistos": llamados - len(registro.vistos),
        "operaciones": resumir(registro.medicion),
        "problemas": hallados,
    }


def main() -> None:
    opciones = argumentos()
    resultado = asyncio.run(correr(opciones))
    texto = json.dumps(resultado, indent=2, ensure_ascii=False)
    print(texto)
    if opciones.salida:
        opciones.salida.write_text(texto)
    sys.exit(1 if resultado["problemas"] else 0)


if __name__ == "__main__":
    main()
