"""TD-30/TD-31: estado público de cada pantalla (CP-15 en sala, CP-18 sin desconexión)."""

from datetime import datetime
from typing import Any

import pytest

from configuracion.models import Servicio, Ventanilla
from conftest import SANTIAGO, Escenario, FijarHora, equipo, turno_en_cola
from dispositivos.models import Dispositivo, TipoDispositivo
from sala.models import VistaSala
from turnos.models import EstadoTurno, Turno

pytestmark = pytest.mark.django_db


def a_las(horas: int, minutos: int) -> datetime:
    return datetime(2026, 12, 2, horas, minutos, tzinfo=SANTIAGO)


def pantalla(nombre: str, *servicios: Servicio, proximos: int = 5, historial: int = 5) -> str:
    dispositivo, token = Dispositivo.registrar(nombre, TipoDispositivo.PANTALLA)
    vista = VistaSala.objects.create(
        dispositivo=dispositivo, proximos=proximos, historial=historial
    )
    vista.colas.set([s.cola for s in servicios])
    return token


def llamado(
    servicio: Servicio, emitido: datetime, puesto: Ventanilla, llamado_en: datetime, estado: str
) -> Turno:
    turno = turno_en_cola(servicio, emitido)
    turno.ventanilla, turno.llamado_en, turno.estado = puesto, llamado_en, estado
    turno.save()
    return turno


def estado_de(token: str) -> dict[str, Any]:
    respuesta = equipo(token).get("/api/pantalla/estado/")
    assert respuesta.status_code == 200, respuesta.content
    datos: dict[str, Any] = respuesta.json()
    return datos


def codigos(filas: list[dict[str, Any]]) -> list[tuple[str, str]]:
    return [(f["codigo"], f["destino"]) for f in filas]


@pytest.fixture
def sala_a(escenario: Escenario) -> None:
    a, v1, v2 = escenario.servicio_a, escenario.v1, escenario.v2
    llamado(a, a_las(9, 0), v1, a_las(9, 4), EstadoTurno.FINALIZADO)
    llamado(a, a_las(9, 1), v2, a_las(9, 5), EstadoTurno.AUSENTE)
    llamado(a, a_las(9, 2), v1, a_las(9, 6), EstadoTurno.LLAMADO)
    llamado(a, a_las(9, 3), v2, a_las(9, 7), EstadoTurno.EN_ATENCION)
    for minuto in (10, 11, 12):
        turno_en_cola(a, a_las(9, minuto))


def test_cp15_muestra_llamados_proximos_e_historial(escenario: Escenario, sala_a: None) -> None:
    estado = estado_de(pantalla("Sala A", escenario.servicio_a, proximos=2, historial=5))

    assert codigos(estado["llamados"]) == [("A003", "Ventanilla 1")]
    assert estado["proximos"] == [{"cola": "Cola A", "codigos": ["A005", "A006"]}]
    assert codigos(estado["historial"]) == [
        ("A004", "Ventanilla 2"),
        ("A003", "Ventanilla 1"),
        ("A002", "Ventanilla 2"),
        ("A001", "Ventanilla 1"),
    ]


def test_cada_llamado_lleva_su_hora_y_el_estado_su_momento(
    escenario: Escenario, hora: FijarHora
) -> None:
    hora(2, 9, 30)
    llamado(escenario.servicio_a, a_las(9, 0), escenario.v1, a_las(9, 6), EstadoTurno.LLAMADO)
    estado = estado_de(pantalla("Sala A", escenario.servicio_a))
    assert datetime.fromisoformat(estado["llamados"][0]["llamado_en"]) == a_las(9, 6)
    assert datetime.fromisoformat(estado["historial"][0]["llamado_en"]) == a_las(9, 6)
    assert datetime.fromisoformat(estado["generado_en"]) == a_las(9, 30)


def test_a_igual_hora_de_llamado_va_primero_el_ultimo_registrado(escenario: Escenario) -> None:
    a = escenario.servicio_a
    llamado(a, a_las(9, 0), escenario.v1, a_las(9, 6), EstadoTurno.LLAMADO)
    llamado(a, a_las(9, 1), escenario.v2, a_las(9, 6), EstadoTurno.LLAMADO)
    estado = estado_de(pantalla("Sala A", a))
    assert [ll["codigo"] for ll in estado["llamados"]] == ["A002", "A001"]


def test_el_llamado_mas_reciente_va_primero(escenario: Escenario) -> None:
    a = escenario.servicio_a
    llamado(a, a_las(9, 0), escenario.v1, a_las(9, 6), EstadoTurno.LLAMADO)
    llamado(a, a_las(9, 1), escenario.v2, a_las(9, 5), EstadoTurno.LLAMADO)
    estado = estado_de(pantalla("Sala A", a))
    assert codigos(estado["llamados"]) == [("A001", "Ventanilla 1"), ("A002", "Ventanilla 2")]


def test_cp18_cada_pantalla_ve_sus_colas_y_limites(escenario: Escenario, sala_a: None) -> None:
    turno_en_cola(escenario.servicio_b, a_las(9, 0))
    llamado(escenario.servicio_b, a_las(8, 0), escenario.v3, a_las(8, 5), EstadoTurno.FINALIZADO)

    de_a = estado_de(pantalla("Sala A", escenario.servicio_a, proximos=1, historial=2))
    de_b = estado_de(pantalla("Sala B", escenario.servicio_b))

    assert [p["codigos"] for p in de_a["proximos"]] == [["A005"]]
    assert len(de_a["historial"]) == 2
    assert codigos(de_b["llamados"]) == []
    assert de_b["proximos"] == [{"cola": "Cola B", "codigos": ["B001"]}]
    assert codigos(de_b["historial"]) == [("B002", "Ventanilla 3")]


def test_una_cola_sin_pendientes_igual_aparece(escenario: Escenario) -> None:
    estado = estado_de(pantalla("Sala B", escenario.servicio_b))
    assert estado["proximos"] == [{"cola": "Cola B", "codigos": []}]


def test_solo_expone_datos_publicos(escenario: Escenario, sala_a: None) -> None:
    estado = estado_de(pantalla("Sala A", escenario.servicio_a))
    assert set(estado) == {"llamados", "proximos", "historial", "generado_en"}
    for fila in estado["llamados"] + estado["historial"]:
        assert set(fila) == {"codigo", "destino", "llamado_en"}


def test_una_pantalla_sin_configurar_lo_informa(escenario: Escenario) -> None:
    _, token = Dispositivo.registrar("Pantalla nueva", TipoDispositivo.PANTALLA)
    respuesta = equipo(token).get("/api/pantalla/estado/")
    assert respuesta.status_code == 404
    assert respuesta.json() == {"detail": "Esta pantalla aún no tiene colas configuradas."}


def test_un_totem_no_consulta_la_sala(escenario: Escenario) -> None:
    _, token = Dispositivo.registrar("Tótem", TipoDispositivo.TOTEM)
    assert equipo(token).get("/api/pantalla/estado/").status_code == 403


@pytest.mark.django_db
def test_una_emision_concurrente_no_rompe_el_estado(escenario: Escenario) -> None:
    """Prueba de carga S6: un turno emitido mientras se calcula el estado daba 500 (KeyError).

    Se inserta el turno justo después de la primera lectura de pendientes, como
    lo haría un tótem en otra conexión.
    """
    from django.db import connection

    from sala.estado import estado_de

    turno_en_cola(escenario.servicio_a, a_las(9, 0))
    vista = VistaSala.objects.create(
        dispositivo=Dispositivo.registrar("P", TipoDispositivo.PANTALLA)[0]
    )
    vista.colas.set([escenario.servicio_a.cola])
    insertado = False

    def emitir_en_medio(ejecutar: Any, sql: str, params: Any, many: bool, contexto: Any) -> Any:
        nonlocal insertado
        resultado = ejecutar(sql, params, many, contexto)
        if not insertado and '"turnos_turno"' in sql and EstadoTurno.PENDIENTE in params:
            insertado = True
            turno_en_cola(escenario.servicio_a, a_las(9, 5))
        return resultado

    with connection.execute_wrapper(emitir_en_medio):
        estado = estado_de(vista)

    assert insertado
    assert estado.proximos[0].codigos[0] == "A001"
