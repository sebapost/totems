"""TD-25: pausa, reanudación y cierre del puesto, independientes de la jornada (CP-14)."""

from datetime import datetime

import pytest

from atencion.models import Jornada
from auditoria.models import Evento, TipoEvento
from conftest import SANTIAGO, Escenario, FijarHora, Operador, a_las, turno_en_cola
from turnos.models import EstadoTurno, Turno

pytestmark = pytest.mark.django_db


def eventos(tipo: TipoEvento) -> int:
    return Evento.objects.filter(tipo=tipo).count()


def pausar(operador: Operador) -> int:
    return int(operador.cliente.post("/api/operador/puesto/pausa/").status_code)


def reanudar(operador: Operador) -> int:
    return int(operador.cliente.delete("/api/operador/puesto/pausa/").status_code)


def cerrar(operador: Operador) -> int:
    return int(operador.cliente.delete("/api/operador/puesto/").status_code)


class TestPausa:
    def test_un_puesto_en_pausa_no_recibe_turnos(self, escenario: Escenario, op1: Operador) -> None:
        turno_en_cola(escenario.servicio_a, a_las(9, 0))
        assert pausar(op1) == 200
        respuesta = op1.siguiente()
        assert respuesta.status_code == 409
        assert respuesta.json() == {"detail": "Su puesto está en pausa."}
        assert op1.panel()["puesto"]["pausado"] is True

    def test_al_reanudar_vuelve_a_recibir(self, escenario: Escenario, op1: Operador) -> None:
        turno_en_cola(escenario.servicio_a, a_las(9, 0))
        pausar(op1)
        assert reanudar(op1) == 200
        assert op1.panel()["puesto"]["pausado"] is False
        assert op1.turno_siguiente() == "A001"

    def test_en_pausa_termina_el_turno_que_ya_tenia(
        self, escenario: Escenario, op1: Operador
    ) -> None:
        turno = turno_en_cola(escenario.servicio_a, a_las(9, 0))
        op1.siguiente()
        pausar(op1)
        for accion in ("llamar", "iniciar", "finalizar"):
            assert op1.accion(accion, turno).status_code == 200
        turno.refresh_from_db()
        assert turno.estado == EstadoTurno.FINALIZADO

    def test_pausar_y_reanudar_dos_veces_registra_un_evento_cada_uno(self, op1: Operador) -> None:
        pausar(op1)
        pausar(op1)
        reanudar(op1)
        reanudar(op1)
        assert eventos(TipoEvento.PAUSA_PUESTO) == 1
        assert eventos(TipoEvento.REANUDACION_PUESTO) == 1
        evento = Evento.objects.get(tipo=TipoEvento.PAUSA_PUESTO)
        assert evento.usuario is not None and evento.usuario.username == "op1"
        assert evento.detalle == {"ventanilla": op1.puesto.pk}

    @pytest.mark.parametrize("metodo", ["post", "delete"])
    def test_sin_puesto_no_hay_pausa_ni_reanudacion(self, op1: Operador, metodo: str) -> None:
        cerrar(op1)
        respuesta = getattr(op1.cliente, metodo)("/api/operador/puesto/pausa/")
        assert respuesta.status_code == 409
        assert respuesta.json() == {"detail": "Elija un puesto antes de atender."}


class TestCierre:
    def test_no_se_cierra_con_un_turno_en_curso(self, escenario: Escenario, op1: Operador) -> None:
        turno_en_cola(escenario.servicio_a, a_las(9, 0))
        op1.siguiente()
        respuesta = op1.cliente.delete("/api/operador/puesto/")
        assert respuesta.status_code == 409
        assert respuesta.json() == {
            "detail": "Termine o devuelva el turno en curso antes de dejar el puesto."
        }
        assert op1.panel()["turno"]["codigo"] == "A001"

    def test_tampoco_se_cambia_de_puesto_con_un_turno_en_curso(
        self, escenario: Escenario, op1: Operador
    ) -> None:
        from accesos.models import AutorizacionPuesto

        AutorizacionPuesto.objects.create(usuario=op1.usuario, ventanilla=escenario.v2)
        turno_en_cola(escenario.servicio_a, a_las(9, 0))
        op1.siguiente()
        respuesta = op1.cliente.put("/api/operador/puesto/", {"ventanilla": escenario.v2.pk})
        assert respuesta.status_code == 409
        assert op1.panel()["puesto"]["nombre"] == "V1"

    def test_cerrar_libera_el_puesto_y_quita_la_pausa(self, op1: Operador) -> None:
        pausar(op1)
        assert cerrar(op1) == 204
        assert eventos(TipoEvento.CIERRE_PUESTO) == 1
        op1.cliente.put("/api/operador/puesto/", {"ventanilla": op1.puesto.pk})
        assert op1.panel()["puesto"]["pausado"] is False

    def test_abrir_el_puesto_queda_en_la_bitacora_una_vez(self, op1: Operador) -> None:
        op1.cliente.put("/api/operador/puesto/", {"ventanilla": op1.puesto.pk})
        assert eventos(TipoEvento.APERTURA_PUESTO) == 1

    def test_cerrar_sin_puesto_no_registra_nada(self, op1: Operador) -> None:
        cerrar(op1)
        assert cerrar(op1) == 204
        assert eventos(TipoEvento.CIERRE_PUESTO) == 1


def test_cp14_pausar_y_cerrar_v1_no_afecta_a_v2_ni_a_la_jornada(
    escenario: Escenario, op1: Operador, op2: Operador
) -> None:
    for minuto in (0, 1):
        turno_en_cola(escenario.servicio_a, a_las(9, minuto))

    pausar(op1)
    assert op1.siguiente().status_code == 409
    assert cerrar(op1) == 204

    assert op2.turno_siguiente() == "A001"
    assert Jornada.objects.filter(cerrada_en__isnull=True).count() == 1
    assert not Turno.objects.filter(ventanilla=escenario.v1).exists()


def test_los_eventos_del_puesto_usan_la_hora_del_servidor(op1: Operador, hora: FijarHora) -> None:
    hora(5, 11, 15)
    pausar(op1)
    assert Evento.objects.get(tipo=TipoEvento.PAUSA_PUESTO).momento == datetime(
        2026, 12, 5, 11, 15, tzinfo=SANTIAGO
    )


class TestCerrarSesion:
    """Salir de la ventanilla cierra el puesto: no queda en uso sin operador."""

    def test_libera_el_puesto(self, op1: Operador) -> None:
        assert op1.cliente.post("/api/auth/logout/").status_code == 204
        assert eventos(TipoEvento.CIERRE_PUESTO) == 1
        assert not op1.usuario.autorizaciones.filter(en_uso=True).exists()
        assert op1.cliente.get("/api/operador/atencion/").status_code == 403

    def test_con_un_turno_en_curso_no_sale(self, escenario: Escenario, op1: Operador) -> None:
        turno_en_cola(escenario.servicio_a, a_las(9, 0))
        op1.siguiente()

        respuesta = op1.cliente.post("/api/auth/logout/")

        assert respuesta.status_code == 409
        assert respuesta.json() == {
            "detail": "Termine o devuelva el turno en curso antes de dejar el puesto."
        }
        assert op1.panel()["turno"]["codigo"] == "A001"  # sigue con su sesión y su turno
