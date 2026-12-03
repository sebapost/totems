"""TD-03 y CP-02 (PR-15): respaldo y restauración de datos, configuración y bitácora."""

import os
from collections.abc import Iterator
from datetime import datetime
from io import StringIO
from pathlib import Path

import psycopg
import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection

from auditoria.models import Evento, TipoEvento
from conftest import SANTIAGO, Escenario, Operador, a_las, turno_en_cola
from respaldo import postgres

BASE_DE_PRUEBA = "test_turnos_restaurada"


def respaldar(directorio: Path, *opciones: str) -> Path:
    salida = StringIO()
    call_command("respaldar", "--directorio", str(directorio), *opciones, stdout=salida)
    return Path(salida.getvalue().strip().splitlines()[-1].removeprefix("Respaldo: "))


def consultar(base: str, sql: str) -> list[tuple[object, ...]]:
    datos = {**connection.settings_dict, "NAME": base}
    with psycopg.connect(**postgres.conexion(datos)) as conexion:
        return conexion.execute(sql).fetchall()


@pytest.fixture
def base_restaurada() -> Iterator[str]:
    yield BASE_DE_PRUEBA
    postgres.eliminar_base(connection.settings_dict, BASE_DE_PRUEBA)


@pytest.mark.django_db(transaction=True)
def test_cp02_se_recuperan_configuracion_turno_y_eventos(
    escenario: Escenario, op1: Operador, tmp_path: Path, base_restaurada: str
) -> None:
    a001 = turno_en_cola(escenario.servicio_a, a_las(9, 0))
    op1.siguiente()
    op1.accion("llamar", a001)
    eventos = Evento.objects.filter(turno=a001).count()

    archivo = respaldar(tmp_path)
    call_command("restaurar", str(archivo), "--base", base_restaurada, stdout=StringIO())

    assert consultar(base_restaurada, "select codigo, estado from turnos_turno") == [
        ("A001", "llamado")
    ]
    assert consultar(
        base_restaurada,
        f"select count(*) from auditoria_evento where turno_id = {a001.pk}",
    ) == [(eventos,)]
    assert consultar(
        base_restaurada, "select prefijo from configuracion_servicio order by prefijo"
    ) == [("A",), ("B",)]
    tipos = {fila[0] for fila in consultar(base_restaurada, "select tipo from auditoria_evento")}
    assert {TipoEvento.APERTURA_JORNADA, TipoEvento.ASIGNACION, TipoEvento.LLAMADO} <= tipos


@pytest.mark.django_db
class TestRespaldo:
    def test_el_archivo_lleva_la_hora_y_no_deja_temporales(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from turnos import reloj

        monkeypatch.setattr(reloj, "ahora", lambda: datetime(2026, 12, 2, 2, 30, tzinfo=SANTIAGO))
        archivo = respaldar(tmp_path)
        assert archivo == tmp_path / "turnos-20261202-023000.dump"
        assert [p.name for p in tmp_path.iterdir()] == [archivo.name]
        assert archivo.stat().st_size > 0

    def test_conserva_solo_los_mas_recientes(self, tmp_path: Path) -> None:
        for antiguo in ("turnos-20261128-023000.dump", "turnos-20261129-023000.dump"):
            (tmp_path / antiguo).write_bytes(b"x")
        (tmp_path / "otro-archivo.txt").write_bytes(b"x")

        archivo = respaldar(tmp_path, "--conservar", "2")

        assert sorted(p.name for p in tmp_path.iterdir()) == sorted(
            ["turnos-20261129-023000.dump", archivo.name, "otro-archivo.txt"]
        )

    def test_si_pg_dump_falla_no_queda_un_respaldo_a_medias(
        self,
        tmp_path: Path,
        tmp_path_factory: pytest.TempPathFactory,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        # Escribe parte del archivo y se cae, como un disco lleno a mitad del respaldo.
        falso = tmp_path_factory.mktemp("bin") / "pg_dump"
        falso.write_text(
            '#!/bin/sh\nfor a; do case $a in --file=*) echo parcial > "${a#--file=}";; esac; done\n'
            "echo 'sin espacio' >&2; exit 1\n"
        )
        falso.chmod(0o755)
        monkeypatch.setattr(postgres, "PG_DUMP", str(falso))

        with pytest.raises(CommandError, match="falló: sin espacio"):
            respaldar(tmp_path)
        assert list(tmp_path.iterdir()) == []

    def test_conservar_al_menos_uno(self, tmp_path: Path) -> None:
        with pytest.raises(CommandError, match="al menos 1"):
            respaldar(tmp_path, "--conservar", "0")


class TestRestauracion:
    def test_no_reemplaza_la_base_en_uso_sin_pedirlo(self, tmp_path: Path) -> None:
        archivo = tmp_path / "turnos.dump"
        archivo.write_bytes(b"x")
        base_en_uso = str(connection.settings_dict["NAME"])
        with pytest.raises(CommandError, match="base en uso"):
            call_command("restaurar", str(archivo), "--base", base_en_uso)

    def test_un_respaldo_danado_se_informa(self, tmp_path: Path, base_restaurada: str) -> None:
        archivo = tmp_path / "turnos.dump"
        archivo.write_bytes(b"no es un respaldo")
        with pytest.raises(CommandError, match="pg_restore falló"):
            call_command("restaurar", str(archivo), "--base", base_restaurada)

    def test_el_archivo_debe_existir(self, tmp_path: Path) -> None:
        with pytest.raises(CommandError, match="No existe"):
            call_command("restaurar", str(tmp_path / "nada.dump"), "--base", BASE_DE_PRUEBA)


def test_la_clave_viaja_por_el_entorno_y_no_en_los_argumentos() -> None:
    datos = {
        "NAME": "turnos",
        "USER": "turnos",
        "PASSWORD": "secreta",
        "HOST": "127.0.0.1",
        "PORT": "5432",
    }
    argumentos, entorno = postgres.comando_respaldo(datos, Path("/tmp/x.dump"))
    assert "secreta" not in " ".join(argumentos)
    assert entorno["PGPASSWORD"] == "secreta"
    assert entorno["PATH"] == os.environ["PATH"]
    assert argumentos == [
        postgres.PG_DUMP,
        "--format=custom",
        "--no-owner",
        "--host=127.0.0.1",
        "--port=5432",
        "--username=turnos",
        "--file=/tmp/x.dump",
        "turnos",
    ]


@pytest.mark.django_db
class TestOpcionesDelRespaldo:
    def test_crea_directorios_anidados_y_conservar_uno_vale(self, tmp_path: Path) -> None:
        destino = tmp_path / "a" / "b"
        archivo = respaldar(destino, "--conservar", "1")
        assert list(destino.iterdir()) == [archivo]

    def test_si_pg_dump_falla_sin_escribir_igual_informa_el_error(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(postgres, "PG_DUMP", "false")
        with pytest.raises(CommandError, match="falló"):
            respaldar(tmp_path)

    def test_el_directorio_es_obligatorio(self) -> None:
        with pytest.raises(CommandError, match="--directorio"):
            call_command("respaldar")


def test_la_base_de_destino_es_obligatoria(tmp_path: Path) -> None:
    with pytest.raises(CommandError, match="--base"):
        call_command("restaurar", str(tmp_path / "x.dump"))


def test_el_rechazo_sobre_la_base_en_uso_explica_que_hacer(tmp_path: Path) -> None:
    archivo = tmp_path / "turnos.dump"
    archivo.write_bytes(b"x")
    base = str(connection.settings_dict["NAME"])
    with pytest.raises(CommandError) as error:
        call_command("restaurar", str(archivo), "--base", base)
    assert str(error.value) == (
        f"{base} es la base en uso. Restaure en otra base o, con el servidor "
        "detenido, use --sobre-la-base-en-uso."
    )


def test_la_opcion_de_reemplazo_es_un_interruptor(tmp_path: Path, base_restaurada: str) -> None:
    archivo = tmp_path / "turnos.dump"
    archivo.write_bytes(b"no es un respaldo")
    # Si la opción esperara un valor, argparse fallaría antes de pg_restore.
    with pytest.raises(CommandError, match="pg_restore falló"):
        call_command("restaurar", str(archivo), "--base", base_restaurada, "--sobre-la-base-en-uso")
