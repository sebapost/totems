"""TD-16/TD-17: asignación automática a un puesto libre y regla registrada (CP-10)."""

import pytest
from django.contrib.auth.models import User
from rest_framework.test import APIClient

from accesos.models import Rol
from atencion import asignacion, jornada
from atencion.models import Jornada
from auditoria.models import Evento, TipoEvento
from configuracion.models import AsignacionCola, Cola, SeleccionPuesto, Ventanilla
from conftest import CrearUsuario, Escenario, FijarHora, Operador, a_las, turno_en_cola
from turnos.models import EstadoTurno, Turno

pytestmark = pytest.mark.django_db


def automatica(escenario: Escenario, seleccion: SeleccionPuesto) -> Cola:
    cola = escenario.servicio_a.cola
    cola.asignacion = AsignacionCola.AUTOMATICA
    cola.seleccion_puesto = seleccion
    cola.save()
    return cola


def asignado_a(turno: Turno) -> str | None:
    turno.refresh_from_db()
    return turno.ventanilla.nombre if turno.ventanilla else None


def repartir(escenario: Escenario, usuario: User) -> None:
    asignacion.repartir([escenario.servicio_a.cola_id], usuario=usuario)


@pytest.fixture
def sup(crear_usuario: CrearUsuario) -> User:
    return crear_usuario("sup2", Rol.SUPERVISOR)


def abrir_puestos(
    escenario: Escenario, crear_usuario: CrearUsuario, hora: FijarHora, *orden: str
) -> dict[str, Operador]:
    """Abre los puestos en el orden dado, un minuto aparte: el primero queda libre hace más."""
    operadores = {}
    for minuto, nombre in enumerate(orden):
        hora(2, 9, minuto)
        puesto = {"V1": escenario.v1, "V2": escenario.v2, "V3": escenario.v3}[nombre]
        operadores[nombre] = Operador(crear_usuario, f"op-{nombre}", puesto)
    hora(2, 9, 30)
    return operadores


class TestSeleccionDePuesto:
    def test_cp10_mayor_tiempo_disponible_elige_v2_libre_desde_antes(
        self,
        escenario: Escenario,
        crear_usuario: CrearUsuario,
        hora: FijarHora,
        abierta: None,
        sup: User,
    ) -> None:
        automatica(escenario, SeleccionPuesto.MAYOR_TIEMPO)
        abrir_puestos(escenario, crear_usuario, hora, "V2", "V1", "V3")
        turno = turno_en_cola(escenario.servicio_a, a_las(9, 10))

        repartir(escenario, sup)

        assert asignado_a(turno) == "V2"
        evento = Evento.objects.get(tipo=TipoEvento.ASIGNACION)
        assert evento.detalle["asignacion"] == "automatica_mayor_tiempo"
        assert evento.usuario == sup

    def test_cp10_rotacion_reparte_v1_y_luego_v2_y_nunca_v3(
        self,
        escenario: Escenario,
        crear_usuario: CrearUsuario,
        hora: FijarHora,
        abierta: None,
        sup: User,
    ) -> None:
        automatica(escenario, SeleccionPuesto.ROTACION)
        abrir_puestos(escenario, crear_usuario, hora, "V3", "V2", "V1")
        primero = turno_en_cola(escenario.servicio_a, a_las(9, 10))
        segundo = turno_en_cola(escenario.servicio_a, a_las(9, 11))

        repartir(escenario, sup)

        assert (asignado_a(primero), asignado_a(segundo)) == ("V1", "V2")
        assert Cola.objects.get(pk=escenario.servicio_a.cola_id).ultima_ventanilla == escenario.v2

    def test_la_rotacion_sigue_al_ultimo_aunque_otro_lleve_mas_tiempo_libre(
        self,
        escenario: Escenario,
        crear_usuario: CrearUsuario,
        hora: FijarHora,
        abierta: None,
        sup: User,
    ) -> None:
        cola = automatica(escenario, SeleccionPuesto.ROTACION)
        abrir_puestos(escenario, crear_usuario, hora, "V1", "V2")
        cola.ultima_ventanilla = escenario.v1
        cola.save()
        turno = turno_en_cola(escenario.servicio_a, a_las(9, 10))

        repartir(escenario, sup)

        assert asignado_a(turno) == "V2"

    def test_respeta_la_reserva_de_destino_fijo(
        self,
        escenario: Escenario,
        crear_usuario: CrearUsuario,
        hora: FijarHora,
        abierta: None,
        sup: User,
    ) -> None:
        automatica(escenario, SeleccionPuesto.MAYOR_TIEMPO)
        abrir_puestos(escenario, crear_usuario, hora, "V2", "V1")
        reservado = turno_en_cola(escenario.servicio_a, a_las(9, 10), ventanilla_fija=escenario.v1)

        repartir(escenario, sup)

        assert asignado_a(reservado) == "V1"

    def test_no_asigna_a_un_puesto_en_pausa_ni_ocupado(
        self,
        escenario: Escenario,
        crear_usuario: CrearUsuario,
        hora: FijarHora,
        abierta: None,
        sup: User,
    ) -> None:
        automatica(escenario, SeleccionPuesto.MAYOR_TIEMPO)
        ops = abrir_puestos(escenario, crear_usuario, hora, "V1", "V2")
        ops["V1"].cliente.post("/api/operador/puesto/pausa/")
        turnos = [turno_en_cola(escenario.servicio_a, a_las(9, m)) for m in (10, 11)]

        repartir(escenario, sup)

        assert [asignado_a(t) for t in turnos] == ["V2", None]

    def test_una_cola_a_solicitud_no_reparte(
        self,
        escenario: Escenario,
        crear_usuario: CrearUsuario,
        hora: FijarHora,
        abierta: None,
        sup: User,
    ) -> None:
        abrir_puestos(escenario, crear_usuario, hora, "V1")
        turno = turno_en_cola(escenario.servicio_a, a_las(9, 10))
        repartir(escenario, sup)
        assert asignado_a(turno) is None

    def test_sin_jornada_no_reparte(
        self, escenario: Escenario, crear_usuario: CrearUsuario, hora: FijarHora, sup: User
    ) -> None:
        automatica(escenario, SeleccionPuesto.MAYOR_TIEMPO)
        abrir_puestos(escenario, crear_usuario, hora, "V1")
        turno = turno_en_cola(escenario.servicio_a, a_las(9, 10))
        repartir(escenario, sup)
        assert asignado_a(turno) is None


class TestDisparadores:
    """Cada hecho que libera capacidad o agrega trabajo reparte en la misma transacción."""

    def test_terminar_un_turno_recibe_el_siguiente(
        self,
        escenario: Escenario,
        crear_usuario: CrearUsuario,
        hora: FijarHora,
        abierta: None,
    ) -> None:
        automatica(escenario, SeleccionPuesto.MAYOR_TIEMPO)
        ops = abrir_puestos(escenario, crear_usuario, hora, "V1")
        primero = turno_en_cola(escenario.servicio_a, a_las(9, 10))
        segundo = turno_en_cola(escenario.servicio_a, a_las(9, 11))
        ops["V1"].siguiente()
        for accion in ("llamar", "ausente"):
            ops["V1"].accion(accion, primero)
        assert asignado_a(segundo) == "V1"
        assert Evento.objects.filter(turno=segundo, tipo=TipoEvento.ASIGNACION).get().usuario == (
            ops["V1"].usuario
        )

    def test_reanudar_el_puesto_recibe_un_turno(
        self,
        escenario: Escenario,
        crear_usuario: CrearUsuario,
        hora: FijarHora,
        abierta: None,
    ) -> None:
        automatica(escenario, SeleccionPuesto.MAYOR_TIEMPO)
        ops = abrir_puestos(escenario, crear_usuario, hora, "V1")
        ops["V1"].cliente.post("/api/operador/puesto/pausa/")
        turno = turno_en_cola(escenario.servicio_a, a_las(9, 10))
        panel = ops["V1"].cliente.delete("/api/operador/puesto/pausa/").json()
        assert panel["turno"]["codigo"] == turno.codigo

    def test_abrir_el_puesto_recibe_un_turno(
        self, escenario: Escenario, crear_usuario: CrearUsuario, abierta: None
    ) -> None:
        automatica(escenario, SeleccionPuesto.MAYOR_TIEMPO)
        turno = turno_en_cola(escenario.servicio_a, a_las(9, 10))
        Operador(crear_usuario, "op1", escenario.v1)
        assert asignado_a(turno) == "V1"

    def test_abrir_la_jornada_reparte_lo_pendiente(
        self, escenario: Escenario, crear_usuario: CrearUsuario, sup: User
    ) -> None:
        automatica(escenario, SeleccionPuesto.MAYOR_TIEMPO)
        Operador(crear_usuario, "op1", escenario.v1)
        turno = turno_en_cola(escenario.servicio_a, a_las(9, 10))
        jornada.abrir(sup)
        assert asignado_a(turno) == "V1"
        assert Jornada.objects.count() == 1

    def test_emitir_en_el_totem_asigna_si_hay_puesto_libre(
        self,
        escenario: Escenario,
        crear_usuario: CrearUsuario,
        abierta: None,
        hora: FijarHora,
    ) -> None:
        from conftest import RUT, RUTA_MUESTRAS, Totem
        from flujos.models import Flujo
        from flujos.publicacion import publicar
        from flujos.tests.test_definicion import flujo_valido

        automatica(escenario, SeleccionPuesto.MAYOR_TIEMPO)
        Operador(crear_usuario, "op1", escenario.v1)
        flujo = Flujo.objects.create(nombre="Hall", borrador=flujo_valido())
        publicar(flujo.pk, User.objects.create_superuser("admin"))
        totem = Totem("T", flujo)

        totem.emitir(RUTA_MUESTRAS, RUT)

        turno = Turno.objects.get()
        assert (turno.estado, asignado_a(turno)) == (EstadoTurno.ASIGNADO, "V1")
        evento = Evento.objects.get(tipo=TipoEvento.ASIGNACION)
        assert evento.dispositivo == totem.dispositivo

    def test_en_una_cola_automatica_el_operador_igual_puede_pedir(
        self, escenario: Escenario, op1: Operador
    ) -> None:
        automatica(escenario, SeleccionPuesto.MAYOR_TIEMPO)
        turno_en_cola(escenario.servicio_a, a_las(9, 10))  # sin disparar el reparto
        assert op1.turno_siguiente() == "A001"
        evento = Evento.objects.get(tipo=TipoEvento.ASIGNACION)
        assert evento.detalle["asignacion"] == "solicitud"


class TestConfiguracion:
    def test_td17_cambiar_la_regla_queda_en_la_bitacora_y_no_toca_asignaciones(
        self, escenario: Escenario, op1: Operador
    ) -> None:
        turno = turno_en_cola(escenario.servicio_a, a_las(9, 0))
        op1.siguiente()
        admin = APIClient()
        admin.force_login(User.objects.create_superuser("admin"))
        cola = escenario.servicio_a.cola

        respuesta = admin.post(
            f"/admin/configuracion/cola/{cola.pk}/change/",
            {
                "nombre": cola.nombre,
                "orden": "emision",
                "regla_preferencial": "on",
                "asignacion": "automatica",
                "seleccion_puesto": "rotacion",
                "servicios-TOTAL_FORMS": "0",
                "servicios-INITIAL_FORMS": "0",
            },
        )

        assert respuesta.status_code == 302, respuesta.content.decode()[:3000]
        evento = Evento.objects.get(tipo=TipoEvento.CAMBIO_CONFIGURACION)
        assert evento.usuario is not None and evento.usuario.username == "admin"
        assert evento.detalle == {
            "modelo": "cola",
            "id": cola.pk,
            "cambios": {
                "regla_preferencial": True,
                "asignacion": "automatica",
                "seleccion_puesto": "rotacion",
            },
        }
        assert asignado_a(turno) == "V1"


@pytest.mark.django_db(transaction=True)
def test_un_puesto_ocupado_en_su_propia_solicitud_se_salta(
    escenario: Escenario, crear_usuario: CrearUsuario, hora: FijarHora
) -> None:
    """Si el operador de V2 está pidiendo a mano (fila bloqueada), el reparto sigue con V1."""
    import threading

    from django.db import transaction

    jornada.abrir(crear_usuario("sup", Rol.SUPERVISOR))
    automatica(escenario, SeleccionPuesto.MAYOR_TIEMPO)
    abrir_puestos(escenario, crear_usuario, hora, "V2", "V1")
    turno = turno_en_cola(escenario.servicio_a, a_las(9, 10))
    responsable = User.objects.get(username="sup")
    terminado = threading.Event()

    def repartir_en_otro_hilo() -> None:
        from django.db import connection

        try:
            with transaction.atomic():
                repartir(escenario, responsable)
        finally:
            connection.close()
            terminado.set()

    with transaction.atomic():
        Ventanilla.objects.select_for_update().get(pk=escenario.v2.pk)
        hilo = threading.Thread(target=repartir_en_otro_hilo)
        hilo.start()
        assert terminado.wait(timeout=5), "el reparto esperó el bloqueo de V2"
    hilo.join()

    assert asignado_a(turno) == "V1"
