"""Publicación de flujos: valida contra el catálogo vigente y crea una versión nueva."""

from django.contrib.auth.models import User
from django.db import transaction

from auditoria.models import Evento, TipoEvento
from configuracion.models import Servicio, Ventanilla
from flujos.definicion import Catalogo, errores_de_publicacion
from flujos.models import Flujo, VersionFlujo


class PublicacionRechazada(Exception):
    def __init__(self, errores: list[str]) -> None:
        super().__init__("; ".join(errores))
        self.errores = errores


def catalogo_vigente() -> Catalogo:
    ventanillas = Ventanilla.objects.prefetch_related("servicios")
    return Catalogo(
        servicios=set(Servicio.objects.values_list("prefijo", flat=True)),
        atiende={v.nombre: {s.prefijo for s in v.servicios.all()} for v in ventanillas},
    )


def publicar(flujo_id: int, usuario: User) -> VersionFlujo:
    """Publica el borrador. Si no cambió desde la última versión, devuelve esa misma."""
    with transaction.atomic():
        flujo = Flujo.objects.select_for_update().get(pk=flujo_id)
        errores = errores_de_publicacion(flujo.borrador, catalogo_vigente())
        if errores:
            raise PublicacionRechazada(errores)
        vigente = flujo.version_vigente()
        if vigente is not None and vigente.definicion == flujo.borrador:
            return vigente
        version = VersionFlujo.objects.create(
            flujo=flujo,
            numero=vigente.numero + 1 if vigente else 1,
            definicion=flujo.borrador,
            publicada_por=usuario,
        )
        Evento.registrar(
            TipoEvento.PUBLICACION_FLUJO,
            usuario=usuario,
            detalle={"flujo": flujo.pk, "version": version.numero},
        )
        return version
