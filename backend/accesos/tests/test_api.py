"""TD-01: cuentas individuales, autenticación, roles y permisos por puesto (HU-14, CU-04)."""

import threading

import pytest
from django.db import connection
from rest_framework.test import APIClient

from accesos.models import AutorizacionPuesto, Rol
from conftest import CLAVE, CrearUsuario, Escenario, sesion

pytestmark = pytest.mark.django_db


class TestSesion:
    def test_login_con_cuenta_individual_entrega_usuario_y_roles(
        self, crear_usuario: CrearUsuario
    ) -> None:
        respuesta = sesion(crear_usuario("ana", Rol.OPERADOR)).get("/api/auth/yo/")
        assert respuesta.json() == {"username": "ana", "roles": ["operador"]}

    def test_login_responde_con_el_usuario_para_la_spa(
        self, cliente: APIClient, crear_usuario: CrearUsuario
    ) -> None:
        crear_usuario("ana", Rol.SUPERVISOR)
        respuesta = cliente.post(
            "/api/auth/login/", {"username": "ana", "password": CLAVE}, format="json"
        )
        assert respuesta.json() == {"username": "ana", "roles": ["supervisor"]}

    def test_login_sin_clave_explica_el_campo_faltante(
        self, cliente: APIClient, crear_usuario: CrearUsuario
    ) -> None:
        crear_usuario("ana")
        respuesta = cliente.post("/api/auth/login/", {"username": "ana"}, format="json")
        assert respuesta.status_code == 400
        assert "password" in respuesta.json()

    def test_login_con_clave_incorrecta_se_rechaza(
        self, cliente: APIClient, crear_usuario: CrearUsuario
    ) -> None:
        crear_usuario("ana")
        respuesta = cliente.post(
            "/api/auth/login/", {"username": "ana", "password": "otra"}, format="json"
        )
        assert respuesta.status_code == 400
        assert respuesta.json()["detail"]
        assert cliente.get("/api/auth/yo/").status_code == 403

    def test_logout_cierra_la_sesion(self, crear_usuario: CrearUsuario) -> None:
        cliente = sesion(crear_usuario("ana"))
        assert cliente.post("/api/auth/logout/").status_code == 204
        assert cliente.get("/api/auth/yo/").status_code == 403

    def test_csrf_entrega_la_cookie_para_la_spa(self, cliente: APIClient) -> None:
        respuesta = cliente.get("/api/auth/csrf/")
        assert respuesta.status_code == 204
        assert "csrftoken" in respuesta.cookies


class TestPuestosAutorizados:
    def test_operador_ve_solo_sus_puestos_con_sus_servicios(
        self, escenario: Escenario, crear_usuario: CrearUsuario
    ) -> None:
        cliente = sesion(crear_usuario("ana", puestos=(escenario.v1,)))
        respuesta = cliente.get("/api/operador/puestos/")
        assert respuesta.status_code == 200
        assert respuesta.json() == [
            {
                "id": escenario.v1.pk,
                "nombre": "V1",
                "rotulo_publico": "Ventanilla 1",
                "servicios": [
                    {"id": escenario.servicio_a.pk, "prefijo": "A", "nombre_publico": "Servicio A"}
                ],
                "pausado": False,
                "en_uso": False,
            }
        ]

    def test_el_listado_marca_el_puesto_en_uso(
        self, escenario: Escenario, crear_usuario: CrearUsuario
    ) -> None:
        cliente = sesion(crear_usuario("ana", puestos=(escenario.v1, escenario.v2)))
        cliente.put("/api/operador/puesto/", {"ventanilla": escenario.v2.pk})
        en_uso = {p["nombre"]: p["en_uso"] for p in cliente.get("/api/operador/puestos/").json()}
        assert en_uso == {"V1": False, "V2": True}

    def test_sin_rol_de_operador_no_accede(
        self, escenario: Escenario, crear_usuario: CrearUsuario
    ) -> None:
        cliente = sesion(crear_usuario("sup", Rol.SUPERVISOR, puestos=(escenario.v1,)))
        assert cliente.get("/api/operador/puestos/").status_code == 403
        assert (
            cliente.put("/api/operador/puesto/", {"ventanilla": escenario.v1.pk}).status_code == 403
        )

    def test_sin_sesion_no_accede(self, cliente: APIClient) -> None:
        assert cliente.get("/api/operador/puestos/").status_code == 403


class TestElegirPuesto:
    def test_elige_un_puesto_autorizado(
        self, escenario: Escenario, crear_usuario: CrearUsuario
    ) -> None:
        cliente = sesion(crear_usuario("ana", puestos=(escenario.v1,)))
        respuesta = cliente.put("/api/operador/puesto/", {"ventanilla": escenario.v1.pk})
        assert respuesta.status_code == 200
        assert respuesta.json()["id"] == escenario.v1.pk
        assert cliente.get("/api/operador/puesto/").json()["nombre"] == "V1"

    @pytest.mark.parametrize("destino", ["v2", "inexistente"])
    def test_puesto_no_autorizado_se_rechaza_sin_cambios(
        self, escenario: Escenario, crear_usuario: CrearUsuario, destino: str
    ) -> None:
        cliente = sesion(crear_usuario("ana", puestos=(escenario.v1,)))
        cliente.put("/api/operador/puesto/", {"ventanilla": escenario.v1.pk})
        ventanilla = escenario.v2.pk if destino == "v2" else 999_999
        respuesta = cliente.put("/api/operador/puesto/", {"ventanilla": ventanilla})
        assert respuesta.status_code == 403
        assert respuesta.json()["detail"]
        assert cliente.get("/api/operador/puesto/").json()["nombre"] == "V1"

    def test_elegir_dos_veces_el_mismo_puesto_es_idempotente(
        self, escenario: Escenario, crear_usuario: CrearUsuario
    ) -> None:
        cliente = sesion(crear_usuario("ana", puestos=(escenario.v1,)))
        primera = cliente.put("/api/operador/puesto/", {"ventanilla": escenario.v1.pk})
        segunda = cliente.put("/api/operador/puesto/", {"ventanilla": escenario.v1.pk})
        assert primera.json() == segunda.json()

    def test_cambiar_de_puesto_libera_el_anterior(
        self, escenario: Escenario, crear_usuario: CrearUsuario
    ) -> None:
        ana = sesion(crear_usuario("ana", puestos=(escenario.v1, escenario.v2)))
        beto = sesion(crear_usuario("beto", puestos=(escenario.v1,)))
        ana.put("/api/operador/puesto/", {"ventanilla": escenario.v1.pk})
        ana.put("/api/operador/puesto/", {"ventanilla": escenario.v2.pk})
        assert beto.put("/api/operador/puesto/", {"ventanilla": escenario.v1.pk}).status_code == 200

    def test_un_puesto_en_uso_no_lo_toma_otro_operador(
        self, escenario: Escenario, crear_usuario: CrearUsuario
    ) -> None:
        ana = sesion(crear_usuario("ana", puestos=(escenario.v1,)))
        beto = sesion(crear_usuario("beto", puestos=(escenario.v1,)))
        ana.put("/api/operador/puesto/", {"ventanilla": escenario.v1.pk})
        respuesta = beto.put("/api/operador/puesto/", {"ventanilla": escenario.v1.pk})
        assert respuesta.status_code == 409
        assert respuesta.json()["detail"]
        sin_puesto = beto.get("/api/operador/puesto/")
        assert sin_puesto.status_code == 404
        assert sin_puesto.json()["detail"]

    def test_dejar_el_puesto_lo_libera_y_es_idempotente(
        self, escenario: Escenario, crear_usuario: CrearUsuario
    ) -> None:
        cliente = sesion(crear_usuario("ana", puestos=(escenario.v1,)))
        cliente.put("/api/operador/puesto/", {"ventanilla": escenario.v1.pk})
        assert cliente.delete("/api/operador/puesto/").status_code == 204
        assert cliente.delete("/api/operador/puesto/").status_code == 204
        assert cliente.get("/api/operador/puesto/").status_code == 404

    def test_dato_mal_formado_se_rechaza(
        self, escenario: Escenario, crear_usuario: CrearUsuario
    ) -> None:
        cliente = sesion(crear_usuario("ana", puestos=(escenario.v1,)))
        assert cliente.put("/api/operador/puesto/", {"ventanilla": "uno"}).status_code == 400


class TestRevocacion:
    def test_cuenta_revocada_pierde_la_sesion_sin_alterar_su_puesto(
        self, escenario: Escenario, crear_usuario: CrearUsuario
    ) -> None:
        ana = crear_usuario("ana", puestos=(escenario.v1,))
        cliente = sesion(ana)
        cliente.put("/api/operador/puesto/", {"ventanilla": escenario.v1.pk})
        ana.is_active = False
        ana.save()
        assert cliente.delete("/api/operador/puesto/").status_code == 403
        assert AutorizacionPuesto.objects.get(usuario=ana).en_uso

    def test_retirar_la_autorizacion_libera_el_puesto(
        self, escenario: Escenario, crear_usuario: CrearUsuario
    ) -> None:
        ana = crear_usuario("ana", puestos=(escenario.v1,))
        beto = sesion(crear_usuario("beto", puestos=(escenario.v1,)))
        cliente = sesion(ana)
        cliente.put("/api/operador/puesto/", {"ventanilla": escenario.v1.pk})
        AutorizacionPuesto.objects.filter(usuario=ana).delete()
        assert cliente.get("/api/operador/puesto/").status_code == 404
        assert beto.put("/api/operador/puesto/", {"ventanilla": escenario.v1.pk}).status_code == 200


@pytest.mark.django_db(transaction=True)
def test_dos_operadores_simultaneos_no_ocupan_el_mismo_puesto(
    escenario: Escenario, crear_usuario: CrearUsuario
) -> None:
    clientes = [sesion(crear_usuario(n, puestos=(escenario.v1,))) for n in ("ana", "beto")]
    barrera = threading.Barrier(len(clientes))
    estados: list[int] = []

    def elegir(cliente: APIClient) -> None:
        barrera.wait()
        try:
            estados.append(
                cliente.put("/api/operador/puesto/", {"ventanilla": escenario.v1.pk}).status_code
            )
        finally:
            connection.close()

    hilos = [threading.Thread(target=elegir, args=(c,)) for c in clientes]
    for hilo in hilos:
        hilo.start()
    for hilo in hilos:
        hilo.join()
    assert sorted(estados) == [200, 409]
    assert AutorizacionPuesto.objects.filter(ventanilla=escenario.v1, en_uso=True).count() == 1
