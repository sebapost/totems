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


def test_un_equipo_no_se_da_de_alta_desde_el_admin(admin: APIClient) -> None:
    # El alta entrega un token que solo muestra el comando registrar_dispositivo.
    assert admin.get("/admin/dispositivos/dispositivo/add/").status_code == 403
