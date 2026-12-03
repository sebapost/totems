"""Definición de un recorrido del tótem (TD-05/TD-06).

El JSON se lee una sola vez con `leer_definicion` y se convierte en estructuras
inmutables. `errores_de_publicacion` es pura: recibe un resumen del catálogo
y no consulta la base.

Formato:
    {"inicio": "<id>", "inactividad_segundos": 60,
     "pantallas": [{"id", "titulo", "campos": [...], "botones": [...]}]}
    campo:  {"id", "tipo": "rut", "etiqueta", "obligatorio": false}
    botón:  {"id", "texto", "ir_a": "<pantalla>"}
         o  {"id", "texto", "emitir": {"servicio": "<prefijo>", "ventanilla": "<nombre>",
                                      "preferencial": true}}
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Literal

INACTIVIDAD_POR_OMISION = 60
INACTIVIDAD_MINIMA, INACTIVIDAD_MAXIMA = 10, 600
TIPOS_DE_CAMPO = ("rut",)


class DefinicionInvalida(ValueError):
    pass


@dataclass(frozen=True)
class Campo:
    id: str
    tipo: Literal["rut"]
    etiqueta: str
    obligatorio: bool


@dataclass(frozen=True)
class IrA:
    pantalla: str


@dataclass(frozen=True)
class Emitir:
    servicio: str
    ventanilla: str | None
    preferencial: bool = False


@dataclass(frozen=True)
class Boton:
    id: str
    texto: str
    accion: IrA | Emitir


@dataclass(frozen=True)
class Pantalla:
    id: str
    titulo: str
    campos: tuple[Campo, ...]
    botones: tuple[Boton, ...]

    def boton(self, id_: str) -> Boton | None:
        return next((b for b in self.botones if b.id == id_), None)


@dataclass(frozen=True)
class Definicion:
    inicio: str
    inactividad_segundos: int
    pantallas: Mapping[str, Pantalla]


@dataclass(frozen=True)
class Catalogo:
    """Lo que la validación necesita saber de la configuración vigente."""

    servicios: set[str]
    atiende: dict[str, set[str]] = field(default_factory=dict)


# --- Lectura estructural ---------------------------------------------------


def _objeto(valor: Any, donde: str) -> dict[str, Any]:
    if not isinstance(valor, dict):
        raise DefinicionInvalida(f"{donde}: se esperaba un objeto.")
    return valor


def _texto(datos: dict[str, Any], clave: str, donde: str) -> str:
    valor = datos.get(clave)
    if not isinstance(valor, str) or not valor.strip():
        raise DefinicionInvalida(f"{donde}: falta «{clave}» o no es un texto.")
    return valor


def _lista(datos: dict[str, Any], clave: str, donde: str) -> list[Any]:
    valor = datos.get(clave, [])
    if not isinstance(valor, list):
        raise DefinicionInvalida(f"{donde}: «{clave}» debe ser una lista.")
    return valor


def _sin_repetidos(ids: list[str], donde: str) -> None:
    repetidos = sorted({i for i in ids if ids.count(i) > 1})
    if repetidos:
        raise DefinicionInvalida(f"{donde}: identificadores repetidos {repetidos}.")


def _leer_campo(datos: Any, donde: str) -> Campo:
    datos = _objeto(datos, donde)
    id_ = _texto(datos, "id", donde)
    donde = f"{donde}, campo «{id_}»"
    tipo = _texto(datos, "tipo", donde)
    if tipo not in TIPOS_DE_CAMPO:
        raise DefinicionInvalida(f"{donde}: tipo «{tipo}» no admitido; use {TIPOS_DE_CAMPO}.")
    obligatorio = datos.get("obligatorio", False)
    if not isinstance(obligatorio, bool):
        raise DefinicionInvalida(f"{donde}: «obligatorio» debe ser verdadero o falso.")
    return Campo(id_, "rut", _texto(datos, "etiqueta", donde), obligatorio)


def _leer_accion(datos: dict[str, Any], donde: str) -> IrA | Emitir:
    if ("ir_a" in datos) == ("emitir" in datos):
        raise DefinicionInvalida(f"{donde}: indique «ir_a» o «emitir», y solo uno.")
    if "ir_a" in datos:
        return IrA(_texto(datos, "ir_a", donde))
    emitir = _objeto(datos["emitir"], f"{donde}, emitir")
    ventanilla = emitir.get("ventanilla")
    if ventanilla is not None and not isinstance(ventanilla, str):
        raise DefinicionInvalida(f"{donde}: «ventanilla» debe ser un texto.")
    preferencial = emitir.get("preferencial", False)
    if not isinstance(preferencial, bool):
        raise DefinicionInvalida(f"{donde}: «preferencial» debe ser verdadero o falso.")
    return Emitir(_texto(emitir, "servicio", donde), ventanilla, preferencial)


def _leer_boton(datos: Any, donde: str) -> Boton:
    datos = _objeto(datos, donde)
    id_ = _texto(datos, "id", donde)
    donde = f"{donde}, botón «{id_}»"
    return Boton(id_, _texto(datos, "texto", donde), _leer_accion(datos, donde))


def _leer_pantalla(datos: Any) -> Pantalla:
    datos = _objeto(datos, "Pantalla")
    id_ = _texto(datos, "id", "Pantalla")
    donde = f"Pantalla «{id_}»"
    campos = tuple(_leer_campo(c, donde) for c in _lista(datos, "campos", donde))
    botones = tuple(_leer_boton(b, donde) for b in _lista(datos, "botones", donde))
    _sin_repetidos([c.id for c in campos], f"{donde}, campos")
    _sin_repetidos([b.id for b in botones], f"{donde}, botones")
    return Pantalla(id_, _texto(datos, "titulo", donde), campos, botones)


def _leer_inactividad(datos: dict[str, Any]) -> int:
    valor = datos.get("inactividad_segundos", INACTIVIDAD_POR_OMISION)
    if type(valor) is not int or not INACTIVIDAD_MINIMA <= valor <= INACTIVIDAD_MAXIMA:
        raise DefinicionInvalida(
            f"«inactividad_segundos» debe ser un entero entre {INACTIVIDAD_MINIMA} "
            f"y {INACTIVIDAD_MAXIMA}."
        )
    return valor


def leer_definicion(datos: Any) -> Definicion:
    datos = _objeto(datos, "Definición")
    pantallas = [_leer_pantalla(p) for p in _lista(datos, "pantallas", "Definición")]
    if not pantallas:
        raise DefinicionInvalida("Definición: «pantallas» no puede estar vacía.")
    _sin_repetidos([p.id for p in pantallas], "Pantallas")
    return Definicion(
        inicio=_texto(datos, "inicio", "Definición"),
        inactividad_segundos=_leer_inactividad(datos),
        pantallas={p.id: p for p in pantallas},
    )


# --- Validación de publicación ---------------------------------------------


def _error_de_accion(accion: IrA | Emitir, definicion: Definicion, catalogo: Catalogo) -> str:
    if isinstance(accion, IrA):
        if accion.pantalla not in definicion.pantallas:
            return f"lleva a la pantalla «{accion.pantalla}», que no existe."
        return ""
    if accion.servicio not in catalogo.servicios:
        return f"emite el servicio «{accion.servicio}», que no existe."
    if accion.ventanilla is None:
        return ""
    if accion.ventanilla not in catalogo.atiende:
        return f"usa la ventanilla fija «{accion.ventanilla}», que no existe."
    if accion.servicio not in catalogo.atiende[accion.ventanilla]:
        return (
            f"usa la ventanilla fija «{accion.ventanilla}», que no está autorizada "
            f"para el servicio «{accion.servicio}»."
        )
    return ""


def _errores_de_referencias(definicion: Definicion, catalogo: Catalogo) -> list[str]:
    errores = []
    if definicion.inicio not in definicion.pantallas:
        errores.append(f"La pantalla de inicio «{definicion.inicio}» no existe.")
    for pantalla in definicion.pantallas.values():
        for boton in pantalla.botones:
            error = _error_de_accion(boton.accion, definicion, catalogo)
            if error:
                errores.append(f"Pantalla «{pantalla.id}», botón «{boton.id}»: {error}")
    return errores


def _destinos(pantalla: Pantalla) -> set[str]:
    return {b.accion.pantalla for b in pantalla.botones if isinstance(b.accion, IrA)}


def _alcanzables(definicion: Definicion) -> set[str]:
    vistas, pendientes = set(), [definicion.inicio]
    while pendientes:
        actual = pendientes.pop()
        if actual not in vistas:
            vistas.add(actual)
            pendientes.extend(_destinos(definicion.pantallas[actual]))
    return vistas


def _conducen_a_emision(definicion: Definicion) -> set[str]:
    emiten = {
        p.id
        for p in definicion.pantallas.values()
        if any(isinstance(b.accion, Emitir) for b in p.botones)
    }
    cambio = True
    while cambio:
        nuevas = {p.id for p in definicion.pantallas.values() if _destinos(p) & emiten} - emiten
        emiten |= nuevas
        cambio = bool(nuevas)
    return emiten


def errores_de_publicacion(datos: Any, catalogo: Catalogo) -> list[str]:
    """Errores que impiden publicar, cada uno con el paso identificado. Vacío si es publicable."""
    try:
        definicion = leer_definicion(datos)
    except DefinicionInvalida as error:
        return [str(error)]
    errores = _errores_de_referencias(definicion, catalogo)
    if errores:
        return errores
    sin_salida = _alcanzables(definicion) - _conducen_a_emision(definicion)
    return [
        f"Pantalla «{id_}»: no conduce a ningún botón de servicio."
        for id_ in definicion.pantallas
        if id_ in sin_salida
    ]
