"""TD-15/TD-16 (orden cronológico y asignación manual), TD-22 y TD-23.

Casos CP-10 (asignación simultánea en modo manual) y CP-15 (llamado y registro).
"""

import threading
from datetime import datetime
from typing import TYPE_CHECKING, Any

import pytest
from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from rest_framework.test import APIClient

from accesos.models import Rol
from atencion import jornada
from auditoria.models import Evento, TipoEvento
from configuracion.models import Ventanilla
from conftest import (
    SANTIAGO,
    CrearUsuario,
    Escenario,
    FijarHora,
    sesion,
    simultaneamente,
    turno_en_cola,
)
from turnos.models import EstadoTurno, Turno

if TYPE_CHECKING:
    from rest_framework.response import _MonkeyPatchedResponse as Respuesta


def a_las(horas: int, minutos: int, segundos: int = 0) -> datetime:
    return datetime(2026, 12, 2, horas, minutos, segundos, tzinfo=SANTIAGO)


class Operador:
    """Operador con sesión y puesto en uso, como en la SPA de ventanilla."""

    def __init__(self, crear_usuario: CrearUsuario, nombre: str, puesto: Ventanilla) -> None:
        self.cliente = sesion(crear_usuario(nombre, Rol.OPERADOR, (puesto,)))
        assert (
            self.cliente.put("/api/operador/puesto/", {"ventanilla": puesto.pk}).status_code == 200
        )

    def panel(self) -> dict[str, Any]:
        respuesta = self.cliente.get("/api/operador/atencion/")
        assert respuesta.status_code == 200, respuesta.content
        datos: dict[str, Any] = respuesta.json()
        return datos

    def siguiente(self) -> "Respuesta":
        return self.cliente.post("/api/operador/atencion/siguiente/")

    def turno_siguiente(self) -> str | None:
        respuesta = self.siguiente()
        assert respuesta.status_code == 200, respuesta.content
        turno = respuesta.json()["turno"]
        return None if turno is None else str(turno["codigo"])

    def accion(self, accion: str, turno: Turno) -> "Respuesta":
        return self.cliente.post(f"/api/operador/atencion/{accion}/", {"turno": turno.pk})


@pytest.fixture
def abierta(crear_usuario: CrearUsuario) -> None:
    jornada.abrir(crear_usuario("sup", Rol.SUPERVISOR))


@pytest.fixture
def op1(escenario: Escenario, crear_usuario: CrearUsuario, abierta: None) -> Operador:
    return Operador(crear_usuario, "op1", escenario.v1)


@pytest.fixture
def op2(escenario: Escenario, crear_usuario: CrearUsuario, abierta: None) -> Operador:
    return Operador(crear_usuario, "op2", escenario.v2)


@pytest.fixture
def op3(escenario: Escenario, crear_usuario: CrearUsuario, abierta: None) -> Operador:
    return Operador(crear_usuario, "op3", escenario.v3)


def eventos_de(turno: Turno) -> list[str]:
    return list(turno.eventos.order_by("momento", "pk").values_list("tipo", flat=True))


@pytest.mark.django_db
class TestCondiciones:
    def test_sin_puesto_no_se_atiende(
        self, escenario: Escenario, crear_usuario: CrearUsuario, abierta: None
    ) -> None:
        cliente = sesion(crear_usuario("op", Rol.OPERADOR, (escenario.v1,)))
        for respuesta in (
            cliente.get("/api/operador/atencion/"),
            cliente.post("/api/operador/atencion/siguiente/"),
        ):
            assert respuesta.status_code == 409
            assert respuesta.json() == {"detail": "Elija un puesto antes de atender."}

    def test_sin_jornada_no_se_asigna(
        self, escenario: Escenario, crear_usuario: CrearUsuario
    ) -> None:
        operador = Operador(crear_usuario, "op", escenario.v1)
        turno_en_cola(escenario.servicio_a, a_las(9, 0))
        respuesta = operador.siguiente()
        assert respuesta.status_code == 409
        assert respuesta.json() == {"detail": "No hay una jornada abierta."}
        assert operador.panel()["jornada"] is None
        assert not Turno.objects.exclude(estado=EstadoTurno.PENDIENTE).exists()

    def test_el_panel_dice_si_puede_abrir_la_jornada(
        self, escenario: Escenario, crear_usuario: CrearUsuario
    ) -> None:
        from django.contrib.auth.models import Permission

        operador = Operador(crear_usuario, "op", escenario.v1)
        assert operador.panel()["puede_abrir_jornada"] is False
        usuario = User.objects.get(username="op")
        usuario.user_permissions.add(Permission.objects.get(codename="abrir_jornada"))
        assert operador.panel()["puede_abrir_jornada"] is True

    def test_un_supervisor_sin_rol_de_operador_no_atiende(
        self, crear_usuario: CrearUsuario
    ) -> None:
        cliente = sesion(crear_usuario("sup", Rol.SUPERVISOR))
        assert cliente.post("/api/operador/atencion/siguiente/").status_code == 403

    def test_sin_sesion_no_se_atiende(self) -> None:
        assert APIClient().get("/api/operador/atencion/").status_code == 403


@pytest.mark.django_db
class TestAsignacionManual:
    def test_orden_de_emision_aunque_se_hayan_cargado_fuera_de_orden(
        self, escenario: Escenario, op1: Operador
    ) -> None:
        tarde = turno_en_cola(escenario.servicio_a, a_las(9, 10))
        temprano = turno_en_cola(escenario.servicio_a, a_las(9, 0))
        medio = turno_en_cola(escenario.servicio_a, a_las(9, 5))

        atendidos = []
        for _ in range(3):
            atendidos.append(op1.turno_siguiente())
            turno = Turno.objects.get(ventanilla=escenario.v1, estado=EstadoTurno.ASIGNADO)
            for accion in ("llamar", "iniciar", "finalizar"):
                op1.accion(accion, turno)

        assert atendidos == [temprano.codigo, medio.codigo, tarde.codigo]

    def test_a_igual_hora_gana_el_registrado_primero(
        self, escenario: Escenario, op1: Operador
    ) -> None:
        primero = turno_en_cola(escenario.servicio_a, a_las(9, 0))
        turno_en_cola(escenario.servicio_a, a_las(9, 0))
        assert op1.turno_siguiente() == primero.codigo

    def test_solo_recibe_servicios_autorizados_y_reservas_propias(
        self, escenario: Escenario, op1: Operador, op2: Operador, op3: Operador
    ) -> None:
        reservado_v2 = turno_en_cola(
            escenario.servicio_a, a_las(9, 0), ventanilla_fija=escenario.v2
        )
        libre = turno_en_cola(escenario.servicio_a, a_las(9, 5))

        assert op3.turno_siguiente() is None
        assert op1.turno_siguiente() == libre.codigo
        assert op2.turno_siguiente() == reservado_v2.codigo

    def test_pedir_de_nuevo_devuelve_el_turno_en_curso(
        self, escenario: Escenario, op1: Operador
    ) -> None:
        turno = turno_en_cola(escenario.servicio_a, a_las(9, 0))
        turno_en_cola(escenario.servicio_a, a_las(9, 5))
        assert op1.turno_siguiente() == turno.codigo
        assert op1.turno_siguiente() == turno.codigo
        assert Evento.objects.filter(tipo=TipoEvento.ASIGNACION).count() == 1

    def test_la_asignacion_registra_puesto_y_regla(
        self, escenario: Escenario, op1: Operador
    ) -> None:
        turno = turno_en_cola(escenario.servicio_a, a_las(9, 0))
        op1.siguiente()
        evento = Evento.objects.get(tipo=TipoEvento.ASIGNACION, turno=turno)
        assert evento.usuario is not None and evento.usuario.username == "op1"
        assert evento.detalle == {"ventanilla": escenario.v1.pk, "regla": "solicitud_cronologica"}

    def test_sin_turnos_el_panel_queda_sin_turno(self, op1: Operador) -> None:
        assert op1.turno_siguiente() is None

    def test_el_panel_muestra_las_colas_del_puesto(
        self, escenario: Escenario, op1: Operador
    ) -> None:
        turno_en_cola(escenario.servicio_a, a_las(9, 5))
        turno_en_cola(escenario.servicio_a, a_las(9, 0))
        turno_en_cola(escenario.servicio_a, a_las(8, 0), ventanilla_fija=escenario.v2)
        turno_en_cola(escenario.servicio_b, a_las(7, 0))

        panel = op1.panel()

        assert panel["puesto"]["nombre"] == "V1"
        assert panel["jornada"] is not None
        assert panel["turno"] is None
        [cola] = panel["colas"]
        assert cola["servicio"] == "A"
        assert cola["pendientes"] == 2
        assert datetime.fromisoformat(cola["espera_desde"]) == a_las(9, 0)

    def test_un_servicio_sin_pendientes_muestra_cero(
        self, escenario: Escenario, op3: Operador
    ) -> None:
        [cola] = op3.panel()["colas"]
        assert (cola["servicio"], cola["pendientes"], cola["espera_desde"]) == ("B", 0, None)

    def test_la_base_impide_un_pendiente_con_ventanilla(self, escenario: Escenario) -> None:
        turno = turno_en_cola(escenario.servicio_a, a_las(9, 0))
        turno.ventanilla = escenario.v1
        with pytest.raises(IntegrityError):
            turno.save()

    def test_la_base_impide_un_llamado_sin_hora_de_llamado(self, escenario: Escenario) -> None:
        turno = turno_en_cola(escenario.servicio_a, a_las(9, 0))
        turno.ventanilla, turno.estado = escenario.v1, EstadoTurno.LLAMADO
        with pytest.raises(IntegrityError):
            turno.save()

    def test_la_base_impide_dos_turnos_en_curso_en_un_puesto(self, escenario: Escenario) -> None:
        primero, segundo = (turno_en_cola(escenario.servicio_a, a_las(9, m)) for m in (0, 5))
        for turno in (primero, segundo):
            turno.ventanilla, turno.estado = escenario.v1, EstadoTurno.ASIGNADO
        primero.save()
        with pytest.raises(IntegrityError):
            segundo.save()


@pytest.mark.django_db
class TestAtencion:
    def test_cp15_llamar_repetir_finalizar_y_ausente(
        self, escenario: Escenario, op1: Operador, op2: Operador, hora: FijarHora
    ) -> None:
        a001 = turno_en_cola(escenario.servicio_a, a_las(9, 0))
        a002 = turno_en_cola(escenario.servicio_a, a_las(9, 1))
        hora(2, 9, 2)
        assert op1.turno_siguiente() == "A001"
        assert op2.turno_siguiente() == "A002"

        hora(2, 9, 4)
        assert op1.accion("llamar", a001).status_code == 200
        assert op2.accion("llamar", a002).status_code == 200
        hora(2, 9, 6)
        repetido = op1.accion("repetir", a001)
        op1.accion("iniciar", a001)
        op1.accion("finalizar", a001)
        op2.accion("ausente", a002)

        assert repetido.json()["turno"]["codigo"] == "A001"
        a001.refresh_from_db()
        a002.refresh_from_db()
        assert (a001.estado, a001.ventanilla) == (EstadoTurno.FINALIZADO, escenario.v1)
        assert (a002.estado, a002.ventanilla) == (EstadoTurno.AUSENTE, escenario.v2)
        assert a001.llamado_en == a_las(9, 6)
        assert eventos_de(a001) == [
            TipoEvento.ASIGNACION,
            TipoEvento.LLAMADO,
            TipoEvento.REPETICION_LLAMADO,
            TipoEvento.INICIO_ATENCION,
            TipoEvento.FIN_ATENCION,
        ]
        assert eventos_de(a002)[-1] == TipoEvento.INASISTENCIA
        for evento in Evento.objects.filter(turno=a001).exclude(tipo=TipoEvento.ASIGNACION):
            assert evento.detalle == {"ventanilla": escenario.v1.pk}
            assert evento.usuario is not None and evento.usuario.username == "op1"

    def test_terminar_libera_el_puesto_para_el_siguiente(
        self, escenario: Escenario, op1: Operador
    ) -> None:
        a001 = turno_en_cola(escenario.servicio_a, a_las(9, 0))
        turno_en_cola(escenario.servicio_a, a_las(9, 1))
        op1.siguiente()
        op1.accion("llamar", a001)
        op1.accion("ausente", a001)
        assert op1.turno_siguiente() == "A002"

    def test_una_transicion_invalida_se_rechaza_sin_cambios(
        self, escenario: Escenario, op1: Operador
    ) -> None:
        turno = turno_en_cola(escenario.servicio_a, a_las(9, 0))
        op1.siguiente()
        respuesta = op1.accion("finalizar", turno)
        assert respuesta.status_code == 409
        assert respuesta.json() == {"detail": "El estado del turno no permite esa acción."}
        turno.refresh_from_db()
        assert turno.estado == EstadoTurno.ASIGNADO

    def test_repetir_la_misma_accion_no_registra_otro_evento(
        self, escenario: Escenario, op1: Operador
    ) -> None:
        turno = turno_en_cola(escenario.servicio_a, a_las(9, 0))
        op1.siguiente()
        assert op1.accion("llamar", turno).status_code == 200
        assert op1.accion("llamar", turno).status_code == 200
        assert Evento.objects.filter(tipo=TipoEvento.LLAMADO).count() == 1

    def test_no_se_actua_sobre_turnos_de_otro_puesto(
        self, escenario: Escenario, op1: Operador, op2: Operador
    ) -> None:
        turno = turno_en_cola(escenario.servicio_a, a_las(9, 0))
        op1.siguiente()
        respuesta = op2.accion("llamar", turno)
        assert respuesta.status_code == 404
        assert respuesta.json() == {"detail": "El turno no está asignado a su puesto."}
        turno.refresh_from_db()
        assert turno.estado == EstadoTurno.ASIGNADO

    def test_una_accion_desconocida_no_existe(self, escenario: Escenario, op1: Operador) -> None:
        turno = turno_en_cola(escenario.servicio_a, a_las(9, 0))
        respuesta = op1.accion("borrar", turno)
        assert respuesta.status_code == 404
        assert respuesta.json() == {"detail": "Acción desconocida."}

    def test_una_accion_sin_turno_se_rechaza(self, op1: Operador) -> None:
        respuesta = op1.cliente.post("/api/operador/atencion/llamar/", {})
        assert respuesta.status_code == 400
        assert "turno" in respuesta.json()

    def test_el_panel_muestra_el_turno_en_curso(
        self, escenario: Escenario, op1: Operador, hora: FijarHora
    ) -> None:
        turno = turno_en_cola(escenario.servicio_a, a_las(9, 0))
        op1.siguiente()
        op1.accion("llamar", turno)
        en_curso = op1.panel()["turno"]
        assert en_curso["codigo"] == "A001"
        assert en_curso["estado"] == "llamado"
        assert en_curso["servicio"] == "Servicio A"
        assert datetime.fromisoformat(en_curso["llamado_en"]) == a_las(10, 0)


@pytest.mark.django_db(transaction=True)
class TestConcurrencia:
    def test_cp10_dos_puestos_piden_el_unico_turno(
        self, escenario: Escenario, op1: Operador, op2: Operador
    ) -> None:
        turno = turno_en_cola(escenario.servicio_a, a_las(9, 0))

        respuestas = simultaneamente([op1.siguiente, op2.siguiente])

        assert sorted(r.json()["turno"] is not None for r in respuestas) == [False, True]
        turno.refresh_from_db()
        assert turno.estado == EstadoTurno.ASIGNADO
        assert Evento.objects.filter(tipo=TipoEvento.ASIGNACION).count() == 1

    def test_un_turno_que_otro_puesto_esta_tomando_no_detiene_al_resto(
        self, escenario: Escenario, op2: Operador
    ) -> None:
        primero = turno_en_cola(escenario.servicio_a, a_las(9, 0))
        turno_en_cola(escenario.servicio_a, a_las(9, 1))
        resultado: list[str | None] = []

        with transaction.atomic():
            # V1 tiene A001 bloqueado mientras lo asigna.
            Turno.objects.select_for_update().get(pk=primero.pk)
            hilo = threading.Thread(target=lambda: resultado.append(op2.turno_siguiente()))
            hilo.start()
            hilo.join(timeout=5)
            bloqueado = hilo.is_alive()
        hilo.join()

        assert not bloqueado, "V2 esperó el bloqueo de V1 en vez de tomar el siguiente"
        assert resultado == ["A002"]

    def test_un_puesto_que_pide_dos_veces_a_la_vez_recibe_un_turno(
        self, escenario: Escenario, op1: Operador
    ) -> None:
        for minuto in (0, 1):
            turno_en_cola(escenario.servicio_a, a_las(9, minuto))

        respuestas = simultaneamente([op1.siguiente] * 2)

        assert {r.json()["turno"]["codigo"] for r in respuestas} == {"A001"}
        assert Turno.objects.filter(estado=EstadoTurno.ASIGNADO).count() == 1
