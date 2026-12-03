"""CP-01 (PR-14): acciones fuera del ámbito y accesos revocados no alteran el estado.

Preparación de la sección 16: V1 y V2 atienden A, V3 atiende B.
"""

import pytest
from django.core import serializers

from accesos.models import AutorizacionPuesto
from configuracion.models import Cola, Servicio, Ventanilla
from conftest import CrearUsuario, Escenario, equipo, sesion
from dispositivos.models import Dispositivo, TipoDispositivo

pytestmark = pytest.mark.django_db


def foto_del_estado() -> str:
    """Configuración y asignaciones completas, para comparar antes y después.

    Se omite la última comunicación de los equipos: un equipo rechazado igual
    se comunicó, y eso es telemetría de supervisión (TD-32), no estado.
    """
    objetos = [
        *Cola.objects.all(),
        *Servicio.objects.all(),
        *Ventanilla.objects.all(),
        *AutorizacionPuesto.objects.all(),
    ]
    campos_equipo = [
        f.name for f in Dispositivo._meta.concrete_fields if f.name != "ultima_comunicacion"
    ]
    equipos = str(serializers.serialize("json", Dispositivo.objects.all(), fields=campos_equipo))
    return str(serializers.serialize("json", objetos)) + equipos


def test_cp01_operaciones_fuera_de_ambito_y_revocadas_se_rechazan(
    escenario: Escenario, crear_usuario: CrearUsuario
) -> None:
    operador = crear_usuario("ana", puestos=(escenario.v1,))
    cliente = sesion(operador)
    assert cliente.put("/api/operador/puesto/", {"ventanilla": escenario.v1.pk}).status_code == 200

    pantalla_a, _ = Dispositivo.registrar("Pantalla A", TipoDispositivo.PANTALLA)
    _, token_b = Dispositivo.registrar("Pantalla B", TipoDispositivo.PANTALLA)
    antes = foto_del_estado()

    # Operar V2 sin autorización.
    assert cliente.put("/api/operador/puesto/", {"ventanilla": escenario.v2.pk}).status_code == 403

    # Consultar una pantalla ajena con la identidad de otro equipo.
    assert equipo(token_b).get(f"/api/dispositivos/{pantalla_a.pk}/").status_code == 403

    # Revocar el acceso y repetir una operación en V1.
    operador.is_active = False
    operador.save(update_fields=["is_active"])
    antes_de_operar = foto_del_estado()
    assert cliente.delete("/api/operador/puesto/").status_code == 403
    assert cliente.put("/api/operador/puesto/", {"ventanilla": escenario.v1.pk}).status_code == 403

    assert foto_del_estado() == antes_de_operar == antes
