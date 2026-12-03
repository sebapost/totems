"""Adaptador del motor: nunca toma un turno que ya dejó de estar pendiente."""

import pytest

from atencion.motor import ReglaCola
from atencion.seleccion import tomar
from conftest import Escenario, a_las, turno_en_cola
from turnos.models import EstadoTurno, Turno

pytestmark = pytest.mark.django_db


def test_un_turno_que_otro_puesto_ya_asigno_no_se_toma(escenario: Escenario) -> None:
    """Simula una lectura vieja: el candidato se asignó entre la lectura y el bloqueo."""
    ya_asignado = turno_en_cola(escenario.servicio_a, a_las(9, 0))
    Turno.objects.filter(pk=ya_asignado.pk).update(
        estado=EstadoTurno.ASIGNADO, ventanilla=escenario.v2
    )
    libre = turno_en_cola(escenario.servicio_a, a_las(9, 5))
    reglas = {escenario.servicio_a.cola_id: ReglaCola()}

    tomado = tomar(Turno.objects.filter(pk__in=[ya_asignado.pk, libre.pk]), reglas)

    assert tomado is not None and tomado[0] == libre
