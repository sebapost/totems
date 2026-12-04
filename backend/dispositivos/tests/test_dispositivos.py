"""TD-02: registro de dispositivos, ámbito por equipo y revocación (HU-14, CU-04)."""

from io import StringIO

import pytest
from django.contrib.auth.models import User
from django.core.management import call_command
from rest_framework.test import APIClient

from accesos.models import Rol
from conftest import CrearUsuario, Escenario, equipo, sesion
from dispositivos.models import Dispositivo, TipoDispositivo

pytestmark = pytest.mark.django_db


def registrar(nombre: str, tipo: str) -> tuple[int, str]:
    """Registra con el comando de administración y devuelve (id, token) leídos de su salida."""
    salida = StringIO()
    call_command("registrar_dispositivo", nombre, tipo, stdout=salida)
    campos = dict(linea.split(": ", 1) for linea in salida.getvalue().splitlines() if ": " in linea)
    return int(campos["id"]), campos["token"]


class TestIdentidad:
    def test_el_equipo_registrado_se_identifica_con_su_token(self) -> None:
        id_totem, token = registrar("Tótem hall", "totem")
        respuesta = equipo(token).get("/api/dispositivos/yo/")
        assert respuesta.status_code == 200
        assert respuesta.json() == {"id": id_totem, "nombre": "Tótem hall", "tipo": "totem"}

    def test_cada_equipo_tiene_su_propio_token(self) -> None:
        _, token_totem = registrar("Tótem hall", "totem")
        _, token_pantalla = registrar("Pantalla sala 1", "pantalla")
        assert token_totem != token_pantalla
        assert equipo(token_pantalla).get("/api/dispositivos/yo/").json()["tipo"] == "pantalla"

    @pytest.mark.parametrize(
        "encabezado", ["Dispositivo inventado", "Dispositivo", "Dispositivo a b", "Dispositivo ñ"]
    )
    def test_token_desconocido_o_mal_formado_se_rechaza(self, encabezado: str) -> None:
        registrar("Tótem hall", "totem")
        cliente = APIClient()
        cliente.credentials(HTTP_AUTHORIZATION=encabezado)
        assert cliente.get("/api/dispositivos/yo/").status_code == 403

    def test_el_tipo_debe_ser_totem_o_pantalla(self) -> None:
        with pytest.raises(Exception, match="tipo"):
            registrar("Impresora", "impresora")


class TestAmbito:
    def test_un_equipo_consulta_sus_datos(self) -> None:
        id_pantalla, token = registrar("Pantalla sala 1", "pantalla")
        respuesta = equipo(token).get(f"/api/dispositivos/{id_pantalla}/")
        assert respuesta.status_code == 200
        assert respuesta.json()["nombre"] == "Pantalla sala 1"

    def test_un_equipo_no_consulta_la_pantalla_de_otro(self) -> None:
        id_pantalla, _ = registrar("Pantalla sala 1", "pantalla")
        _, token_otra = registrar("Pantalla sala 2", "pantalla")
        assert equipo(token_otra).get(f"/api/dispositivos/{id_pantalla}/").status_code == 403

    def test_un_equipo_no_usa_la_api_de_usuarios(self, escenario: Escenario) -> None:
        _, token = registrar("Tótem hall", "totem")
        cliente = equipo(token)
        assert cliente.get("/api/auth/yo/").status_code == 403
        assert cliente.get("/api/operador/puestos/").status_code == 403
        respuesta = cliente.put("/api/operador/puesto/", {"ventanilla": escenario.v1.pk})
        assert respuesta.status_code == 403

    def test_un_usuario_no_usa_la_api_de_equipos(self, crear_usuario: CrearUsuario) -> None:
        id_pantalla, _ = registrar("Pantalla sala 1", "pantalla")
        cliente = sesion(crear_usuario("ana", Rol.ADMINISTRADOR))
        assert cliente.get("/api/dispositivos/yo/").status_code == 403
        assert cliente.get(f"/api/dispositivos/{id_pantalla}/").status_code == 403


class TestRevocacion:
    def test_revocar_desde_el_admin_invalida_el_token(self) -> None:
        id_totem, token = registrar("Tótem hall", "totem")
        _, token_otro = registrar("Tótem urgencia", "totem")
        admin = APIClient()
        admin.force_login(User.objects.create_superuser("admin", password="x"))
        respuesta = admin.post(
            "/admin/dispositivos/dispositivo/",
            {"action": "revocar", "_selected_action": [id_totem]},
        )
        assert respuesta.status_code == 302
        assert equipo(token).get("/api/dispositivos/yo/").status_code == 403
        assert equipo(token_otro).get("/api/dispositivos/yo/").status_code == 200

    def test_el_token_no_se_guarda_en_claro(self) -> None:
        id_totem, token = registrar("Tótem hall", "totem")
        dispositivo = Dispositivo.objects.get(pk=id_totem)
        assert token not in {str(valor) for valor in vars(dispositivo).values()}


@pytest.mark.django_db
def test_el_encabezado_del_equipo_prevalece_sobre_una_sesion_abierta(
    crear_usuario: CrearUsuario,
) -> None:
    """Un navegador con sesión de operador que además abre la pantalla de sala."""
    dispositivo, token = Dispositivo.registrar("Pantalla", TipoDispositivo.PANTALLA)
    cliente = sesion(crear_usuario("op1"))
    cliente.credentials(HTTP_AUTHORIZATION=f"Dispositivo {token}")
    respuesta = cliente.get("/api/dispositivos/yo/")
    assert respuesta.status_code == 200
    assert respuesta.json()["id"] == dispositivo.pk


class TestAltaDesdeElAdmin:
    def alta(self, nombre: str = "Tótem urgencia", tipo: str = "totem") -> tuple[int, str]:
        admin = APIClient()
        admin.force_login(User.objects.create_superuser("admin", password="x"))
        respuesta = admin.post(
            "/admin/dispositivos/dispositivo/add/", {"nombre": nombre, "tipo": tipo}
        )
        assert respuesta.status_code == 200
        assert "no-store" in respuesta["Cache-Control"]
        dispositivo = Dispositivo.objects.get(nombre=nombre)
        return dispositivo.pk, respuesta.context["token"]

    def test_el_token_mostrado_identifica_al_equipo(self) -> None:
        id_totem, token = self.alta()
        assert equipo(token).get("/api/dispositivos/yo/").json()["id"] == id_totem

    def test_el_token_no_se_vuelve_a_mostrar(self) -> None:
        id_totem, token = self.alta()
        admin = APIClient()
        admin.force_login(User.objects.get(username="admin"))
        for url in (
            "/admin/dispositivos/dispositivo/",
            f"/admin/dispositivos/dispositivo/{id_totem}/change/",
        ):
            assert token not in admin.get(url).content.decode()
        assert token not in str(dict(admin.session))
