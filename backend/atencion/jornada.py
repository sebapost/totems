"""Apertura idempotente de la jornada (TD-21, sección 6 de la EETT)."""

from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.utils import timezone

from accesos.models import Rol
from accesos.roles import tiene_rol
from atencion import asignacion
from atencion.models import Jornada
from auditoria.models import Evento, TipoEvento
from configuracion.models import Cola
from turnos import reloj


def activa() -> Jornada | None:
    return Jornada.objects.select_related("abierta_por").filter(cerrada_en__isnull=True).first()


def puede_abrir(usuario: User) -> bool:
    return tiene_rol(usuario, Rol.SUPERVISOR) or usuario.has_perm("atencion.abrir_jornada")


def abrir(usuario: User) -> tuple[Jornada, bool]:
    """Devuelve la jornada activa y si se abrió ahora. Repetir la apertura la recupera."""
    existente = activa()
    if existente:
        return existente, False
    ahora = reloj.ahora()
    try:
        with transaction.atomic():
            nueva = Jornada.objects.create(
                dia=timezone.localdate(ahora), abierta_en=ahora, abierta_por=usuario
            )
            asignacion.repartir(Cola.objects.values_list("pk", flat=True), usuario=usuario)
            Evento.registrar(
                TipoEvento.APERTURA_JORNADA,
                momento=ahora,
                usuario=usuario,
                detalle={"jornada": nueva.pk},
            )
    except IntegrityError:
        # Otra apertura simultánea ganó: se recupera esa.
        ganadora = activa()
        if ganadora is None:
            raise
        return ganadora, False
    return nueva, True
