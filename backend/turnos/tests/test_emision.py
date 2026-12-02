"""TD-12/TD-14: emisión idempotente, códigos distinguibles y ficha por RUT.

Casos CP-04 (servicio deshabilitado), CP-06 (reintento) y CP-08 (ficha y bitácora).
"""

import copy
import threading
import uuid
from collections.abc import Callable, Iterator
from datetime import datetime
from functools import partial
from typing import TYPE_CHECKING, Any
from zoneinfo import ZoneInfo

import pytest
from django.contrib.auth.models import User
from django.db import connection
from rest_framework.test import APIClient

from auditoria.models import Evento, TipoEvento
from conftest import Escenario, equipo
from dispositivos.models import Dispositivo, TipoDispositivo
from flujos.models import Flujo
from flujos.publicacion import publicar
from flujos.tests.test_definicion import flujo_valido
from pacientes.models import FichaPaciente
from turnos import emision, reloj
from turnos.models import EstadoTurno, Turno

if TYPE_CHECKING:
    from rest_framework.response import _MonkeyPatchedResponse as Respuesta

pytestmark = pytest.mark.django_db

SANTIAGO = ZoneInfo("America/Santiago")
RUTA_FARMACIA = ["farmacia"]
RUTA_MUESTRAS = ["lab", "muestras", "general"]
RUTA_V1 = ["lab", "muestras", "v1"]
RUT = {"rut": "12.345.678-5"}


@pytest.fixture
def hora(monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[[int, int, int], None]]:
    """Reloj controlado. Por omisión, 2 de diciembre a las 10:00 en Santiago."""
    actual = [datetime(2026, 12, 2, 10, 0, tzinfo=SANTIAGO)]
    monkeypatch.setattr(reloj, "ahora", lambda: actual[0])

    def fijar(dia: int, horas: int, minutos: int) -> None:
        actual[0] = datetime(2026, 12, dia, horas, minutos, tzinfo=SANTIAGO)

    yield fijar


class Totem:
    def __init__(self, nombre: str, flujo: Flujo) -> None:
        self.dispositivo, token = Dispositivo.registrar(nombre, TipoDispositivo.TOTEM)
        self.dispositivo.flujo = flujo
        self.dispositivo.save()
        self.cliente = equipo(token)

    def version(self) -> int:
        version: int = self.cliente.get("/api/totem/flujo/").json()["version"]
        return version

    def emitir(
        self,
        ruta: list[str],
        datos: dict[str, str] | None = None,
        clave: str | None = None,
        version: int | None = None,
    ) -> "Respuesta":
        cuerpo: dict[str, Any] = {
            "clave": clave or str(uuid.uuid4()),
            "version": version or self.version(),
            "ruta": ruta,
            "datos": datos or {},
        }
        return self.cliente.post("/api/totem/emisiones/", cuerpo, format="json")


@pytest.fixture
def admin_user(db: None) -> User:
    return User.objects.create_superuser("admin", password="x")


@pytest.fixture
def flujo(escenario: Escenario, admin_user: User) -> Flujo:
    flujo = Flujo.objects.create(nombre="Hall", borrador=flujo_valido())
    publicar(flujo.pk, admin_user)
    return flujo


@pytest.fixture
def totem(flujo: Flujo, hora: Callable[[int, int, int], None]) -> Totem:
    return Totem("Tótem hall", flujo)


class TestCodigo:
    def test_el_codigo_del_totem_coincide_con_el_de_la_cola(self, totem: Totem) -> None:
        respuesta = totem.emitir(RUTA_MUESTRAS, RUT)
        assert respuesta.status_code == 201
        assert respuesta.json() == {
            "codigo": "A001",
            "servicio": "Servicio A",
            "emitido_en": "2026-12-02T10:00:00-03:00",
            "ventanilla": None,
        }
        turno = Turno.objects.get()
        assert (turno.codigo, turno.cola.nombre, turno.estado) == (
            "A001",
            "Cola A",
            EstadoTurno.PENDIENTE,
        )

    def test_cada_servicio_numera_por_separado(self, totem: Totem) -> None:
        codigos = [
            totem.emitir(ruta, datos).json()["codigo"]
            for ruta, datos in ((RUTA_MUESTRAS, RUT), (RUTA_FARMACIA, {}), (RUTA_MUESTRAS, RUT))
        ]
        assert codigos == ["A001", "B001", "A002"]

    def test_la_numeracion_reinicia_cada_dia(
        self, totem: Totem, hora: Callable[[int, int, int], None]
    ) -> None:
        totem.emitir(RUTA_FARMACIA)
        hora(3, 9, 0)
        assert totem.emitir(RUTA_FARMACIA).json()["codigo"] == "B001"

    def test_el_boton_con_ventanilla_fija_reserva_el_turno(self, totem: Totem) -> None:
        respuesta = totem.emitir(RUTA_V1, RUT)
        assert respuesta.json()["ventanilla"] == "Ventanilla 1"
        assert Turno.objects.get().ventanilla_fija is not None

    def test_sin_destino_fijo_el_turno_queda_en_la_cola(self, totem: Totem) -> None:
        totem.emitir(RUTA_MUESTRAS, RUT)
        assert Turno.objects.get().ventanilla_fija is None


class TestIdempotencia:
    def test_repetir_la_solicitud_recupera_el_mismo_turno(self, totem: Totem) -> None:
        clave = str(uuid.uuid4())
        primera = totem.emitir(RUTA_MUESTRAS, RUT, clave=clave)
        segunda = totem.emitir(RUTA_MUESTRAS, RUT, clave=clave)
        assert (primera.status_code, segunda.status_code) == (201, 200)
        assert primera.json() == segunda.json()
        assert Turno.objects.count() == 1
        assert Evento.objects.filter(tipo=TipoEvento.EMISION).count() == 1

    def test_la_misma_clave_en_otro_totem_es_otra_solicitud(
        self, totem: Totem, flujo: Flujo
    ) -> None:
        otro = Totem("Tótem 2", flujo)
        clave = str(uuid.uuid4())
        totem.emitir(RUTA_FARMACIA, clave=clave)
        assert otro.emitir(RUTA_FARMACIA, clave=clave).json()["codigo"] == "B002"


class TestRecuperacionDeCarrera:
    def test_si_otro_reintento_gano_la_carrera_devuelve_su_turno(
        self, totem: Totem, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Abre a propósito la ventana entre la verificación inicial y la inserción."""
        clave = str(uuid.uuid4())
        totem.emitir(RUTA_MUESTRAS, RUT, clave=clave)
        original = emision._ya_emitido
        llamadas: list[int] = []

        def no_lo_ve_la_primera_vez(*args: Any) -> Turno | None:
            llamadas.append(1)
            return None if len(llamadas) == 1 else original(*args)

        monkeypatch.setattr(emision, "_ya_emitido", no_lo_ve_la_primera_vez)
        respuesta = totem.emitir(RUTA_MUESTRAS, RUT, clave=clave)
        assert (respuesta.status_code, respuesta.json()["codigo"]) == (200, "A001")
        assert Turno.objects.count() == 1
        assert Evento.objects.filter(tipo=TipoEvento.EMISION).count() == 1


class TestValidacion:
    def test_una_sesion_conserva_su_version_tras_publicar_otra(
        self, totem: Totem, flujo: Flujo, admin_user: User
    ) -> None:
        version_de_la_sesion = totem.version()
        nuevo = copy.deepcopy(flujo_valido())
        nuevo["pantallas"][0]["titulo"] = "Bienvenido"
        flujo.borrador = nuevo
        flujo.save()
        publicar(flujo.pk, admin_user)
        respuesta = totem.emitir(RUTA_FARMACIA, version=version_de_la_sesion)
        assert respuesta.status_code == 201

    def test_version_de_otro_flujo_se_rechaza(self, totem: Totem, admin_user: User) -> None:
        otro = Flujo.objects.create(nombre="Urgencia", borrador=flujo_valido())
        ajena = publicar(otro.pk, admin_user)
        respuesta = totem.emitir(RUTA_FARMACIA, version=ajena.pk)
        assert respuesta.status_code == 409
        assert not Turno.objects.exists()

    @pytest.mark.parametrize(
        "ruta",
        [[], ["lab"], ["inexistente"], ["lab", "farmacia"], ["farmacia", "lab"], "farmacia"],
    )
    def test_ruta_que_no_termina_en_un_servicio_se_rechaza(self, totem: Totem, ruta: Any) -> None:
        respuesta = totem.emitir(ruta)
        assert respuesta.status_code == 400
        assert "ruta" in respuesta.json()
        assert not Turno.objects.exists()

    @pytest.mark.parametrize(
        ("datos", "error"),
        [
            ({}, "obligatorio"),
            ({"rut": "12.345.678-4"}, "verificador"),
            ({"rut": " "}, "obligatorio"),
            ({"rut": "abc"}, "formato"),
        ],
    )
    def test_rut_obligatorio_identifica_el_campo(
        self, totem: Totem, datos: dict[str, str], error: str
    ) -> None:
        respuesta = totem.emitir(RUTA_MUESTRAS, datos)
        assert respuesta.status_code == 400
        assert error in respuesta.json()["campos"]["rut"]
        assert not Turno.objects.exists()

    def test_el_rut_de_una_pantalla_anterior_llega_al_boton_de_servicio(
        self, flujo: Flujo, admin_user: User, hora: Any
    ) -> None:
        """Categoría → RUT → servicio en una pantalla posterior (CP-05)."""
        datos = copy.deepcopy(flujo_valido())
        rut = next(p for p in datos["pantallas"] if p["id"] == "rut")
        datos["pantallas"].append(
            {"id": "servicios", "titulo": "Servicio", "botones": rut["botones"]}
        )
        rut["botones"] = [{"id": "seguir", "texto": "Continuar", "ir_a": "servicios"}]
        flujo.borrador = datos
        flujo.save()
        publicar(flujo.pk, admin_user)
        totem = Totem("Tótem 2", flujo)
        respuesta = totem.emitir(["lab", "muestras", "seguir", "general"], RUT)
        assert respuesta.status_code == 201
        assert Turno.objects.get().ficha is not None
        assert totem.emitir(["lab", "muestras", "seguir", "general"], {}).status_code == 400

    def test_valida_todos_los_campos_aunque_uno_opcional_venga_vacio(
        self, flujo: Flujo, admin_user: User, hora: Any
    ) -> None:
        datos = copy.deepcopy(flujo_valido())
        rut = next(p for p in datos["pantallas"] if p["id"] == "rut")
        rut["campos"].insert(0, {"id": "acompanante", "tipo": "rut", "etiqueta": "RUT acompañante"})
        flujo.borrador = datos
        flujo.save()
        publicar(flujo.pk, admin_user)
        respuesta = Totem("Tótem 2", flujo).emitir(RUTA_MUESTRAS, {"rut": "12.345.678-4"})
        assert respuesta.status_code == 400
        assert set(respuesta.json()["campos"]) == {"rut"}

    def test_datos_que_el_flujo_no_pide_se_rechazan(self, totem: Totem) -> None:
        respuesta = totem.emitir(RUTA_FARMACIA, {"rut": "12.345.678-5"})
        assert respuesta.status_code == 400
        assert "rut" in respuesta.json()["campos"]

    @pytest.mark.parametrize(
        "cuerpo",
        [{}, {"clave": "no-es-uuid", "version": 1, "ruta": ["farmacia"], "datos": {}}],
    )
    def test_solicitud_mal_formada(self, totem: Totem, cuerpo: dict[str, Any]) -> None:
        assert totem.cliente.post("/api/totem/emisiones/", cuerpo, format="json").status_code == 400


class TestDisponibilidad:
    def test_cp04_servicio_deshabilitado_no_emite_y_conserva_los_turnos(
        self, totem: Totem, escenario: Escenario
    ) -> None:
        totem.emitir(RUTA_MUESTRAS, RUT)
        escenario.servicio_a.habilitado = False
        escenario.servicio_a.save()
        respuesta = totem.emitir(RUTA_MUESTRAS, RUT)
        assert respuesta.status_code == 409
        assert "disponible" in respuesta.json()["detail"]
        assert list(Turno.objects.values_list("codigo", "estado")) == [
            ("A001", EstadoTurno.PENDIENTE)
        ]

    def test_fuera_del_horario_no_emite(
        self, totem: Totem, hora: Callable[[int, int, int], None]
    ) -> None:
        hora(2, 17, 0)
        assert totem.emitir(RUTA_FARMACIA).status_code == 409

    def test_ventanilla_fija_que_dejo_de_atender_el_servicio(
        self, totem: Totem, escenario: Escenario
    ) -> None:
        escenario.v1.servicios.clear()
        assert totem.emitir(RUTA_V1, RUT).status_code == 409


class TestFichaYBitacora:
    def test_cp08_dos_formatos_del_mismo_rut_comparten_ficha(self, totem: Totem) -> None:
        totem.emitir(RUTA_MUESTRAS, {"rut": "12.345.678-5"})
        totem.emitir(RUTA_MUESTRAS, {"rut": "123456785"})
        totem.emitir(RUTA_FARMACIA)
        ficha = FichaPaciente.objects.get()
        assert ficha.rut == "12345678-5"
        assert sorted(Turno.objects.filter(ficha=ficha).values_list("codigo", flat=True)) == [
            "A001",
            "A002",
        ]
        assert Turno.objects.get(codigo="B001").ficha is None

    def test_la_bitacora_registra_la_emision_sin_el_rut(self, totem: Totem) -> None:
        totem.emitir(RUTA_MUESTRAS, RUT)
        turno = Turno.objects.get()
        evento = Evento.objects.get(tipo=TipoEvento.EMISION)
        assert (evento.turno, evento.dispositivo) == (turno, turno.dispositivo)
        assert evento.momento == reloj.ahora()
        assert evento.detalle == {"codigo": "A001", "servicio": "A"}


class TestAcceso:
    def test_una_pantalla_no_emite(self, flujo: Flujo, hora: Any) -> None:
        _, token = Dispositivo.registrar("Pantalla", TipoDispositivo.PANTALLA)
        respuesta = equipo(token).post("/api/totem/emisiones/", {}, format="json")
        assert respuesta.status_code == 403

    def test_un_totem_revocado_no_emite(self, totem: Totem) -> None:
        version = totem.version()
        Dispositivo.objects.filter(pk=totem.dispositivo.pk).update(activo=False)
        assert totem.emitir(RUTA_FARMACIA, version=version).status_code == 403

    def test_un_usuario_no_emite(self, flujo: Flujo, admin_user: User) -> None:
        cliente = APIClient()
        cliente.force_login(admin_user)
        assert cliente.post("/api/totem/emisiones/", {}, format="json").status_code == 403


@pytest.mark.django_db(transaction=True)
class TestConcurrencia:
    def correr(self, acciones: list[Callable[[], "Respuesta"]]) -> list["Respuesta"]:
        barrera = threading.Barrier(len(acciones))
        respuestas: list[Respuesta] = []

        def correr(accion: Callable[[], "Respuesta"]) -> None:
            barrera.wait()
            try:
                respuestas.append(accion())
            finally:
                connection.close()

        hilos = [threading.Thread(target=correr, args=(a,)) for a in acciones]
        for hilo in hilos:
            hilo.start()
        for hilo in hilos:
            hilo.join()
        return respuestas

    def test_reintentos_simultaneos_crean_un_solo_turno(self, totem: Totem) -> None:
        clave, version = str(uuid.uuid4()), totem.version()
        respuestas = self.correr(
            [lambda: totem.emitir(RUTA_MUESTRAS, RUT, clave=clave, version=version)] * 4
        )
        assert {r.json()["codigo"] for r in respuestas} == {"A001"}
        assert Turno.objects.count() == 1
        assert Evento.objects.filter(tipo=TipoEvento.EMISION).count() == 1

    def test_emisiones_simultaneas_reciben_codigos_distintos_y_una_ficha(
        self, totem: Totem
    ) -> None:
        version = totem.version()
        rut_en_dos_formatos = [{"rut": "12.345.678-5"}, {"rut": "123456785"}] * 2
        respuestas = self.correr(
            [
                partial(totem.emitir, RUTA_MUESTRAS, datos, version=version)
                for datos in rut_en_dos_formatos
            ]
        )
        assert sorted(r.json()["codigo"] for r in respuestas) == ["A001", "A002", "A003", "A004"]
        assert FichaPaciente.objects.count() == 1
