"""Cierre de jornada (TD-28, sección 6).

El cierre exige que no quede ningún turno activo (pendiente, asignado, llamado
o en atención); cada uno se atiende o se resuelve con una acción autorizada.
Cerrar dos veces la misma jornada devuelve la jornada ya cerrada.
"""

from django.contrib.auth.models import User
from django.db import transaction

from accesos.models import Rol
from accesos.roles import tiene_rol
from atencion.models import Jornada
from atencion.supervision import activos
from auditoria.models import Evento, TipoEvento
from configuracion.models import Servicio
from turnos import reloj
from turnos.models import Turno


class ConTurnosActivos(Exception):
    def __init__(self, turnos: list[Turno]) -> None:
        self.turnos = turnos


def puede_cerrar(usuario: User) -> bool:
    return tiene_rol(usuario, Rol.SUPERVISOR) or usuario.has_perm("atencion.cerrar_jornada")


def cerrar(usuario: User, jornada_id: int) -> Jornada:
    with transaction.atomic():
        # La emisión bloquea su servicio: así ningún turno nace durante la revisión.
        list(Servicio.objects.select_for_update().order_by("pk"))
        jornada = Jornada.objects.select_for_update().get(pk=jornada_id)
        if jornada.cerrada_en is not None:
            return jornada
        pendientes = activos()
        if pendientes:
            raise ConTurnosActivos(pendientes)
        jornada.cerrada_en = reloj.ahora()
        jornada.save(update_fields=["cerrada_en"])
        Evento.registrar(
            TipoEvento.CIERRE_JORNADA,
            momento=jornada.cerrada_en,
            usuario=usuario,
            detalle={"jornada": jornada.pk},
        )
    return jornada
