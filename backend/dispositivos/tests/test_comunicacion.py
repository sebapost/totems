"""TD-32: última comunicación de tótems y pantallas y su estado de conexión."""

from datetime import datetime, timedelta

import pytest

from conftest import SANTIAGO, equipo
from dispositivos.conexion import LIMITE, Conexion, conexion
from dispositivos.models import Dispositivo, TipoDispositivo
from turnos import reloj

DIEZ = datetime(2026, 12, 2, 10, 0, tzinfo=SANTIAGO)


class TestEstadoDeConexion:
    def test_sin_comunicacion_registrada(self) -> None:
        assert conexion(None, DIEZ) is Conexion.NUNCA

    def test_en_linea_hasta_el_limite(self) -> None:
        assert conexion(DIEZ, DIEZ) is Conexion.EN_LINEA
        assert conexion(DIEZ - LIMITE, DIEZ) is Conexion.EN_LINEA

    def test_sin_comunicacion_pasado_el_limite(self) -> None:
        assert conexion(DIEZ - LIMITE - timedelta(seconds=1), DIEZ) is Conexion.SIN_COMUNICACION

    def test_el_limite_cubre_tres_latidos_perdidos(self) -> None:
        assert timedelta(minutes=3) == LIMITE


@pytest.mark.django_db
class TestRegistro:
    @pytest.fixture
    def reloj_en(self, monkeypatch: pytest.MonkeyPatch) -> list[datetime]:
        actual = [DIEZ]
        monkeypatch.setattr(reloj, "ahora", lambda: actual[0])
        return actual

    def test_cada_solicitud_del_equipo_registra_su_comunicacion(
        self, reloj_en: list[datetime]
    ) -> None:
        totem, token = Dispositivo.registrar("Tótem hall", TipoDispositivo.TOTEM)
        assert totem.ultima_comunicacion is None

        assert equipo(token).get("/api/dispositivos/yo/").status_code == 200

        totem.refresh_from_db()
        assert totem.ultima_comunicacion == DIEZ

    def test_no_escribe_en_cada_solicitud_sino_cada_medio_minuto(
        self, reloj_en: list[datetime]
    ) -> None:
        totem, token = Dispositivo.registrar("Tótem hall", TipoDispositivo.TOTEM)
        cliente = equipo(token)
        cliente.get("/api/dispositivos/yo/")

        reloj_en[0] = DIEZ + timedelta(seconds=30)
        cliente.get("/api/dispositivos/yo/")
        totem.refresh_from_db()
        assert totem.ultima_comunicacion == DIEZ

        reloj_en[0] = DIEZ + timedelta(seconds=31)
        cliente.get("/api/dispositivos/yo/")
        totem.refresh_from_db()
        assert totem.ultima_comunicacion == DIEZ + timedelta(seconds=31)

    def test_un_equipo_revocado_no_registra_comunicacion(self, reloj_en: list[datetime]) -> None:
        totem, token = Dispositivo.registrar("Tótem hall", TipoDispositivo.TOTEM)
        Dispositivo.objects.filter(pk=totem.pk).update(activo=False)

        assert equipo(token).get("/api/dispositivos/yo/").status_code == 403

        totem.refresh_from_db()
        assert totem.ultima_comunicacion is None
