"""Criterio de salida de S3: desde un ticket emitido, un operador abre su puesto,
llama al paciente, la pantalla muestra el destino y se registra la atención.

Todo por la API, como lo hacen las tres SPA.
"""

import pytest
from django.contrib.auth.models import Permission, User
from django.utils import timezone

from accesos.models import Rol
from auditoria.models import Evento, TipoEvento
from conftest import CrearUsuario, Escenario, FijarHora, equipo, sesion
from dispositivos.models import Dispositivo, TipoDispositivo
from flujos.models import Flujo
from flujos.publicacion import publicar
from flujos.tests.test_definicion import flujo_valido
from sala.models import VistaSala
from turnos.tests.test_emision import RUTA_MUESTRAS, Totem

pytestmark = pytest.mark.django_db


def test_circuito_completo_de_atencion(
    escenario: Escenario, crear_usuario: CrearUsuario, hora: FijarHora
) -> None:
    flujo = Flujo.objects.create(nombre="Hall", borrador=flujo_valido())
    publicar(flujo.pk, User.objects.create_superuser("admin"))
    totem = Totem("Tótem hall", flujo)
    pantalla, token = Dispositivo.registrar("Sala A", TipoDispositivo.PANTALLA)
    VistaSala.objects.create(dispositivo=pantalla).colas.set([escenario.servicio_a.cola])
    sala = equipo(token)
    operador = crear_usuario("op1", Rol.OPERADOR, (escenario.v1,))
    operador.user_permissions.add(Permission.objects.get(codename="abrir_jornada"))
    ventanilla = sesion(operador)

    hora(2, 9, 0)
    ticket = totem.emitir(RUTA_MUESTRAS, {"rut": "12.345.678-5"}).json()
    assert ticket["codigo"] == "A001"
    assert sala.get("/api/pantalla/estado/").json()["proximos"][0]["codigos"] == ["A001"]

    assert (
        ventanilla.put("/api/operador/puesto/", {"ventanilla": escenario.v1.pk}).status_code == 200
    )
    assert ventanilla.post("/api/jornada/").status_code == 201
    hora(2, 9, 3)
    panel = ventanilla.post("/api/operador/atencion/siguiente/").json()
    turno = panel["turno"]
    assert turno["codigo"] == "A001"
    assert sala.get("/api/pantalla/estado/").json()["llamados"] == []

    hora(2, 9, 4)
    ventanilla.post("/api/operador/atencion/llamar/", {"turno": turno["id"]})
    estado = sala.get("/api/pantalla/estado/").json()
    assert [(ll["codigo"], ll["destino"]) for ll in estado["llamados"]] == [
        ("A001", "Ventanilla 1")
    ]
    assert estado["proximos"][0]["codigos"] == []

    hora(2, 9, 5)
    ventanilla.post("/api/operador/atencion/iniciar/", {"turno": turno["id"]})
    hora(2, 9, 10)
    final = ventanilla.post("/api/operador/atencion/finalizar/", {"turno": turno["id"]}).json()
    assert final["turno"] is None
    assert sala.get("/api/pantalla/estado/").json()["llamados"] == []

    eventos = Evento.objects.filter(turno_id=turno["id"]).order_by("momento", "pk")
    assert list(eventos.values_list("tipo", flat=True)) == [
        TipoEvento.EMISION,
        TipoEvento.ASIGNACION,
        TipoEvento.LLAMADO,
        TipoEvento.INICIO_ATENCION,
        TipoEvento.FIN_ATENCION,
    ]
    assert [timezone.localtime(e.momento).strftime("%H:%M") for e in eventos] == [
        "09:00",
        "09:03",
        "09:04",
        "09:05",
        "09:10",
    ]
    assert all("12.345" not in str(e.detalle) and "12345" not in str(e.detalle) for e in eventos)
