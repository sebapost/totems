"""TD-21: apertura idempotente de la jornada (CP-14, primera parte)."""

from datetime import datetime
from functools import partial

import pytest
from django.contrib.auth.models import Permission
from django.utils import timezone

from accesos.models import Rol
from atencion import jornada
from atencion.models import Jornada
from auditoria.models import Evento, TipoEvento
from conftest import SANTIAGO, CrearUsuario, FijarHora, sesion, simultaneamente


@pytest.mark.django_db
class TestApertura:
    def test_el_supervisor_abre_y_reabrir_recupera_la_misma(
        self, crear_usuario: CrearUsuario
    ) -> None:
        cliente = sesion(crear_usuario("sup", Rol.SUPERVISOR))

        primera = cliente.post("/api/jornada/")
        segunda = cliente.post("/api/jornada/")

        assert primera.status_code == 201
        assert segunda.status_code == 200
        assert primera.json()["id"] == segunda.json()["id"]
        assert Jornada.objects.count() == 1
        evento = Evento.objects.get(tipo=TipoEvento.APERTURA_JORNADA)
        assert evento.usuario is not None and evento.usuario.username == "sup"

    def test_consultar_la_jornada_activa(self, crear_usuario: CrearUsuario) -> None:
        cliente = sesion(crear_usuario("op"))
        sin_jornada = cliente.get("/api/jornada/")
        assert sin_jornada.status_code == 404
        assert sin_jornada.json() == {"detail": "No hay una jornada abierta."}
        sesion(crear_usuario("sup", Rol.SUPERVISOR)).post("/api/jornada/")
        activa = cliente.get("/api/jornada/")
        assert activa.status_code == 200
        assert activa.json()["abierta_por"] == "sup"

    def test_un_operador_sin_permiso_no_abre(self, crear_usuario: CrearUsuario) -> None:
        respuesta = sesion(crear_usuario("op")).post("/api/jornada/")
        assert respuesta.status_code == 403
        assert respuesta.json() == {"detail": "No tiene permiso para abrir la jornada."}
        assert not Jornada.objects.exists()

    def test_un_operador_con_permiso_abre(self, crear_usuario: CrearUsuario) -> None:
        operador = crear_usuario("op")
        operador.user_permissions.add(Permission.objects.get(codename="abrir_jornada"))
        assert sesion(operador).post("/api/jornada/").status_code == 201

    def test_sin_sesion_no_se_consulta(self) -> None:
        from rest_framework.test import APIClient

        assert APIClient().get("/api/jornada/").status_code == 403

    def test_la_base_impide_dos_jornadas_activas(self, crear_usuario: CrearUsuario) -> None:
        from django.db import IntegrityError

        sup = crear_usuario("sup", Rol.SUPERVISOR)
        Jornada.objects.create(dia="2026-12-02", abierta_en=timezone.now(), abierta_por=sup)
        with pytest.raises(IntegrityError):
            Jornada.objects.create(dia="2026-12-02", abierta_en=timezone.now(), abierta_por=sup)

    def test_si_otra_solicitud_gana_la_carrera_se_recupera_la_suya(
        self, crear_usuario: CrearUsuario, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        sup = crear_usuario("sup", Rol.SUPERVISOR)
        ganadora = Jornada.objects.create(
            dia="2026-12-02", abierta_en=timezone.now(), abierta_por=sup
        )
        # La primera consulta no la ve (aún no se confirmaba); la segunda, sí.
        respuestas: list[Jornada | None] = [None, ganadora]
        monkeypatch.setattr(jornada, "activa", lambda: respuestas.pop(0))

        recuperada, creada = jornada.abrir(sup)

        assert (recuperada, creada) == (ganadora, False)
        assert not Evento.objects.filter(tipo=TipoEvento.APERTURA_JORNADA).exists()

    def test_si_falla_por_otra_razon_no_inventa_una_jornada(
        self, crear_usuario: CrearUsuario, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from django.db import IntegrityError

        sup = crear_usuario("sup", Rol.SUPERVISOR)
        monkeypatch.setattr(jornada, "activa", lambda: None)

        def fallar(**_: object) -> Jornada:
            raise IntegrityError("otra restricción")

        monkeypatch.setattr(Jornada.objects, "create", fallar)
        with pytest.raises(IntegrityError):
            jornada.abrir(sup)

    def test_la_apertura_usa_la_hora_del_servidor_y_queda_en_la_bitacora(
        self, crear_usuario: CrearUsuario, hora: FijarHora
    ) -> None:
        hora(5, 0, 30)
        abierta, _ = jornada.abrir(crear_usuario("sup", Rol.SUPERVISOR))
        evento = Evento.objects.get(tipo=TipoEvento.APERTURA_JORNADA)
        assert str(abierta.dia) == "2026-12-05"
        assert abierta.abierta_en == evento.momento == datetime(2026, 12, 5, 0, 30, tzinfo=SANTIAGO)
        assert evento.detalle == {"jornada": abierta.pk}
        assert str(abierta) == "Jornada del 05-12-2026"


@pytest.mark.django_db(transaction=True)
def test_cp14_aperturas_simultaneas_dejan_una_jornada(crear_usuario: CrearUsuario) -> None:
    clientes = [sesion(crear_usuario(n, Rol.SUPERVISOR)) for n in ("sup1", "sup2")]

    respuestas = simultaneamente([partial(c.post, "/api/jornada/") for c in clientes])

    assert len({r.json()["id"] for r in respuestas}) == 1
    assert Jornada.objects.filter(cerrada_en__isnull=True).count() == 1
    assert Evento.objects.filter(tipo=TipoEvento.APERTURA_JORNADA).count() == 1
