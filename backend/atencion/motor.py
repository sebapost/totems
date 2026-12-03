"""Motor de orden de atención (TD-15, TD-18, sección 7.2). Lógica pura.

Reglas por cola, documentadas en docs/glosario.md:

- Orden de emisión: la hora de emisión; a igual hora, el turno registrado primero.
- Regla preferencial (si la cola la habilita): los preferenciales van antes que
  los ordinarios; entre ellos, orden de emisión. No avanza el ciclo de alternancia.
- Alternancia ponderada: un ciclo con cada servicio repetido según su peso, en
  orden de prefijo (A=2, B=1 → A, A, B). Desde la posición actual se toma el
  primer servicio del ciclo que tenga turnos; un servicio sin turnos se salta.
  La posición queda en el lugar siguiente al usado.
- Entre colas: se comparan las cabezas de cada cola; una cabeza elegida por la
  regla preferencial va primero, después la de emisión más antigua y, a igual
  hora, la registrada primero.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Literal

type Regla = Literal["emision", "preferencial", "alternancia"]


@dataclass(frozen=True)
class Candidato:
    id: int
    cola: int
    servicio: str
    preferencial: bool
    emitido_en: datetime


@dataclass(frozen=True)
class ReglaCola:
    preferencial: bool = False
    ciclo: tuple[str, ...] = ()
    posicion: int = 0


@dataclass(frozen=True)
class Eleccion:
    turno: int
    cola: int
    regla: Regla
    # Nueva posición del ciclo de la cola; None si la elección no lo avanza.
    posicion: int | None


def ciclo_de(pesos: Mapping[str, int]) -> tuple[str, ...]:
    return tuple(servicio for servicio in sorted(pesos) for _ in range(pesos[servicio]))


def _por_emision(candidato: Candidato) -> tuple[datetime, int]:
    return candidato.emitido_en, candidato.id


def _cabeza(candidatos: Sequence[Candidato], regla: ReglaCola) -> Eleccion | None:
    if not candidatos:
        return None
    orden = sorted(candidatos, key=_por_emision)
    primero = orden[0]
    if regla.preferencial:
        preferenciales = [c for c in orden if c.preferencial]
        if preferenciales:
            return Eleccion(preferenciales[0].id, primero.cola, "preferencial", None)
    largo = len(regla.ciclo)
    for paso in range(largo):
        lugar = (regla.posicion + paso) % largo
        del_servicio = [c for c in orden if c.servicio == regla.ciclo[lugar]]
        if del_servicio:
            return Eleccion(del_servicio[0].id, primero.cola, "alternancia", (lugar + 1) % largo)
    return Eleccion(primero.id, primero.cola, "emision", None)


def elegir(candidatos: Sequence[Candidato], reglas: Mapping[int, ReglaCola]) -> Eleccion | None:
    por_id = {c.id: c for c in candidatos}
    cabezas = [
        cabeza
        for cola, regla in reglas.items()
        if (cabeza := _cabeza([c for c in candidatos if c.cola == cola], regla))
    ]
    if not cabezas:
        return None
    return min(
        cabezas,
        key=lambda e: (e.regla != "preferencial", *_por_emision(por_id[e.turno])),
    )


def secuencia(candidatos: Sequence[Candidato], regla: ReglaCola, cantidad: int) -> list[Candidato]:
    """Los próximos `cantidad` turnos de una cola, en el orden en que se elegirían."""
    restantes = list(candidatos)
    elegidos: list[Candidato] = []
    while restantes and len(elegidos) < cantidad:
        eleccion = _cabeza(restantes, regla)
        assert eleccion is not None
        elegido = next(c for c in restantes if c.id == eleccion.turno)
        elegidos.append(elegido)
        restantes.remove(elegido)
        if eleccion.posicion is not None:
            regla = replace(regla, posicion=eleccion.posicion)
    return elegidos


type SeleccionPuesto = Literal["rotacion", "mayor_tiempo"]


@dataclass(frozen=True)
class PuestoLibre:
    id: int
    nombre: str
    libre_desde: datetime


def ordenar_puestos(
    puestos: Sequence[PuestoLibre], seleccion: SeleccionPuesto, ultimo: str | None
) -> list[PuestoLibre]:
    """Orden en que se ofrecen los puestos libres para una asignación automática.

    - Mayor tiempo disponible: el libre hace más tiempo; a igual tiempo, por nombre.
    - Rotación: por nombre, partiendo por el siguiente al último que recibió un
      turno de la cola (aunque ese ya no esté libre); sin último, desde el primero.
    """
    if seleccion == "mayor_tiempo":
        return sorted(puestos, key=lambda p: (p.libre_desde, p.nombre))
    por_nombre = sorted(puestos, key=lambda p: p.nombre)
    if ultimo is None:
        return por_nombre
    despues = [p for p in por_nombre if p.nombre > ultimo]
    return despues + [p for p in por_nombre if p.nombre <= ultimo]
