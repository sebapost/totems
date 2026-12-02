"""Elección del puesto de trabajo del operador."""

from django.contrib.auth.models import User
from django.db import IntegrityError, transaction

from accesos.models import AutorizacionPuesto
from configuracion.models import Ventanilla


class PuestoNoAutorizado(Exception):
    pass


class PuestoOcupado(Exception):
    pass


def puesto_en_uso(usuario: User) -> Ventanilla | None:
    autorizacion = (
        AutorizacionPuesto.objects.select_related("ventanilla")
        .filter(usuario=usuario, en_uso=True)
        .first()
    )
    return autorizacion.ventanilla if autorizacion else None


def elegir_puesto(usuario: User, ventanilla_id: int) -> Ventanilla:
    """Marca el puesto como en uso por el operador. Repetir la elección no cambia nada.

    La unicidad la garantiza la base: si otro operador lo tomó al mismo tiempo,
    la restricción `puesto_con_un_operador` rechaza el segundo.
    """
    try:
        with transaction.atomic():
            autorizacion = (
                AutorizacionPuesto.objects.select_for_update()
                .select_related("ventanilla")
                .filter(usuario=usuario, ventanilla_id=ventanilla_id)
                .first()
            )
            if autorizacion is None:
                raise PuestoNoAutorizado
            if not autorizacion.en_uso:
                dejar_puesto(usuario)
                autorizacion.en_uso = True
                autorizacion.save(update_fields=["en_uso"])
            return autorizacion.ventanilla
    except IntegrityError as error:
        raise PuestoOcupado from error


def dejar_puesto(usuario: User) -> None:
    AutorizacionPuesto.objects.filter(usuario=usuario, en_uso=True).update(en_uso=False)
