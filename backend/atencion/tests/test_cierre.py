"""TD-28: cierre de jornada con resolución autorizada de los turnos activos (CP-17, PR-12)."""

import threading
from typing import Any

import pytest
from django.contrib.auth.models import Permission, User
from django.db import transaction
from rest_framework.test import APIClient

from accesos.models import Rol
from atencion import cierre, jornada
from atencion.models import Jornada
from auditoria.models import Evento, TipoEvento
from configuracion.models import Servicio
from conftest import CrearUsuario, Escenario, FijarHora, Operador, a_las, sesion, turno_en_cola
from turnos import reloj
from turnos.models import EstadoTurno, Turno

pytestmark = pytest.mark.django_db


@pytest.fixture
def supervisor(abierta: None) -> APIClient:
    return sesion(User.objects.get(username="sup"))


def activa() -> Jornada:
    abierta = jornada.activa()
    assert abierta is not None
    return abierta


def cerrar(cliente: APIClient, id_jornada: int | None = None) -> Any:
    return cliente.post(f"/api/jornada/{id_jornada or activa().pk}/cierre/")


def cancelar(cliente: APIClient, turno: Turno, motivo: str = "Cierre de la jornada") -> Any:
    return cliente.post(
        f"/api/supervision/turnos/{turno.pk}/cancelacion/", {"motivo": motivo}, format="json"
    )


class TestCP17:
    def test_se_bloquea_con_turnos_activos_y_se_permite_tras_resolverlos(
        self, escenario: Escenario, supervisor: APIClient, op1: Operador
    ) -> None:
        en_atencion = turno_en_cola(escenario.servicio_a, a_las(9, 0))
        pendiente = turno_en_cola(escenario.servicio_a, a_las(9, 5))
        op1.siguiente()
        op1.accion("llamar", en_atencion)
        op1.accion("iniciar", en_atencion)
        id_jornada = activa().pk

        bloqueado = cerrar(supervisor)

        assert bloqueado.status_code == 409
        assert bloqueado.json() == {
            "detail": "Resuelva los turnos activos antes de cerrar la jornada.",
            "turnos": [
                {"id": en_atencion.pk, "codigo": "A001", "estado": "en_atencion"},
                {"id": pendiente.pk, "codigo": "A002", "estado": "pendiente"},
            ],
        }
        assert jornada.activa() is not None

        assert cancelar(supervisor, pendiente).status_code == 200
        assert op1.accion("finalizar", en_atencion).status_code == 200
        cerrada = cerrar(supervisor, id_jornada)

        assert cerrada.status_code == 200, cerrada.content
        assert cerrada.json()["cerrada_en"] is not None
        assert jornada.activa() is None
        evento = Evento.objects.get(tipo=TipoEvento.CIERRE_JORNADA)
        assert evento.detalle == {"jornada": id_jornada}
        assert evento.momento == Jornada.objects.get(pk=id_jornada).cerrada_en
        assert evento.usuario is not None and evento.usuario.username == "sup"


class TestCierre:
    def test_cerrar_otra_vez_devuelve_la_misma_jornada_cerrada(
        self, escenario: Escenario, supervisor: APIClient
    ) -> None:
        id_jornada = activa().pk
        primera = cerrar(supervisor, id_jornada)
        segunda = cerrar(supervisor, id_jornada)
        assert (primera.status_code, segunda.status_code) == (200, 200)
        assert primera.json() == segunda.json()
        assert Evento.objects.filter(tipo=TipoEvento.CIERRE_JORNADA).count() == 1

    def test_una_jornada_inexistente(self, escenario: Escenario, supervisor: APIClient) -> None:
        assert cerrar(supervisor, 999).status_code == 404

    def test_un_operador_sin_permiso_no_cierra(
        self, escenario: Escenario, abierta: None, crear_usuario: CrearUsuario
    ) -> None:
        respuesta = cerrar(sesion(crear_usuario("op")))
        assert respuesta.status_code == 403
        assert respuesta.json() == {"detail": "No tiene permiso para cerrar la jornada."}
        assert jornada.activa() is not None

    def test_un_operador_con_permiso_cierra(
        self, escenario: Escenario, abierta: None, crear_usuario: CrearUsuario
    ) -> None:
        operador = crear_usuario("op")
        operador.user_permissions.add(Permission.objects.get(codename="cerrar_jornada"))
        assert cerrar(sesion(operador)).status_code == 200

    def test_cerrada_no_se_asignan_turnos_y_se_puede_abrir_otra(
        self, escenario: Escenario, supervisor: APIClient, op1: Operador
    ) -> None:
        cerrar(supervisor)
        turno_en_cola(escenario.servicio_a, a_las(9, 0))

        assert op1.siguiente().json() == {"detail": "No hay una jornada abierta."}
        assert supervisor.post("/api/jornada/").status_code == 201


@pytest.mark.django_db(transaction=True)
def test_una_emision_en_curso_se_espera_y_su_turno_bloquea_el_cierre(
    escenario: Escenario, crear_usuario: CrearUsuario
) -> None:
    """Emitir bloquea el servicio; el cierre lo espera y ve el turno nuevo."""
    sup = crear_usuario("sup", Rol.SUPERVISOR)
    abierta, _ = jornada.abrir(sup)
    resultado: list[Exception] = []
    terminado = threading.Event()

    def cerrar_en_otro_hilo() -> None:
        from django.db import connection

        try:
            cierre.cerrar(sup, abierta.pk)
        except cierre.ConTurnosActivos as error:
            resultado.append(error)
        finally:
            connection.close()
            terminado.set()

    with transaction.atomic():
        # Como hace la emisión: bloquea el servicio y crea el turno.
        Servicio.objects.select_for_update().get(pk=escenario.servicio_a.pk)
        turno_en_cola(escenario.servicio_a, a_las(9, 0))
        hilo = threading.Thread(target=cerrar_en_otro_hilo)
        hilo.start()
        assert not terminado.wait(timeout=0.5), "el cierre no esperó a la emisión"
    hilo.join()

    assert len(resultado) == 1
    abierta.refresh_from_db()
    assert abierta.cerrada_en is None


class TestCancelacion:
    def test_un_turno_en_curso_se_cancela_y_libera_el_puesto(
        self, escenario: Escenario, supervisor: APIClient, op1: Operador, hora: FijarHora
    ) -> None:
        turno = turno_en_cola(escenario.servicio_a, a_las(9, 0))
        op1.siguiente()

        respuesta = cancelar(supervisor, turno, "Paciente se retiró")

        assert respuesta.status_code == 200
        turno.refresh_from_db()
        assert turno.estado == EstadoTurno.CANCELADO
        evento = Evento.objects.get(tipo=TipoEvento.CANCELACION)
        assert evento.turno == turno
        assert evento.detalle == {"motivo": "Paciente se retiró", "ventanilla": escenario.v1.pk}
        assert evento.momento == reloj.ahora()
        assert op1.panel()["turno"] is None
        puestos = {p["nombre"]: p["estado"] for p in respuesta.json()["puestos"]}
        assert puestos["V1"] == "libre"

    def test_un_pendiente_se_cancela_sin_puesto(
        self, escenario: Escenario, supervisor: APIClient
    ) -> None:
        turno = turno_en_cola(escenario.servicio_a, a_las(9, 0))
        assert cancelar(supervisor, turno).status_code == 200
        evento = Evento.objects.get(tipo=TipoEvento.CANCELACION)
        assert evento.detalle == {"motivo": "Cierre de la jornada", "ventanilla": None}

    def test_un_turno_ya_resuelto_no_se_cancela(
        self, escenario: Escenario, supervisor: APIClient, op1: Operador
    ) -> None:
        turno = turno_en_cola(escenario.servicio_a, a_las(9, 0))
        op1.siguiente()
        op1.accion("llamar", turno)
        op1.accion("ausente", turno)

        respuesta = cancelar(supervisor, turno)

        assert respuesta.status_code == 409
        assert respuesta.json() == {
            "detail": "El turno cambió de estado o de puesto. Actualice la vista."
        }
        turno.refresh_from_db()
        assert turno.estado == EstadoTurno.AUSENTE

    def test_el_motivo_es_obligatorio(self, escenario: Escenario, supervisor: APIClient) -> None:
        turno = turno_en_cola(escenario.servicio_a, a_las(9, 0))
        respuesta = cancelar(supervisor, turno, " ")
        assert respuesta.status_code == 400
        assert respuesta.json() == {"motivo": "Indique el motivo de la cancelación."}

    def test_solo_el_supervisor_cancela(self, escenario: Escenario, op1: Operador) -> None:
        turno = turno_en_cola(escenario.servicio_a, a_las(9, 0))
        assert cancelar(op1.cliente, turno).status_code == 403

    def test_un_turno_inexistente(self, escenario: Escenario, supervisor: APIClient) -> None:
        respuesta = supervisor.post(
            "/api/supervision/turnos/999/cancelacion/", {"motivo": "x"}, format="json"
        )
        assert respuesta.status_code == 404
        assert respuesta.json() == {"detail": "El turno no existe."}

    def test_el_puesto_liberado_recibe_el_siguiente_a_nombre_del_supervisor(
        self, escenario: Escenario, supervisor: APIClient, op1: Operador
    ) -> None:
        escenario.servicio_a.cola.asignacion = "automatica"
        escenario.servicio_a.cola.save()
        turno = turno_en_cola(escenario.servicio_a, a_las(9, 0))
        op1.siguiente()
        siguiente = turno_en_cola(escenario.servicio_a, a_las(9, 5))

        cancelar(supervisor, turno)

        asignacion = Evento.objects.get(tipo=TipoEvento.ASIGNACION, turno=siguiente)
        assert asignacion.usuario is not None and asignacion.usuario.username == "sup"
