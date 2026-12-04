"""El administrador gestiona catálogos, autorizaciones y equipos desde Django Admin."""

import pytest
from django.contrib.auth.models import User
from rest_framework.test import APIClient

from accesos.models import Rol
from conftest import CrearUsuario, Escenario
from dispositivos.models import Dispositivo, TipoDispositivo

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin() -> APIClient:
    cliente = APIClient()
    cliente.force_login(User.objects.create_superuser("admin", password="x"))
    return cliente


@pytest.mark.parametrize(
    ("ruta", "texto"),
    [
        ("configuracion/cola/", "Cola A"),
        ("configuracion/servicio/", "Servicio A"),
        ("configuracion/ventanilla/", "V3"),
        ("accesos/autorizacionpuesto/", "ana → V1"),
        ("dispositivos/dispositivo/", "Pantalla sala 1 (Pantalla informativa)"),
    ],
)
def test_los_listados_muestran_cada_registro(
    admin: APIClient, escenario: Escenario, crear_usuario: CrearUsuario, ruta: str, texto: str
) -> None:
    crear_usuario("ana", Rol.OPERADOR, puestos=(escenario.v1,))
    Dispositivo.registrar("Pantalla sala 1", TipoDispositivo.PANTALLA)
    respuesta = admin.get(f"/admin/{ruta}")
    assert respuesta.status_code == 200
    assert texto in respuesta.content.decode()


def test_el_alta_de_equipo_no_pide_el_token(admin: APIClient) -> None:
    # El token lo genera el servidor y se muestra una sola vez al guardar.
    formulario = admin.get("/admin/dispositivos/dispositivo/add/").content.decode()
    assert 'name="nombre"' in formulario
    assert "huella_token" not in formulario


@pytest.mark.parametrize("ruta", ["turnos/turno", "auditoria/evento", "atencion/jornada"])
def test_turnos_bitacora_y_jornadas_son_de_solo_lectura(admin: APIClient, ruta: str) -> None:
    from django.contrib import admin as sitio

    from atencion.models import Jornada
    from auditoria.models import Evento
    from turnos.models import Turno

    modelo = {"turnos/turno": Turno, "auditoria/evento": Evento, "atencion/jornada": Jornada}[ruta]
    modelo_admin = sitio.site._registry[modelo]
    peticion = admin.get(f"/admin/{ruta}/").wsgi_request
    assert admin.get(f"/admin/{ruta}/add/").status_code == 403
    assert not modelo_admin.has_change_permission(peticion)
    assert not modelo_admin.has_delete_permission(peticion)


def test_las_versiones_publicadas_no_se_crean_a_mano(admin: APIClient) -> None:
    """Solo la acción Publicar, que valida el flujo, crea versiones."""
    from django.contrib import admin as sitio

    from flujos.models import Flujo

    inline = sitio.site._registry[Flujo].get_inline_instances(admin.get("/admin/").wsgi_request)[0]
    flujo = Flujo.objects.create(nombre="Hall")
    peticion = admin.get(f"/admin/flujos/flujo/{flujo.pk}/change/").wsgi_request
    assert not inline.has_add_permission(peticion, flujo)


def test_el_listado_de_equipos_muestra_su_conexion(admin: APIClient) -> None:
    from conftest import equipo

    _, token = Dispositivo.registrar("Tótem hall", TipoDispositivo.TOTEM)
    Dispositivo.registrar("Pantalla sala 1", TipoDispositivo.PANTALLA)
    equipo(token).get("/api/dispositivos/yo/")

    contenido = admin.get("/admin/dispositivos/dispositivo/").content.decode()

    assert contenido.count("En línea") == 1
    assert contenido.count("Nunca se ha conectado") == 1


class TestAltaDeEquipo:
    def alta(self, admin: APIClient, **datos: str) -> str:
        respuesta = admin.post("/admin/dispositivos/dispositivo/add/", datos)
        assert respuesta.status_code == 200
        return str(respuesta.content.decode())

    def test_la_pagina_del_token_tiene_titulo(self, admin: APIClient) -> None:
        pagina = self.alta(admin, nombre="Tótem urgencia", tipo="totem")
        assert "<title>Equipo registrado | " in pagina

    def test_una_pantalla_con_flujo_explica_el_motivo(
        self, admin: APIClient, escenario: Escenario
    ) -> None:
        from flujos.models import Flujo

        flujo = Flujo.objects.create(nombre="Hall")
        pagina = self.alta(admin, nombre="Pantalla sala 2", tipo="pantalla", flujo=str(flujo.pk))
        assert "Solo un tótem puede tener flujo." in pagina
        assert not Dispositivo.objects.filter(nombre="Pantalla sala 2").exists()


def test_el_listado_de_equipos_rotula_la_ultima_comunicacion(admin: APIClient) -> None:
    Dispositivo.registrar("Tótem hall", TipoDispositivo.TOTEM)
    assert "Última comunicación" in admin.get("/admin/dispositivos/dispositivo/").content.decode()
