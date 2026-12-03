"""TD-27: reasignación por el supervisor con validación del estado vigente (CP-16)."""

from typing import Any

import pytest
from django.contrib.auth.models import User
from rest_framework.test import APIClient

from atencion import supervision
from auditoria.models import Evento, TipoEvento
from conftest import CrearUsuario, Escenario, FijarHora, Operador, a_las, sesion, turno_en_cola
from turnos import reloj
from turnos.models import EstadoTurno, Turno

pytestmark = pytest.mark.django_db


@pytest.fixture
def supervisor(abierta: None) -> APIClient:
    return sesion(User.objects.get(username="sup"))


def reasignar(
    cliente: APIClient, turno: Turno, desde: int, hacia: int, motivo: str = "V1 sin sistema"
) -> Any:
    return cliente.post(
        f"/api/supervision/turnos/{turno.pk}/reasignacion/",
        {"desde": desde, "hacia": hacia, "motivo": motivo},
        format="json",
    )


@pytest.fixture
def a001_en_v1(escenario: Escenario, op1: Operador) -> Turno:
    turno = turno_en_cola(escenario.servicio_a, a_las(9, 0))
    assert op1.turno_siguiente() == "A001"
    op1.accion("llamar", turno)
    turno.refresh_from_db()
    return turno


class TestCP16:
    def test_reasignar_de_v1_a_v2_registra_destinos_motivo_y_responsable(
        self,
        escenario: Escenario,
        supervisor: APIClient,
        a001_en_v1: Turno,
        op2: Operador,
        hora: FijarHora,
    ) -> None:
        respuesta = reasignar(supervisor, a001_en_v1, escenario.v1.pk, escenario.v2.pk)

        assert respuesta.status_code == 200, respuesta.content
        a001_en_v1.refresh_from_db()
        assert a001_en_v1.ventanilla == escenario.v2
        # El nuevo puesto debe llamarlo: el llamado a V1 ya no vale para la sala.
        assert (a001_en_v1.estado, a001_en_v1.llamado_en) == (EstadoTurno.ASIGNADO, None)
        evento = Evento.objects.get(tipo=TipoEvento.REASIGNACION)
        assert evento.turno == a001_en_v1
        assert evento.momento == reloj.ahora()
        assert evento.usuario is not None and evento.usuario.username == "sup"
        assert evento.detalle == {
            "desde": escenario.v1.pk,
            "hacia": escenario.v2.pk,
            "motivo": "V1 sin sistema",
        }
        assert op2.panel()["turno"]["codigo"] == "A001"
        assert respuesta.json()["puestos"][0]["estado"] == "libre"

    def test_un_destino_que_no_atiende_el_servicio_se_rechaza(
        self,
        escenario: Escenario,
        supervisor: APIClient,
        a001_en_v1: Turno,
        op3: Operador,
    ) -> None:
        respuesta = reasignar(supervisor, a001_en_v1, escenario.v1.pk, escenario.v3.pk)

        assert respuesta.status_code == 409
        assert respuesta.json() == {
            "detail": "V3 no puede recibir el turno: debe atender el servicio, "
            "estar abierta, sin pausa y libre."
        }
        a001_en_v1.refresh_from_db()
        assert a001_en_v1.ventanilla == escenario.v1
        assert not Evento.objects.filter(tipo=TipoEvento.REASIGNACION).exists()

    def test_un_turno_finalizado_en_otra_sesion_no_se_reasigna(
        self,
        escenario: Escenario,
        supervisor: APIClient,
        a001_en_v1: Turno,
        op1: Operador,
        op2: Operador,
    ) -> None:
        # El supervisor abrió la reasignación; mientras, el operador termina la atención.
        op1.accion("iniciar", a001_en_v1)
        op1.accion("finalizar", a001_en_v1)

        respuesta = reasignar(supervisor, a001_en_v1, escenario.v1.pk, escenario.v2.pk)

        assert respuesta.status_code == 409
        assert respuesta.json() == {
            "detail": "El turno cambió de estado o de puesto. Actualice la vista."
        }
        a001_en_v1.refresh_from_db()
        assert (a001_en_v1.estado, a001_en_v1.ventanilla) == (
            EstadoTurno.FINALIZADO,
            escenario.v1,
        )


class TestValidaciones:
    @pytest.mark.parametrize("estado_destino", ["cerrado", "pausado", "atendiendo"])
    def test_el_destino_debe_estar_abierto_sin_pausa_y_libre(
        self,
        escenario: Escenario,
        supervisor: APIClient,
        a001_en_v1: Turno,
        crear_usuario: CrearUsuario,
        estado_destino: str,
    ) -> None:
        if estado_destino != "cerrado":
            op2 = Operador(crear_usuario, "op2", escenario.v2)
            if estado_destino == "pausado":
                op2.cliente.post("/api/operador/puesto/pausa/")
            else:
                turno_en_cola(escenario.servicio_a, a_las(9, 5))
                assert op2.turno_siguiente() == "A002"

        respuesta = reasignar(supervisor, a001_en_v1, escenario.v1.pk, escenario.v2.pk)

        assert respuesta.status_code == 409
        assert respuesta.json()["detail"].startswith("V2 no puede recibir el turno")

    def test_si_el_turno_ya_no_esta_en_el_puesto_de_origen_se_rechaza(
        self, escenario: Escenario, supervisor: APIClient, a001_en_v1: Turno, op2: Operador
    ) -> None:
        respuesta = reasignar(supervisor, a001_en_v1, escenario.v2.pk, escenario.v1.pk)
        assert respuesta.status_code == 409
        assert respuesta.json()["detail"].startswith("El turno cambió")

    def test_un_turno_en_atencion_no_se_reasigna(
        self,
        escenario: Escenario,
        supervisor: APIClient,
        a001_en_v1: Turno,
        op1: Operador,
        op2: Operador,
    ) -> None:
        op1.accion("iniciar", a001_en_v1)
        respuesta = reasignar(supervisor, a001_en_v1, escenario.v1.pk, escenario.v2.pk)
        assert respuesta.status_code == 409

    def test_un_turno_asignado_sin_llamar_tambien_se_reasigna(
        self, escenario: Escenario, supervisor: APIClient, op1: Operador, op2: Operador
    ) -> None:
        turno = turno_en_cola(escenario.servicio_a, a_las(9, 0))
        op1.siguiente()
        respuesta = reasignar(supervisor, turno, escenario.v1.pk, escenario.v2.pk)
        assert respuesta.status_code == 200

    def test_el_motivo_es_obligatorio(
        self, escenario: Escenario, supervisor: APIClient, a001_en_v1: Turno, op2: Operador
    ) -> None:
        respuesta = reasignar(supervisor, a001_en_v1, escenario.v1.pk, escenario.v2.pk, "  ")
        assert respuesta.status_code == 400
        assert respuesta.json() == {"motivo": "Indique el motivo de la reasignación."}

    def test_un_turno_inexistente(self, escenario: Escenario, supervisor: APIClient) -> None:
        respuesta = supervisor.post(
            "/api/supervision/turnos/999/reasignacion/",
            {"desde": escenario.v1.pk, "hacia": escenario.v2.pk, "motivo": "x"},
            format="json",
        )
        assert respuesta.status_code == 404
        assert respuesta.json() == {"detail": "El turno no existe."}

    def test_un_cuerpo_invalido_se_rechaza(
        self, escenario: Escenario, supervisor: APIClient, a001_en_v1: Turno
    ) -> None:
        respuesta = supervisor.post(
            f"/api/supervision/turnos/{a001_en_v1.pk}/reasignacion/",
            {"desde": "V1", "hacia": escenario.v2.pk, "motivo": "x"},
            format="json",
        )
        assert respuesta.status_code == 400
        assert "desde" in respuesta.json()

    def test_va_al_puesto_elegido_aunque_haya_otro_libre(
        self,
        escenario: Escenario,
        supervisor: APIClient,
        a001_en_v1: Turno,
        op2: Operador,
        crear_usuario: CrearUsuario,
    ) -> None:
        from configuracion.models import Ventanilla

        v4 = Ventanilla.objects.create(nombre="V4", rotulo_publico="Ventanilla 4")
        v4.servicios.add(escenario.servicio_a)
        Operador(crear_usuario, "op4", v4)

        assert reasignar(supervisor, a001_en_v1, escenario.v1.pk, v4.pk).status_code == 200
        a001_en_v1.refresh_from_db()
        assert a001_en_v1.ventanilla == v4

    def test_solo_el_supervisor_reasigna(
        self, escenario: Escenario, a001_en_v1: Turno, op1: Operador, op2: Operador
    ) -> None:
        respuesta = reasignar(op1.cliente, a001_en_v1, escenario.v1.pk, escenario.v2.pk)
        assert respuesta.status_code == 403

    def test_al_liberar_el_origen_recibe_el_siguiente_si_la_cola_es_automatica(
        self, escenario: Escenario, a001_en_v1: Turno, op2: Operador
    ) -> None:
        escenario.servicio_a.cola.asignacion = "automatica"
        escenario.servicio_a.cola.save()
        a002 = turno_en_cola(escenario.servicio_a, a_las(9, 5))

        supervision.reasignar(
            User.objects.get(username="sup"),
            a001_en_v1.pk,
            escenario.v1.pk,
            escenario.v2.pk,
            "V1 sin sistema",
        )

        a002.refresh_from_db()
        assert a002.ventanilla == escenario.v1


@pytest.mark.django_db(transaction=True)
def test_reasignar_y_finalizar_a_la_vez_deja_un_estado_coherente(
    escenario: Escenario, op1: Operador, op2: Operador
) -> None:
    from functools import partial

    from conftest import simultaneamente

    turno = turno_en_cola(escenario.servicio_a, a_las(9, 0))
    op1.siguiente()
    op1.accion("llamar", turno)
    supervisor = sesion(User.objects.get(username="sup"))

    reasignada, finalizada = simultaneamente(
        [
            partial(reasignar, supervisor, turno, escenario.v1.pk, escenario.v2.pk),
            partial(op1.accion, "ausente", turno),
        ]
    )

    turno.refresh_from_db()
    codigos = (reasignada.status_code, finalizada.status_code)
    assert codigos in {(200, 404), (409, 200)}
    if codigos == (200, 404):
        assert (turno.estado, turno.ventanilla) == (EstadoTurno.ASIGNADO, escenario.v2)
    else:
        assert (turno.estado, turno.ventanilla) == (EstadoTurno.AUSENTE, escenario.v1)
