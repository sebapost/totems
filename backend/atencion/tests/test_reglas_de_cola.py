"""TD-15/TD-18 con la base: regla preferencial y alternancia por cola (CP-12, CP-09)."""

from datetime import time

import pytest
from django.db import IntegrityError, transaction

from auditoria.models import Evento, TipoEvento
from configuracion.models import Cola, OrdenCola, Servicio
from conftest import Escenario, Operador, a_las, equipo, turno_en_cola
from dispositivos.models import Dispositivo, TipoDispositivo
from sala.models import VistaSala
from turnos.models import EstadoTurno, Turno

pytestmark = pytest.mark.django_db


def atender_todos(operador: Operador, cantidad: int) -> list[str]:
    """Pide, llama y finaliza `cantidad` turnos; devuelve los códigos en orden."""
    codigos = []
    for _ in range(cantidad):
        codigo = operador.turno_siguiente()
        assert codigo is not None
        codigos.append(codigo)
        turno = Turno.objects.get(codigo=codigo, estado=EstadoTurno.ASIGNADO)
        for accion in ("llamar", "iniciar", "finalizar"):
            operador.accion(accion, turno)
    return codigos


def test_cp12_preferenciales_primero_en_una_cola_que_lo_habilita(
    escenario: Escenario, op1: Operador
) -> None:
    Cola.objects.filter(pk=escenario.servicio_a.cola_id).update(regla_preferencial=True)
    turno_en_cola(escenario.servicio_a, a_las(9, 0))
    turno_en_cola(escenario.servicio_a, a_las(9, 5), preferencial=True)
    turno_en_cola(escenario.servicio_a, a_las(9, 10), preferencial=True)

    assert atender_todos(op1, 3) == ["A002", "A003", "A001"]
    detalle = Evento.objects.filter(tipo=TipoEvento.ASIGNACION).order_by("pk").first()
    assert detalle is not None and detalle.detalle["orden"] == "preferencial"


def test_sin_la_regla_la_preferencia_no_adelanta(escenario: Escenario, op1: Operador) -> None:
    turno_en_cola(escenario.servicio_a, a_las(9, 0))
    turno_en_cola(escenario.servicio_a, a_las(9, 5), preferencial=True)
    assert atender_todos(op1, 2) == ["A001", "A002"]


@pytest.fixture
def cola_compartida(escenario: Escenario) -> Servicio:
    """La cola A pasa a alternar A (peso 2) con R (peso 1), ambos atendidos por V1."""
    cola = escenario.servicio_a.cola
    cola.orden = OrdenCola.ALTERNANCIA
    cola.save()
    Servicio.objects.filter(pk=escenario.servicio_a.pk).update(peso=2)
    r = Servicio.objects.create(
        nombre_publico="Servicio R",
        prefijo="R",
        cola=cola,
        hora_apertura=time(8, 0),
        hora_cierre=time(17, 0),
    )
    escenario.v1.servicios.add(r)
    return r


def test_cp09_alternancia_a_a_r_y_la_posicion_queda_en_la_cola(
    escenario: Escenario, cola_compartida: Servicio, op1: Operador
) -> None:
    for minuto in range(4):
        turno_en_cola(escenario.servicio_a, a_las(9, minuto))
    for minuto in range(2):
        turno_en_cola(cola_compartida, a_las(9, minuto))

    assert atender_todos(op1, 4) == ["A001", "A002", "R001", "A003"]
    assert Cola.objects.get(pk=cola_compartida.cola_id).posicion_ciclo == 1
    assert Evento.objects.filter(tipo=TipoEvento.ASIGNACION).first() is not None
    assert set(
        Evento.objects.filter(tipo=TipoEvento.ASIGNACION).values_list("detalle__orden", flat=True)
    ) == {"alternancia"}


def test_la_pantalla_muestra_los_proximos_en_el_orden_del_motor(
    escenario: Escenario, cola_compartida: Servicio
) -> None:
    for minuto in range(3):
        turno_en_cola(escenario.servicio_a, a_las(9, minuto))
    turno_en_cola(cola_compartida, a_las(9, 0))
    pantalla, token = Dispositivo.registrar("Sala", TipoDispositivo.PANTALLA)
    VistaSala.objects.create(dispositivo=pantalla).colas.set([cola_compartida.cola])

    proximos = equipo(token).get("/api/pantalla/estado/").json()["proximos"]

    assert proximos == [{"cola": "Cola A", "codigos": ["A001", "A002", "R001", "A003"]}]


def test_el_peso_y_la_posicion_no_admiten_valores_imposibles(escenario: Escenario) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        Servicio.objects.filter(pk=escenario.servicio_a.pk).update(peso=0)
    with pytest.raises(IntegrityError), transaction.atomic():
        Cola.objects.filter(pk=escenario.servicio_a.cola_id).update(posicion_ciclo=-1)
