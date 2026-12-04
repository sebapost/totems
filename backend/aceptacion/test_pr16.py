"""PR-16 (CP-08): tras una emisión con RUT, el RUT no aparece en el ticket, la
pantalla ni la bitácora; el turno se vincula por su identificador interno."""

import json

import pytest
from django.contrib.auth.models import Permission, User
from django.core import serializers

from accesos.models import Rol
from auditoria.models import Evento
from conftest import RUTA_MUESTRAS, CrearUsuario, Escenario, FijarHora, Totem, equipo, sesion
from dispositivos.models import Dispositivo, TipoDispositivo
from flujos.models import Flujo
from flujos.publicacion import publicar
from flujos.tests.test_definicion import flujo_valido
from sala.models import VistaSala
from turnos.models import Turno

pytestmark = pytest.mark.django_db

# El RUT en las formas en que podría filtrarse: con puntos, sin ellos y solo el cuerpo.
RUT = "12.345.678-5"
FORMAS = ["12.345.678-5", "12345678-5", "123456785", "12345678", "12.345.678"]


def sin_rut(texto: str) -> list[str]:
    return [forma for forma in FORMAS if forma in texto]


def test_el_rut_no_sale_en_ticket_pantalla_ni_bitacora(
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

    ticket = totem.emitir(RUTA_MUESTRAS, {"rut": RUT})
    proximos = sala.get("/api/pantalla/estado/").content.decode()
    ventanilla.put("/api/operador/puesto/", {"ventanilla": escenario.v1.pk})
    ventanilla.post("/api/jornada/")
    turno = ventanilla.post("/api/operador/atencion/siguiente/").json()["turno"]
    ventanilla.post("/api/operador/atencion/llamar/", {"turno": turno["id"]})
    llamado = sala.get("/api/pantalla/estado/").content.decode()
    bitacora = serializers.serialize("json", Evento.objects.all())

    assert ticket.status_code == 201
    assert sin_rut(ticket.content.decode()) == []
    assert sin_rut(proximos) == [] and sin_rut(llamado) == []
    assert "A001" in llamado
    assert Evento.objects.exists()
    assert sin_rut(bitacora) == []
    # El vínculo es interno: el turno apunta a la ficha, que es la única que guarda el RUT.
    emitido = Turno.objects.get(codigo="A001")
    assert emitido.ficha is not None
    eventos = json.loads(bitacora)
    assert all(e["fields"]["turno"] in (None, emitido.pk) for e in eventos)
