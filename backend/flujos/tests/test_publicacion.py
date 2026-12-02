"""TD-06 / CP-03: publicación por perfil compartido o individual, con versión por sesión."""

import copy
from typing import Any

import pytest
from django.contrib.auth.models import User
from rest_framework.test import APIClient

from auditoria.models import Evento, TipoEvento
from conftest import Escenario, equipo
from dispositivos.models import Dispositivo, TipoDispositivo
from flujos.models import Flujo
from flujos.tests.test_definicion import flujo_valido

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin() -> APIClient:
    cliente = APIClient()
    cliente.force_login(User.objects.create_superuser("admin", password="x"))
    return cliente


def publicar(admin: APIClient, *flujos: Flujo) -> str:
    respuesta = admin.post(
        "/admin/flujos/flujo/",
        {"action": "publicar", "_selected_action": [f.pk for f in flujos]},
        follow=True,
    )
    assert respuesta.status_code == 200
    return str(respuesta.content.decode())


def totem(nombre: str, flujo: Flujo | None) -> str:
    dispositivo, token = Dispositivo.registrar(nombre, TipoDispositivo.TOTEM)
    dispositivo.flujo = flujo
    dispositivo.save()
    return token


def flujo_del_totem(token: str) -> dict[str, Any]:
    respuesta = equipo(token).get("/api/totem/flujo/")
    assert respuesta.status_code == 200, respuesta.content
    datos: dict[str, Any] = respuesta.json()
    return datos


def test_cp03_cambios_solo_llegan_a_los_totems_del_perfil(
    escenario: Escenario, admin: APIClient
) -> None:
    compartido = Flujo.objects.create(nombre="Hall", borrador=flujo_valido())
    individual = Flujo.objects.create(nombre="Urgencia", borrador=flujo_valido())
    t1, t2, t3 = totem("T1", compartido), totem("T2", compartido), totem("T3", individual)
    publicar(admin, compartido, individual)

    sesion_abierta = flujo_del_totem(t1)
    assert sesion_abierta["numero"] == 1

    nuevo = copy.deepcopy(flujo_valido())
    nuevo["pantallas"][0]["titulo"] = "Bienvenido"
    compartido.borrador = nuevo
    compartido.save()
    publicar(admin, compartido)

    for token in (t1, t2):
        vigente = flujo_del_totem(token)
        assert vigente["numero"] == 2
        assert vigente["definicion"]["pantallas"][0]["titulo"] == "Bienvenido"
    assert flujo_del_totem(t3)["numero"] == 1
    assert flujo_del_totem(t3)["definicion"]["pantallas"][0]["titulo"] == "¿Qué necesita?"
    assert sesion_abierta["version"] != flujo_del_totem(t1)["version"]


def test_flujo_invalido_se_rechaza_identificando_el_paso(
    escenario: Escenario, admin: APIClient
) -> None:
    flujo = Flujo.objects.create(nombre="Hall", borrador=flujo_valido())
    token = totem("T1", flujo)
    publicar(admin, flujo)
    roto = copy.deepcopy(flujo_valido())
    roto["pantallas"][1]["botones"][0]["ir_a"] = "fantasma"
    flujo.borrador = roto
    flujo.save()

    pagina = publicar(admin, flujo)

    assert "fantasma" in pagina
    assert "muestras" in pagina
    assert flujo_del_totem(token)["numero"] == 1


def test_publicar_sin_cambios_no_crea_otra_version(escenario: Escenario, admin: APIClient) -> None:
    flujo = Flujo.objects.create(nombre="Hall", borrador=flujo_valido())
    publicar(admin, flujo)
    publicar(admin, flujo)
    assert flujo.versiones.count() == 1


def test_la_publicacion_queda_en_la_bitacora(escenario: Escenario, admin: APIClient) -> None:
    flujo = Flujo.objects.create(nombre="Hall", borrador=flujo_valido())
    publicar(admin, flujo)
    evento = Evento.objects.get(tipo=TipoEvento.PUBLICACION_FLUJO)
    assert evento.usuario is not None and evento.usuario.username == "admin"
    assert evento.detalle == {"flujo": flujo.pk, "version": 1}
    version = flujo.versiones.get()
    assert version.publicada_por is not None and version.publicada_por.username == "admin"


def test_totem_sin_flujo_publicado(escenario: Escenario) -> None:
    sin_flujo = totem("T1", None)
    sin_publicar = totem("T2", Flujo.objects.create(nombre="Hall", borrador=flujo_valido()))
    assert equipo(sin_flujo).get("/api/totem/flujo/").status_code == 404
    assert equipo(sin_publicar).get("/api/totem/flujo/").status_code == 404


def test_una_pantalla_no_consulta_flujos(escenario: Escenario) -> None:
    _, token = Dispositivo.registrar("Pantalla", TipoDispositivo.PANTALLA)
    assert equipo(token).get("/api/totem/flujo/").status_code == 403


def test_solo_un_totem_puede_tener_flujo(escenario: Escenario) -> None:
    from django.db import IntegrityError

    pantalla, _ = Dispositivo.registrar("Pantalla", TipoDispositivo.PANTALLA)
    pantalla.flujo = Flujo.objects.create(nombre="Hall", borrador=flujo_valido())
    with pytest.raises(IntegrityError):
        pantalla.save()


class TestEditor:
    def test_la_previsualizacion_de_un_borrador_roto_explica_el_error(
        self, escenario: Escenario, admin: APIClient
    ) -> None:
        flujo = Flujo.objects.create(nombre="Hall", borrador={"inicio": "x"})
        respuesta = admin.get(f"/admin/flujos/flujo/{flujo.pk}/previsualizar/")
        assert "errornote" in respuesta.content.decode()
        assert "pantallas" in respuesta.content.decode()

    def test_guardar_un_borrador_mal_formado_muestra_el_error(self, admin: APIClient) -> None:
        respuesta = admin.post(
            "/admin/flujos/flujo/add/", {"nombre": "Hall", "borrador": '{"inicio": "x"}'}
        )
        assert respuesta.status_code == 200
        assert "pantallas" in respuesta.content.decode()
        assert not Flujo.objects.exists()

    def test_la_previsualizacion_muestra_pantallas_y_destinos(
        self, escenario: Escenario, admin: APIClient
    ) -> None:
        flujo = Flujo.objects.create(nombre="Hall", borrador=flujo_valido())
        respuesta = admin.get(f"/admin/flujos/flujo/{flujo.pk}/previsualizar/")
        contenido = respuesta.content.decode()
        assert respuesta.status_code == 200
        for texto in (
            "¿Qué necesita?",
            "Laboratorio",
            "Ingrese su RUT",
            "Servicio A",
            "Ventanilla 1",
        ):
            assert texto in contenido
