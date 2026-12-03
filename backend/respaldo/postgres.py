"""Herramientas de PostgreSQL para respaldar y restaurar (TD-03).

El respaldo es la base completa: configuración, turnos, fichas y bitácora. La
clave viaja por el entorno (PGPASSWORD), nunca en los argumentos visibles.
"""

import os
import subprocess
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import psycopg
from psycopg import sql

PG_DUMP = "pg_dump"
PG_RESTORE = "pg_restore"

Datos = Mapping[str, Any]


class FalloHerramienta(Exception):
    pass


def _entorno(datos: Datos) -> dict[str, str]:
    return {**os.environ, "PGPASSWORD": str(datos["PASSWORD"])}


def _servidor(datos: Datos) -> list[str]:
    return [f"--host={datos['HOST']}", f"--port={datos['PORT']}", f"--username={datos['USER']}"]


def comando_respaldo(datos: Datos, archivo: Path) -> tuple[list[str], dict[str, str]]:
    argumentos = [PG_DUMP, "--format=custom", "--no-owner", *_servidor(datos)]
    return [*argumentos, f"--file={archivo}", str(datos["NAME"])], _entorno(datos)


def comando_restauracion(
    datos: Datos, base: str, archivo: Path
) -> tuple[list[str], dict[str, str]]:
    argumentos = [PG_RESTORE, "--no-owner", "--exit-on-error", *_servidor(datos)]
    return [*argumentos, f"--dbname={base}", str(archivo)], _entorno(datos)


def ejecutar(argumentos: list[str], entorno: dict[str, str]) -> None:
    resultado = subprocess.run(argumentos, env=entorno, capture_output=True, text=True, check=False)
    if resultado.returncode != 0:
        raise FalloHerramienta(f"{argumentos[0]} falló: {resultado.stderr.strip()}")


def conexion(datos: Datos) -> dict[str, Any]:
    return {
        "dbname": datos["NAME"],
        "user": datos["USER"],
        "password": datos["PASSWORD"],
        "host": datos["HOST"],
        "port": datos["PORT"],
    }


def _en_mantenimiento(datos: Datos, *sentencias: sql.Composed) -> None:
    with psycopg.connect(**{**conexion(datos), "dbname": "postgres"}, autocommit=True) as c:
        for sentencia in sentencias:
            c.execute(sentencia)


def eliminar_base(datos: Datos, base: str) -> None:
    _en_mantenimiento(
        datos, sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(base))
    )


def crear_base_vacia(datos: Datos, base: str) -> None:
    """Deja `base` vacía: la elimina si existía (cortando sus conexiones) y la crea."""
    eliminar_base(datos, base)
    _en_mantenimiento(datos, sql.SQL("CREATE DATABASE {}").format(sql.Identifier(base)))
