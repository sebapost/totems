"""TD-29: conteos y tiempos por jornada y servicio a partir de eventos (CP-17, PR-11)."""

from datetime import timedelta
from typing import Any

import pytest
from django.contrib.auth.models import User
from rest_framework.test import APIClient

from accesos.models import Rol
from atencion import cierre, jornada
from atencion.indicadores import Indicadores, Recorrido, resumir
from conftest import (
    CrearUsuario,
    Escenario,
    FijarHora,
    Operador,
    a_las,
    sesion,
    turno_en_cola,
)
from turnos.models import EstadoTurno


def recorrido(
    servicio: str = "A",
    estado: str = EstadoTurno.FINALIZADO,
    llamado: int | None = 4,
    inicio: int | None = 5,
    fin: int | None = 10,
) -> Recorrido:
    """Minutos desde la emisión a las 09:00."""

    def en(minutos: int | None) -> Any:
        return None if minutos is None else a_las(9, 0) + timedelta(minutes=minutos)

    return Recorrido(servicio, EstadoTurno(estado), a_las(9, 0), en(llamado), en(inicio), en(fin))


class TestResumen:
    def test_cp17_cuatro_uno_y_cinco_minutos(self) -> None:
        assert resumir([recorrido()]) == [
            Indicadores(
                servicio="A",
                emitidos=1,
                atendidos=1,
                ausentes=0,
                cancelados=0,
                hasta_llamado=timedelta(minutes=4),
                hasta_inicio=timedelta(minutes=1),
                atencion=timedelta(minutes=5),
            )
        ]

    def test_cuenta_por_estado_y_promedia_solo_lo_que_tiene_eventos(self) -> None:
        resumen = resumir(
            [
                recorrido(llamado=2, inicio=3, fin=7),
                recorrido(llamado=6, inicio=None, fin=None, estado=EstadoTurno.AUSENTE),
                recorrido(llamado=None, inicio=None, fin=None, estado=EstadoTurno.CANCELADO),
                recorrido(llamado=None, inicio=None, fin=None, estado=EstadoTurno.PENDIENTE),
            ]
        )
        assert resumen == [
            Indicadores(
                servicio="A",
                emitidos=4,
                atendidos=1,
                ausentes=1,
                cancelados=1,
                hasta_llamado=timedelta(minutes=4),
                hasta_inicio=timedelta(minutes=1),
                atencion=timedelta(minutes=4),
            )
        ]

    def test_un_servicio_sin_llamados_no_tiene_tiempos(self) -> None:
        sin = recorrido(llamado=None, inicio=None, fin=None, estado=EstadoTurno.PENDIENTE)
        (indicadores,) = resumir([sin])
        assert (indicadores.hasta_llamado, indicadores.hasta_inicio, indicadores.atencion) == (
            None,
            None,
            None,
        )

    def test_separa_y_ordena_por_servicio(self) -> None:
        resumen = resumir([recorrido("B"), recorrido("A"), recorrido("B")])
        assert [(i.servicio, i.emitidos) for i in resumen] == [("A", 1), ("B", 2)]

    def test_sin_turnos_no_hay_filas(self) -> None:
        assert resumir([]) == []


@pytest.fixture
def supervisor(abierta: None) -> APIClient:
    return sesion(User.objects.get(username="sup"))


def consultar(cliente: APIClient, id_jornada: int) -> dict[str, Any]:
    respuesta = cliente.get(f"/api/jornada/{id_jornada}/indicadores/")
    assert respuesta.status_code == 200, respuesta.content
    datos: dict[str, Any] = respuesta.json()
    return datos


@pytest.mark.django_db
class TestConsulta:
    def test_cp17_por_servicio_desde_los_eventos(
        self, escenario: Escenario, supervisor: APIClient, op1: Operador, hora: FijarHora
    ) -> None:
        turno = turno_en_cola(escenario.servicio_a, a_las(9, 0))
        hora(2, 9, 4)
        op1.siguiente()
        op1.accion("llamar", turno)
        hora(2, 9, 5)
        op1.accion("iniciar", turno)
        hora(2, 9, 10)
        op1.accion("finalizar", turno)
        activa = jornada.activa()
        assert activa is not None

        datos = consultar(supervisor, activa.pk)

        assert datos["jornada"]["id"] == activa.pk
        assert datos["servicios"] == [
            {
                "servicio": "A",
                "nombre": "Servicio A",
                "emitidos": 1,
                "atendidos": 1,
                "ausentes": 0,
                "cancelados": 0,
                "hasta_llamado_s": 240,
                "hasta_inicio_s": 60,
                "atencion_s": 300,
            }
        ]

    def test_el_primer_llamado_cuenta_aunque_se_repita(
        self, escenario: Escenario, supervisor: APIClient, op1: Operador, hora: FijarHora
    ) -> None:
        turno = turno_en_cola(escenario.servicio_a, a_las(9, 0))
        hora(2, 9, 4)
        op1.siguiente()
        op1.accion("llamar", turno)
        hora(2, 9, 6)
        op1.accion("repetir", turno)
        activa = jornada.activa()
        assert activa is not None

        (fila,) = consultar(supervisor, activa.pk)["servicios"]

        assert fila["hasta_llamado_s"] == 240
        assert fila["hasta_inicio_s"] is None

    def test_cada_turno_cuenta_en_la_jornada_que_lo_cerro(
        self, escenario: Escenario, crear_usuario: CrearUsuario, hora: FijarHora
    ) -> None:
        """Los emitidos antes de abrir o entre dos jornadas pertenecen a la siguiente que cierra."""
        sup = crear_usuario("sup", Rol.SUPERVISOR)
        cliente = sesion(sup)
        turno_en_cola(escenario.servicio_a, a_las(7, 0))  # antes de abrir
        hora(2, 8, 0)
        primera, _ = jornada.abrir(sup)
        turno_en_cola(escenario.servicio_b, a_las(8, 30))
        for turno in list(escenario.servicio_a.turnos.all()) + list(
            escenario.servicio_b.turnos.all()
        ):
            turno.estado = EstadoTurno.CANCELADO
            turno.save()
        hora(2, 12, 0)
        cierre.cerrar(sup, primera.pk)
        turno_en_cola(escenario.servicio_a, a_las(13, 0))  # entre jornadas
        hora(2, 14, 0)
        segunda, _ = jornada.abrir(sup)
        turno_en_cola(escenario.servicio_a, a_las(14, 30))

        de_la_primera = consultar(cliente, primera.pk)["servicios"]
        de_la_segunda = consultar(cliente, segunda.pk)["servicios"]

        assert [(f["servicio"], f["emitidos"]) for f in de_la_primera] == [("A", 1), ("B", 1)]
        assert [(f["servicio"], f["emitidos"]) for f in de_la_segunda] == [("A", 2)]

        # Cerrada la segunda, queda acotada por ambos cierres.
        escenario.servicio_a.turnos.update(estado=EstadoTurno.CANCELADO)
        hora(2, 16, 0)
        cierre.cerrar(sup, segunda.pk)
        turno_en_cola(escenario.servicio_a, a_las(17, 0))  # para la siguiente
        de_la_segunda = consultar(cliente, segunda.pk)["servicios"]
        assert [(f["servicio"], f["emitidos"]) for f in de_la_segunda] == [("A", 2)]

    def test_solo_el_supervisor_consulta(self, escenario: Escenario, op1: Operador) -> None:
        activa = jornada.activa()
        assert activa is not None
        respuesta = op1.cliente.get(f"/api/jornada/{activa.pk}/indicadores/")
        assert respuesta.status_code == 403

    def test_una_jornada_inexistente(self, escenario: Escenario, supervisor: APIClient) -> None:
        respuesta = supervisor.get("/api/jornada/999/indicadores/")
        assert respuesta.status_code == 404
        assert respuesta.json() == {"detail": "La jornada no existe."}

    def test_la_lista_muestra_las_30_mas_recientes(
        self, escenario: Escenario, supervisor: APIClient
    ) -> None:
        from atencion.models import Jornada

        sup = User.objects.get(username="sup")
        Jornada.objects.bulk_create(
            Jornada(
                dia="2026-11-01", abierta_en=a_las(8, 0), abierta_por=sup, cerrada_en=a_las(9, 0)
            )
            for _ in range(30)
        )
        assert len(supervisor.get("/api/jornadas/").json()) == 30

    def test_lista_de_jornadas_recientes(
        self, escenario: Escenario, supervisor: APIClient, hora: FijarHora
    ) -> None:
        activa = jornada.activa()
        assert activa is not None
        cierre.cerrar(User.objects.get(username="sup"), activa.pk)
        hora(30, 8, 0)
        nueva = supervisor.post("/api/jornada/").json()

        jornadas = supervisor.get("/api/jornadas/").json()

        assert [j["id"] for j in jornadas] == [nueva["id"], activa.pk]
        assert jornadas[0]["cerrada_en"] is None
        assert jornadas[1]["cerrada_en"] is not None
