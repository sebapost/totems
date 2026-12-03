"""Emisión de turnos (TD-12, TD-14, sección 18.1 regla 2).

Idempotente por (tótem, clave): repetir la solicitud, aun después de perder la
respuesta, devuelve el mismo turno y no registra otro evento.
"""

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from django.db import IntegrityError, transaction
from django.db.models import Max
from django.utils import timezone

from atencion import asignacion
from auditoria.models import Evento, TipoEvento
from configuracion.models import PoliticaDestino, Servicio, Ventanilla
from dispositivos.models import Dispositivo
from flujos.definicion import Emitir, leer_definicion
from flujos.models import VersionFlujo
from pacientes.models import FichaPaciente
from sala.avisos import avisar_cambio
from turnos import reloj
from turnos.models import Turno
from turnos.solicitud import interpretar


class VersionAjena(Exception):
    pass


class ServicioNoDisponible(Exception):
    pass


class DestinoNoDisponible(Exception):
    def __init__(self, ventanilla: Ventanilla) -> None:
        super().__init__(ventanilla.rotulo_publico)
        self.ventanilla = ventanilla


@dataclass(frozen=True)
class PedidoDeEmision:
    clave: uuid.UUID
    version: int
    ruta: Sequence[str]
    datos: Mapping[str, str]


def emitir(totem: Dispositivo, pedido: PedidoDeEmision) -> tuple[Turno, bool]:
    """Devuelve el turno y si se creó ahora (False si ya existía para esa clave)."""
    existente = _ya_emitido(totem, pedido.clave)
    if existente:
        return existente, False
    version = (
        VersionFlujo.objects.filter(pk=pedido.version, flujo_id=totem.flujo_id).first()
        if totem.flujo_id is not None
        else None
    )
    if version is None:
        raise VersionAjena
    solicitud = interpretar(leer_definicion(version.definicion), pedido.ruta, pedido.datos)
    try:
        with transaction.atomic():
            turno = _registrar(totem, pedido.clave, version, solicitud.emitir)
            if solicitud.rut is not None:
                turno.ficha = FichaPaciente.para(solicitud.rut)
                turno.save(update_fields=["ficha"])
    except IntegrityError:
        # Otro reintento con la misma clave ganó la carrera.
        existente = _ya_emitido(totem, pedido.clave)
        if existente is None:
            raise
        return existente, False
    return turno, True


def _ya_emitido(totem: Dispositivo, clave: uuid.UUID) -> Turno | None:
    return Turno.objects.filter(dispositivo=totem, clave_emision=clave).first()


def _registrar(
    totem: Dispositivo, clave: uuid.UUID, version: VersionFlujo, emitir: Emitir
) -> Turno:
    ahora = reloj.ahora()
    # Bloquear el servicio serializa su numeración y revalida su disponibilidad.
    servicio = Servicio.objects.select_for_update().filter(prefijo=emitir.servicio).first()
    if servicio is None or not servicio.admite_emision(timezone.localtime(ahora).time()):
        raise ServicioNoDisponible
    destino = _ventanilla_fija(emitir, servicio)
    dia = timezone.localdate(ahora)
    ultimo = Turno.objects.filter(servicio=servicio, dia=dia).aggregate(n=Max("numero"))["n"]
    numero = (ultimo or 0) + 1
    turno = Turno.objects.create(
        codigo=f"{servicio.prefijo}{numero:03d}",
        servicio=servicio,
        cola=servicio.cola,
        ventanilla_fija=destino.ventanilla,
        preferencial=emitir.preferencial,
        emitido_en=ahora,
        dia=dia,
        numero=numero,
        dispositivo=totem,
        clave_emision=clave,
        version_flujo=version,
    )
    avisar_cambio([turno.cola_id])
    Evento.registrar(
        TipoEvento.EMISION,
        momento=ahora,
        dispositivo=totem,
        turno=turno,
        detalle={
            "codigo": turno.codigo,
            "servicio": servicio.prefijo,
            **({"destino": destino.politica} if destino.politica else {}),
        },
    )
    asignacion.repartir([turno.cola_id], dispositivo=totem)
    return turno


@dataclass(frozen=True)
class Destino:
    ventanilla: Ventanilla | None
    # Política aplicada, para la bitácora; None si se usó la ventanilla pedida.
    politica: dict[str, int | str] | None


def _ventanilla_fija(emitir: Emitir, servicio: Servicio) -> Destino:
    """Ventanilla reservada y, si se aplicó, la política de indisponibilidad (TD-08)."""
    if emitir.ventanilla is None:
        return Destino(None, None)
    pedida = Ventanilla.objects.filter(nombre=emitir.ventanilla).first()
    if pedida is None or not pedida.atiende(servicio):
        raise ServicioNoDisponible
    if pedida.esta_atendiendo() or servicio.politica_destino == PoliticaDestino.ESPERAR:
        return Destino(pedida, None)
    if servicio.politica_destino == PoliticaDestino.SUSPENDER:
        raise DestinoNoDisponible(pedida)
    aplicada = servicio.ventanilla_redireccion
    assert aplicada is not None, "la base exige la ventanilla al redirigir"
    detalle: dict[str, int | str] = {
        "politica": "redirigir",
        "pedido": pedida.pk,
        "aplicado": aplicada.pk,
    }
    return Destino(aplicada, detalle)
