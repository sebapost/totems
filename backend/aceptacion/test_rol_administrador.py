"""El rol administrador configura el sistema desde Django Admin sin ser superusuario.

EETT §2: configura servicios, colas, flujos, tótems, pantallas, ventanillas y
permisos; consulta la bitácora y el estado de los dispositivos (HU-14, PR-14).
"""

from typing import Any

import pytest
from django.contrib import admin as sitio
from django.contrib.auth.models import User
from django.test import Client, RequestFactory

from accesos.models import Rol
from conftest import CLAVE, CrearUsuario
from dispositivos.models import Dispositivo
from flujos.admin import FlujoAdmin
from flujos.models import Flujo

pytestmark = pytest.mark.django_db

CONFIGURACION = [
    "configuracion/cola",
    "configuracion/servicio",
    "configuracion/ventanilla",
    "accesos/autorizacionpuesto",
    "dispositivos/dispositivo",
    "flujos/flujo",
    "sala/vistasala",
    "auth/user",
]
CONSULTA = ["turnos/turno", "auditoria/evento", "atencion/jornada"]


def entrar(usuario: str) -> Client:
    """Entra por el formulario del admin, como una persona."""
    cliente = Client()
    respuesta = cliente.post("/admin/login/?next=/admin/", {"username": usuario, "password": CLAVE})
    assert respuesta.status_code == 302, "no pudo entrar al admin"
    return cliente


@pytest.fixture
def administrador(crear_usuario: CrearUsuario) -> Client:
    usuario = crear_usuario("ada", Rol.ADMINISTRADOR)
    assert not (usuario.is_staff or usuario.is_superuser)
    return entrar("ada")


@pytest.mark.parametrize("ruta", CONFIGURACION)
def test_configura_cada_catalogo(administrador: Client, ruta: str) -> None:
    assert administrador.get(f"/admin/{ruta}/").status_code == 200
    assert administrador.get(f"/admin/{ruta}/add/").status_code == 200


@pytest.mark.parametrize("ruta", CONSULTA)
def test_consulta_turnos_bitacora_y_jornadas_sin_modificarlos(
    administrador: Client, ruta: str
) -> None:
    assert administrador.get(f"/admin/{ruta}/").status_code == 200
    assert administrador.get(f"/admin/{ruta}/add/").status_code == 403


def test_da_de_alta_un_equipo(administrador: Client) -> None:
    respuesta = administrador.post(
        "/admin/dispositivos/dispositivo/add/", {"nombre": "Tótem urgencia", "tipo": "totem"}
    )
    assert respuesta.status_code == 200
    assert Dispositivo.objects.filter(nombre="Tótem urgencia").exists()


@pytest.mark.parametrize("rol", [Rol.OPERADOR, Rol.SUPERVISOR, None])
def test_los_demas_no_entran_al_admin(crear_usuario: CrearUsuario, rol: Rol | None) -> None:
    crear_usuario("otro", rol)
    respuesta = Client().post("/admin/login/", {"username": "otro", "password": CLAVE})
    assert respuesta.status_code == 200  # vuelve al formulario con el error
    assert "_auth_user_id" not in respuesta.wsgi_request.session


def test_un_administrador_desactivado_no_entra(crear_usuario: CrearUsuario) -> None:
    usuario = crear_usuario("ada", Rol.ADMINISTRADOR)
    usuario.is_active = False
    usuario.save()
    respuesta = Client().post("/admin/login/", {"username": "ada", "password": CLAVE})
    assert "_auth_user_id" not in respuesta.wsgi_request.session


class TestSinEscalada:
    def test_no_se_otorga_superusuario_ni_permisos_sueltos(
        self, administrador: Client, crear_usuario: CrearUsuario
    ) -> None:
        operador = crear_usuario("olga", Rol.OPERADOR)
        formulario = administrador.get(f"/admin/auth/user/{operador.pk}/change/").content.decode()
        assert 'name="groups"' in formulario
        assert 'name="is_superuser"' not in formulario
        assert 'name="is_staff"' not in formulario

    def test_no_modifica_a_un_superusuario(self, administrador: Client) -> None:
        raiz = User.objects.create_superuser("raiz", password="x")
        assert administrador.get(f"/admin/auth/user/{raiz.pk}/change/").status_code == 200
        respuesta = administrador.post(
            f"/admin/auth/user/{raiz.pk}/password/",
            {"password1": "otra-clave-larga-9", "password2": "otra-clave-larga-9"},
        )
        assert respuesta.status_code == 403
        raiz.refresh_from_db()
        assert raiz.check_password("x")

    def test_el_superusuario_conserva_todo(self) -> None:
        User.objects.create_superuser("raiz", password=CLAVE)
        formulario = entrar("raiz").get("/admin/auth/user/add/")
        assert formulario.status_code == 200


def peticion_de(usuario: User) -> Any:
    peticion = RequestFactory().get("/admin/")
    peticion.user = usuario
    return peticion


class TestAccionesExigenPermisoDeCambio:
    """Quien solo puede ver no publica flujos ni revoca equipos."""

    @pytest.fixture
    def solo_lectura(self) -> User:
        from django.contrib.auth.models import Permission

        usuario = User.objects.create_user("vera", is_staff=True)
        usuario.user_permissions.set(
            Permission.objects.filter(codename__in=["view_flujo", "view_dispositivo"])
        )
        return User.objects.get(pk=usuario.pk)  # sin caché de permisos

    def test_publicar(self, solo_lectura: User) -> None:
        acciones = sitio.site._registry[Flujo].get_actions(peticion_de(solo_lectura))
        assert "publicar" not in acciones

    def test_revocar(self, solo_lectura: User) -> None:
        acciones = sitio.site._registry[Dispositivo].get_actions(peticion_de(solo_lectura))
        assert "revocar" not in acciones

    def test_la_vista_previa_exige_ver_flujos(self) -> None:
        from django.core.exceptions import PermissionDenied

        sin_permisos = User.objects.create_user("sin", is_staff=True)
        flujo = Flujo.objects.create(nombre="Hall")
        with pytest.raises(PermissionDenied):
            FlujoAdmin(Flujo, sitio.site).vista_previa(peticion_de(sin_permisos), flujo.pk)


class TestPermisosDeJornada:
    """El administrador habilita a un operador para abrir o cerrar la jornada, y nada más."""

    def formulario(self, operador: User) -> dict[str, Any]:
        return {
            "username": operador.username,
            "is_active": "on",
            "groups": [g.pk for g in operador.groups.all()],
            "date_joined_0": "2026-12-01",
            "date_joined_1": "08:00:00",
            "initial-date_joined_0": "2026-12-01",
            "initial-date_joined_1": "08:00:00",
        }

    def test_ofrece_solo_los_permisos_de_jornada(
        self, administrador: Client, crear_usuario: CrearUsuario
    ) -> None:
        operador = crear_usuario("olga", Rol.OPERADOR)
        pagina = administrador.get(f"/admin/auth/user/{operador.pk}/change/").content.decode()
        assert 'name="user_permissions"' in pagina
        assert "Puede abrir la jornada" in pagina
        assert "Puede cerrar la jornada" in pagina
        assert "Can delete turno" not in pagina and "Can add user" not in pagina

    def test_otorga_abrir_la_jornada(
        self, administrador: Client, crear_usuario: CrearUsuario
    ) -> None:
        from django.contrib.auth.models import Permission

        operador = crear_usuario("olga", Rol.OPERADOR)
        abrir = Permission.objects.get(codename="abrir_jornada")
        datos = self.formulario(operador) | {"user_permissions": [abrir.pk]}

        respuesta = administrador.post(f"/admin/auth/user/{operador.pk}/change/", datos)

        assert respuesta.status_code == 302, respuesta.content.decode()[:2000]
        assert User.objects.get(pk=operador.pk).has_perm("atencion.abrir_jornada")

    def test_no_otorga_otro_permiso(
        self, administrador: Client, crear_usuario: CrearUsuario
    ) -> None:
        from django.contrib.auth.models import Permission

        operador = crear_usuario("olga", Rol.OPERADOR)
        borrar = Permission.objects.get(codename="delete_turno")
        datos = self.formulario(operador) | {"user_permissions": [borrar.pk]}

        administrador.post(f"/admin/auth/user/{operador.pk}/change/", datos)

        assert not User.objects.get(pk=operador.pk).has_perm("turnos.delete_turno")

    def test_conserva_los_que_otorgo_un_superusuario(
        self, administrador: Client, crear_usuario: CrearUsuario
    ) -> None:
        from django.contrib.auth.models import Permission

        operador = crear_usuario("olga", Rol.OPERADOR)
        operador.user_permissions.add(Permission.objects.get(codename="view_evento"))

        administrador.post(f"/admin/auth/user/{operador.pk}/change/", self.formulario(operador))

        assert User.objects.get(pk=operador.pk).has_perm("auditoria.view_evento")


class TestBordesDelAcceso:
    """Casos que la prueba de mutación de S6 mostró sin cubrir."""

    def test_sin_sesion_el_admin_pide_ingresar(self) -> None:
        respuesta = Client().get("/admin/")
        assert respuesta.status_code == 302
        assert respuesta["Location"].startswith("/admin/login/")

    def test_un_superusuario_desactivado_no_administra(self) -> None:
        from accesos.permisos import puede_administrar

        assert not puede_administrar(User(username="x", is_superuser=True, is_active=False))

    def test_el_rechazo_nombra_el_campo_usuario(self, crear_usuario: CrearUsuario) -> None:
        crear_usuario("olga", Rol.OPERADOR)
        pagina = Client().post("/admin/login/", {"username": "olga", "password": CLAVE})
        texto = pagina.content.decode()
        assert "Por favor introduzca el nombre de usuario y la clave correctos" in texto
        assert "%(username)s" not in texto


class TestSuperusuarioEnCuentas:
    @pytest.fixture
    def raiz(self) -> Client:
        User.objects.create_superuser("raiz", password=CLAVE)
        return entrar("raiz")

    def test_ve_y_otorga_cualquier_permiso(self, raiz: Client, crear_usuario: CrearUsuario) -> None:
        operador = crear_usuario("olga", Rol.OPERADOR)
        pagina = raiz.get(f"/admin/auth/user/{operador.pk}/change/").content.decode()
        assert 'name="is_superuser"' in pagina
        assert "Can delete turno" in pagina or "Puede eliminar turno" in pagina

    def test_quita_un_permiso_y_no_vuelve(self, raiz: Client, crear_usuario: CrearUsuario) -> None:
        from django.contrib.auth.models import Permission

        operador = crear_usuario("olga", Rol.OPERADOR)
        operador.user_permissions.add(Permission.objects.get(codename="view_evento"))

        datos = TestPermisosDeJornada().formulario(operador)
        respuesta = raiz.post(f"/admin/auth/user/{operador.pk}/change/", datos)

        assert respuesta.status_code == 302
        assert not User.objects.get(pk=operador.pk).user_permissions.exists()


def test_el_administrador_crea_una_cuenta(administrador: Client) -> None:
    respuesta = administrador.post(
        "/admin/auth/user/add/",
        {
            "username": "nueva",
            "password1": "clave-larga-de-prueba-9",
            "password2": "clave-larga-de-prueba-9",
            "usable_password": "true",
        },
    )
    assert respuesta.status_code == 302
    assert User.objects.get(username="nueva").check_password("clave-larga-de-prueba-9")


def test_ofrece_exactamente_los_dos_permisos_de_jornada(
    administrador: Client, crear_usuario: CrearUsuario
) -> None:
    import re

    operador = crear_usuario("olga", Rol.OPERADOR)
    pagina = administrador.get(f"/admin/auth/user/{operador.pk}/change/").content.decode()
    campo = re.search(r'<select[^>]*name="user_permissions".*?</select>', pagina, re.S)
    assert campo is not None
    opciones = re.findall(r"<option[^>]*>([^<]*)</option>", campo.group(0))
    assert sorted(o.split(" | ")[-1] for o in opciones) == [
        "Puede abrir la jornada",
        "Puede cerrar la jornada",
    ]
