"""TD-17: el admin registra cada cambio de configuración con valores guardables."""

from datetime import datetime

import pytest
from django.contrib.auth.models import User
from rest_framework.test import APIClient

from auditoria.models import Evento, TipoEvento
from conftest import SANTIAGO, Escenario, FijarHora

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin() -> APIClient:
    cliente = APIClient()
    cliente.force_login(User.objects.create_superuser("admin"))
    return cliente


def ultimo_cambio() -> dict[str, object]:
    evento = Evento.objects.filter(tipo=TipoEvento.CAMBIO_CONFIGURACION).latest("pk")
    detalle: dict[str, object] = evento.detalle
    return detalle


def test_un_servicio_registra_cola_y_horario_como_valores_simples(
    escenario: Escenario, admin: APIClient, hora: FijarHora
) -> None:
    hora(5, 8, 45)
    servicio = escenario.servicio_a
    respuesta = admin.post(
        f"/admin/configuracion/servicio/{servicio.pk}/change/",
        {
            "nombre_publico": servicio.nombre_publico,
            "prefijo": "A",
            "cola": escenario.servicio_b.cola_id,
            "habilitado": "on",
            "hora_apertura": "07:30:00",
            "hora_cierre": "17:00:00",
            "politica_destino": "esperar",
            "peso": 1,
        },
    )
    assert respuesta.status_code == 302, respuesta.content.decode()[:2000]
    assert ultimo_cambio() == {
        "modelo": "servicio",
        "id": servicio.pk,
        "cambios": {"cola": escenario.servicio_b.cola_id, "hora_apertura": "07:30:00"},
    }
    momento = Evento.objects.get(tipo=TipoEvento.CAMBIO_CONFIGURACION).momento
    assert momento == datetime(2026, 12, 5, 8, 45, tzinfo=SANTIAGO)


def test_una_ventanilla_registra_sus_servicios_como_lista(
    escenario: Escenario, admin: APIClient
) -> None:
    v3 = escenario.v3
    respuesta = admin.post(
        f"/admin/configuracion/ventanilla/{v3.pk}/change/",
        {
            "nombre": "V3",
            "rotulo_publico": "Ventanilla 3",
            "servicios": [escenario.servicio_b.pk, escenario.servicio_a.pk],
        },
    )
    assert respuesta.status_code == 302, respuesta.content.decode()[:2000]
    cambios = ultimo_cambio()["cambios"]
    assert cambios == {"servicios": sorted([escenario.servicio_a.pk, escenario.servicio_b.pk])}


def test_guardar_sin_cambios_no_registra_nada(escenario: Escenario, admin: APIClient) -> None:
    v3 = escenario.v3
    admin.post(
        f"/admin/configuracion/ventanilla/{v3.pk}/change/",
        {"nombre": "V3", "rotulo_publico": "Ventanilla 3", "servicios": [escenario.servicio_b.pk]},
    )
    assert not Evento.objects.filter(tipo=TipoEvento.CAMBIO_CONFIGURACION).exists()
