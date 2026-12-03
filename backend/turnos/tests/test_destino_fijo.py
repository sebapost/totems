"""TD-08: destino fijo y política ante su indisponibilidad (CP-11 y CP-04)."""

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from auditoria.models import Evento, TipoEvento
from configuracion.models import PoliticaDestino, Servicio
from conftest import RUT, RUTA_MUESTRAS, RUTA_V1, CrearUsuario, Escenario, Operador, Totem
from turnos.models import EstadoTurno, Turno

pytestmark = pytest.mark.django_db


def politica(escenario: Escenario, valor: PoliticaDestino, redireccion: str | None = None) -> None:
    destino = {"V2": escenario.v2, "V3": escenario.v3}.get(redireccion or "")
    Servicio.objects.filter(pk=escenario.servicio_a.pk).update(
        politica_destino=valor, ventanilla_redireccion=destino
    )


@pytest.fixture
def v1_en_pausa(escenario: Escenario, crear_usuario: CrearUsuario, abierta: None) -> Operador:
    operador = Operador(crear_usuario, "op1", escenario.v1)
    operador.cliente.post("/api/operador/puesto/pausa/")
    return operador


class TestCP11:
    def test_esperar_conserva_la_reserva(
        self, escenario: Escenario, totem: Totem, v1_en_pausa: Operador
    ) -> None:
        politica(escenario, PoliticaDestino.ESPERAR)
        respuesta = totem.emitir(RUTA_V1, RUT)
        assert respuesta.status_code == 201
        assert respuesta.json()["ventanilla"] == "Ventanilla 1"
        assert Turno.objects.get().ventanilla_fija == escenario.v1

    def test_suspender_bloquea_la_emision_con_aviso(
        self, escenario: Escenario, totem: Totem, v1_en_pausa: Operador
    ) -> None:
        politica(escenario, PoliticaDestino.SUSPENDER)
        respuesta = totem.emitir(RUTA_V1, RUT)
        assert respuesta.status_code == 409
        assert respuesta.json() == {
            "detail": "Ventanilla 1 no está atendiendo en este momento. Elija otra opción."
        }
        assert not Turno.objects.exists()

    def test_suspender_no_afecta_al_boton_sin_destino(
        self, escenario: Escenario, totem: Totem, v1_en_pausa: Operador
    ) -> None:
        politica(escenario, PoliticaDestino.SUSPENDER)
        assert totem.emitir(RUTA_MUESTRAS, RUT).status_code == 201

    def test_redirigir_reserva_para_la_ventanilla_autorizada(
        self, escenario: Escenario, totem: Totem, v1_en_pausa: Operador
    ) -> None:
        politica(escenario, PoliticaDestino.REDIRIGIR, "V2")
        respuesta = totem.emitir(RUTA_V1, RUT)
        assert respuesta.json()["ventanilla"] == "Ventanilla 2"
        turno = Turno.objects.get()
        assert turno.ventanilla_fija == escenario.v2
        evento = Evento.objects.get(tipo=TipoEvento.EMISION)
        assert evento.detalle["destino"] == {
            "politica": "redirigir",
            "pedido": escenario.v1.pk,
            "aplicado": escenario.v2.pk,
        }

    def test_reanudar_v1_restablece_su_destino(
        self, escenario: Escenario, totem: Totem, v1_en_pausa: Operador
    ) -> None:
        politica(escenario, PoliticaDestino.SUSPENDER)
        v1_en_pausa.cliente.delete("/api/operador/puesto/pausa/")
        respuesta = totem.emitir(RUTA_V1, RUT)
        assert respuesta.json()["ventanilla"] == "Ventanilla 1"

    def test_un_puesto_cerrado_tampoco_esta_disponible(
        self, escenario: Escenario, totem: Totem
    ) -> None:
        politica(escenario, PoliticaDestino.SUSPENDER)
        assert totem.emitir(RUTA_V1, RUT).status_code == 409

    def test_con_v1_atendiendo_no_se_aplica_la_politica(
        self, escenario: Escenario, totem: Totem, op1: Operador
    ) -> None:
        politica(escenario, PoliticaDestino.REDIRIGIR, "V2")
        assert totem.emitir(RUTA_V1, RUT).json()["ventanilla"] == "Ventanilla 1"
        assert "destino" not in Evento.objects.get(tipo=TipoEvento.EMISION).detalle


class TestConfiguracion:
    def test_redirigir_exige_una_ventanilla(self, escenario: Escenario) -> None:
        with pytest.raises(IntegrityError):
            politica(escenario, PoliticaDestino.REDIRIGIR)

    def test_las_otras_politicas_no_llevan_ventanilla(self, escenario: Escenario) -> None:
        with pytest.raises(IntegrityError):
            politica(escenario, PoliticaDestino.ESPERAR, "V2")

    def test_la_redireccion_debe_atender_el_servicio(self, escenario: Escenario) -> None:
        servicio = escenario.servicio_a
        servicio.politica_destino = PoliticaDestino.REDIRIGIR
        servicio.ventanilla_redireccion = escenario.v3
        with pytest.raises(ValidationError) as error:
            servicio.full_clean()
        assert "ventanilla_redireccion" in error.value.message_dict

    def test_por_omision_se_espera(self, escenario: Escenario) -> None:
        assert escenario.servicio_a.politica_destino == PoliticaDestino.ESPERAR


def test_cp04_un_servicio_deshabilitado_conserva_la_gestion_de_sus_turnos(
    escenario: Escenario, totem: Totem, op1: Operador
) -> None:
    totem.emitir(RUTA_MUESTRAS, RUT)
    Servicio.objects.filter(pk=escenario.servicio_a.pk).update(habilitado=False)
    assert totem.emitir(RUTA_MUESTRAS, RUT).status_code == 409
    turno = Turno.objects.get()
    assert op1.turno_siguiente() == turno.codigo
    for accion in ("llamar", "iniciar", "finalizar"):
        assert op1.accion(accion, turno).status_code == 200
    turno.refresh_from_db()
    assert turno.estado == EstadoTurno.FINALIZADO
