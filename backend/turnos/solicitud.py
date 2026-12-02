"""Interpretación pura de una solicitud de emisión contra la versión del flujo de la sesión."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from flujos.definicion import Campo, Definicion, Emitir
from pacientes.rut import Rut, RutInvalido, parsear_rut


class RutaInvalida(ValueError):
    pass


class DatosInvalidos(ValueError):
    def __init__(self, campos: dict[str, str]) -> None:
        super().__init__("Hay datos inválidos.")
        self.campos = campos


@dataclass(frozen=True)
class Solicitud:
    emitir: Emitir
    rut: Rut | None


def _validar_datos(campos: Mapping[str, Campo], datos: Mapping[str, str]) -> Rut | None:
    errores = {id_: "El recorrido no solicita este dato." for id_ in datos if id_ not in campos}
    rut = None
    for campo in campos.values():
        valor = datos.get(campo.id, "").strip()
        if not valor:
            if campo.obligatorio:
                errores[campo.id] = "Este dato es obligatorio."
            continue
        try:
            rut = parsear_rut(valor)
        except RutInvalido as error:
            errores[campo.id] = str(error)
    if errores:
        raise DatosInvalidos(errores)
    return rut


def interpretar(definicion: Definicion, ruta: Sequence[str], datos: Mapping[str, str]) -> Solicitud:
    """Recorre la ruta desde el inicio. Debe terminar, y solo terminar, en un botón de servicio."""
    pantalla = definicion.pantallas[definicion.inicio]
    campos = {c.id: c for c in pantalla.campos}
    for posicion, id_boton in enumerate(ruta, start=1):
        boton = pantalla.boton(id_boton)
        if boton is None:
            raise RutaInvalida(f"La pantalla «{pantalla.id}» no tiene el botón «{id_boton}».")
        if isinstance(boton.accion, Emitir):
            if posicion != len(ruta):
                raise RutaInvalida("La ruta continúa después de un botón de servicio.")
            return Solicitud(boton.accion, _validar_datos(campos, datos))
        pantalla = definicion.pantallas[boton.accion.pantalla]
        campos |= {c.id: c for c in pantalla.campos}
    raise RutaInvalida("La ruta no termina en un botón de servicio.")
