"""TD-26: vista de supervisión con colas, tiempos, puestos, turnos activos y equipos."""

from typing import Any

import pytest
from django.contrib.auth.models import User
from rest_framework.test import APIClient

from accesos.models import Rol
from atencion.supervision import EstadoPuesto, estado_puesto
from conftest import (
    CrearUsuario,
    Escenario,
    FijarHora,
    Operador,
    a_las,
    equipo,
    sesion,
    turno_en_cola,
)
from dispositivos.models import Dispositivo, TipoDispositivo


class TestEstadoDelPuesto:
    @pytest.mark.parametrize(
        ("en_uso", "pausado", "con_turno", "esperado"),
        [
            (False, False, False, EstadoPuesto.CERRADO),
            (False, True, False, EstadoPuesto.CERRADO),
            (True, False, False, EstadoPuesto.LIBRE),
            (True, False, True, EstadoPuesto.ATENDIENDO),
            (True, True, False, EstadoPuesto.PAUSADO),
            (True, True, True, EstadoPuesto.PAUSADO),
        ],
    )
    def test_segun_uso_pausa_y_turno(
        self, en_uso: bool, pausado: bool, con_turno: bool, esperado: EstadoPuesto
    ) -> None:
        assert estado_puesto(en_uso, pausado, con_turno) is esperado


@pytest.fixture
def supervisor(abierta: None) -> APIClient:
    return sesion(User.objects.get(username="sup"))


def vista(cliente: APIClient) -> dict[str, Any]:
    respuesta = cliente.get("/api/supervision/")
    assert respuesta.status_code == 200, respuesta.content
    datos: dict[str, Any] = respuesta.json()
    return datos


@pytest.mark.django_db
class TestVista:
    def test_solo_el_supervisor_la_consulta(
        self, escenario: Escenario, crear_usuario: CrearUsuario
    ) -> None:
        assert sesion(crear_usuario("op")).get("/api/supervision/").status_code == 403
        assert APIClient().get("/api/supervision/").status_code == 403
        _, token = Dispositivo.registrar("Tótem", TipoDispositivo.TOTEM)
        assert equipo(token).get("/api/supervision/").status_code == 403

    def test_colas_con_pendientes_y_espera_mas_antigua(
        self, escenario: Escenario, supervisor: APIClient, hora: FijarHora
    ) -> None:
        turno_en_cola(escenario.servicio_a, a_las(9, 0))
        turno_en_cola(escenario.servicio_a, a_las(9, 30))
        # Uno ya resuelto, más antiguo: no cuenta como pendiente ni como espera.
        resuelto = turno_en_cola(escenario.servicio_a, a_las(8, 0))
        resuelto.estado = "cancelado"
        resuelto.save()

        datos = vista(supervisor)

        assert datos["generado_en"] == "2026-12-02T10:00:00-03:00"
        assert datos["jornada"]["abierta_por"] == "sup"
        assert datos["colas"] == [
            {
                "id": escenario.servicio_a.cola_id,
                "nombre": "Cola A",
                "servicios": [
                    {
                        "servicio": "A",
                        "nombre": "Servicio A",
                        "pendientes": 2,
                        "espera_desde": "2026-12-02T09:00:00-03:00",
                    }
                ],
            },
            {
                "id": escenario.servicio_b.cola_id,
                "nombre": "Cola B",
                "servicios": [
                    {"servicio": "B", "nombre": "Servicio B", "pendientes": 0, "espera_desde": None}
                ],
            },
        ]

    def test_puestos_con_estado_operador_y_turno(
        self,
        escenario: Escenario,
        supervisor: APIClient,
        op1: Operador,
        op2: Operador,
        crear_usuario: CrearUsuario,
    ) -> None:
        a001 = turno_en_cola(escenario.servicio_a, a_las(9, 0))
        op1.siguiente()
        op2.cliente.post("/api/operador/puesto/pausa/")
        # Autorizado en V3 pero sin usarlo: V3 sigue cerrado y sin operador.
        crear_usuario("aaa", Rol.OPERADOR, puestos=(escenario.v3,))

        puestos = {p["nombre"]: p for p in vista(supervisor)["puestos"]}

        assert puestos["V1"] == {
            "id": escenario.v1.pk,
            "nombre": "V1",
            "rotulo": "Ventanilla 1",
            "estado": "atendiendo",
            "servicios": ["A"],
            "operador": "op1",
            "turno": {"id": a001.pk, "codigo": "A001", "estado": "asignado"},
        }
        assert puestos["V2"]["estado"] == "pausado"
        assert puestos["V2"]["operador"] == "op2"
        assert puestos["V3"] == {
            "id": escenario.v3.pk,
            "nombre": "V3",
            "rotulo": "Ventanilla 3",
            "estado": "cerrado",
            "servicios": ["B"],
            "operador": None,
            "turno": None,
        }

    def test_turnos_activos_en_orden_de_emision(
        self, escenario: Escenario, supervisor: APIClient, op1: Operador
    ) -> None:
        b001 = turno_en_cola(escenario.servicio_b, a_las(9, 10), preferencial=True)
        a001 = turno_en_cola(escenario.servicio_a, a_las(9, 0))
        op1.siguiente()
        atendido = turno_en_cola(escenario.servicio_a, a_las(8, 0))
        atendido.estado = "cancelado"
        atendido.save()

        turnos = vista(supervisor)["turnos"]

        assert turnos == [
            {
                "id": a001.pk,
                "codigo": "A001",
                "servicio": "A",
                "estado": "asignado",
                "ventanilla": {"id": escenario.v1.pk, "nombre": "V1"},
                "preferencial": False,
                "emitido_en": "2026-12-02T09:00:00-03:00",
                "llamado_en": None,
            },
            {
                "id": b001.pk,
                "codigo": "B001",
                "servicio": "B",
                "estado": "pendiente",
                "ventanilla": None,
                "preferencial": True,
                "emitido_en": "2026-12-02T09:10:00-03:00",
                "llamado_en": None,
            },
        ]

    def test_equipos_con_su_conexion(
        self, escenario: Escenario, supervisor: APIClient, hora: FijarHora
    ) -> None:
        _, token = Dispositivo.registrar("Tótem hall", TipoDispositivo.TOTEM)
        Dispositivo.registrar("Pantalla sala", TipoDispositivo.PANTALLA)
        equipo(token).get("/api/dispositivos/yo/")

        equipos = vista(supervisor)["equipos"]

        assert [(e["nombre"], e["tipo"], e["activo"], e["conexion"]) for e in equipos] == [
            ("Pantalla sala", "pantalla", True, "nunca"),
            ("Tótem hall", "totem", True, "en_linea"),
        ]
        assert equipos[1]["ultima_comunicacion"] == "2026-12-02T10:00:00-03:00"

    def test_sin_jornada_igual_se_consulta(
        self, escenario: Escenario, crear_usuario: CrearUsuario
    ) -> None:
        datos = vista(sesion(crear_usuario("sup2", Rol.SUPERVISOR)))
        assert datos["jornada"] is None

    def test_la_consulta_no_crece_con_la_cantidad_de_puestos(
        self,
        escenario: Escenario,
        supervisor: APIClient,
        op1: Operador,
        django_assert_max_num_queries: Any,
    ) -> None:
        turno_en_cola(escenario.servicio_a, a_las(9, 0))
        op1.siguiente()
        with django_assert_max_num_queries(12):
            vista(supervisor)


@pytest.mark.django_db
def test_turnos_emitidos_a_la_misma_hora_en_orden_de_registro(
    escenario: Escenario, supervisor: APIClient
) -> None:
    primero = turno_en_cola(escenario.servicio_b, a_las(9, 0))
    segundo = turno_en_cola(escenario.servicio_a, a_las(9, 0))
    assert [t["id"] for t in vista(supervisor)["turnos"]] == [primero.pk, segundo.pk]
