"""TD-20 / CP-13: devolver un turno a la cola con motivo, conservando su lugar original."""

import pytest

from auditoria.models import Evento, TipoEvento
from conftest import Escenario, FijarHora, Operador, a_las, equipo, turno_en_cola
from dispositivos.models import Dispositivo, TipoDispositivo
from sala.models import VistaSala
from turnos.models import EstadoTurno

pytestmark = pytest.mark.django_db


def devolver(operador: Operador, turno_id: int, motivo: str | None) -> int:
    cuerpo: dict[str, object] = {"turno": turno_id}
    if motivo is not None:
        cuerpo["motivo"] = motivo
    respuesta = operador.cliente.post("/api/operador/atencion/devolver/", cuerpo)
    return int(respuesta.status_code)


def test_cp13_vuelve_delante_de_uno_emitido_despues_y_conserva_sus_datos(
    escenario: Escenario, op1: Operador, hora: FijarHora
) -> None:
    a012 = turno_en_cola(escenario.servicio_a, a_las(9, 0), preferencial=True)
    turno_en_cola(escenario.servicio_a, a_las(9, 3), preferencial=True)
    hora(2, 9, 5)
    op1.siguiente()
    op1.accion("llamar", a012)

    hora(2, 9, 10)
    assert devolver(op1, a012.pk, "Falta orden médica") == 200

    a012.refresh_from_db()
    assert (a012.estado, a012.ventanilla, a012.codigo) == (EstadoTurno.PENDIENTE, None, "A001")
    assert a012.preferencial is True
    assert a012.emitido_en == a_las(9, 0)
    evento = Evento.objects.get(tipo=TipoEvento.DEVOLUCION)
    assert evento.momento == a_las(9, 10)
    assert evento.detalle == {"ventanilla": escenario.v1.pk, "motivo": "Falta orden médica"}
    assert evento.usuario == op1.usuario
    assert op1.turno_siguiente() == "A001"


def test_tambien_se_devuelve_un_turno_asignado_o_en_atencion(
    escenario: Escenario, op1: Operador
) -> None:
    turno = turno_en_cola(escenario.servicio_a, a_las(9, 0))
    op1.siguiente()
    assert devolver(op1, turno.pk, "Se equivocó de servicio") == 200
    op1.siguiente()
    op1.accion("llamar", turno)
    op1.accion("iniciar", turno)
    assert devolver(op1, turno.pk, "Debe volver con examen") == 200
    assert Evento.objects.filter(tipo=TipoEvento.DEVOLUCION).count() == 2


@pytest.mark.parametrize("motivo", [None, "", "   "])
def test_sin_motivo_no_se_devuelve(escenario: Escenario, op1: Operador, motivo: str | None) -> None:
    turno = turno_en_cola(escenario.servicio_a, a_las(9, 0))
    op1.siguiente()
    assert devolver(op1, turno.pk, motivo) == 400
    turno.refresh_from_db()
    assert turno.estado == EstadoTurno.ASIGNADO


def test_un_turno_terminado_no_se_devuelve(escenario: Escenario, op1: Operador) -> None:
    turno = turno_en_cola(escenario.servicio_a, a_las(9, 0))
    op1.siguiente()
    op1.accion("llamar", turno)
    op1.accion("ausente", turno)
    assert devolver(op1, turno.pk, "x") == 409


def test_el_motivo_no_se_muestra_en_la_sala(escenario: Escenario, op1: Operador) -> None:
    turno = turno_en_cola(escenario.servicio_a, a_las(9, 0))
    op1.siguiente()
    op1.accion("llamar", turno)
    devolver(op1, turno.pk, "Motivo reservado")
    pantalla, token = Dispositivo.registrar("Sala", TipoDispositivo.PANTALLA)
    VistaSala.objects.create(dispositivo=pantalla).colas.set([escenario.servicio_a.cola])

    estado = equipo(token).get("/api/pantalla/estado/")

    assert estado.json()["proximos"][0]["codigos"] == ["A001"]
    assert estado.json()["llamados"] == []
    assert "Motivo reservado" not in estado.content.decode()
