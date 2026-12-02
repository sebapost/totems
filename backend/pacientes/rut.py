"""RUT chileno: se interpreta una sola vez, donde entra, y adentro se usa el valor ya válido."""

import re
from dataclasses import dataclass

_FORMATO = re.compile(r"^0*([0-9]{1,8})-?([0-9K])$")
_SEPARADORES_IGNORADOS = re.compile(r"[.\s]")


class RutInvalido(ValueError):
    pass


@dataclass(frozen=True)
class Rut:
    """RUT válido. Solo se obtiene con `parsear_rut`."""

    cuerpo: int
    dv: str

    def __str__(self) -> str:
        return f"{self.cuerpo}-{self.dv}"


def digito_verificador(cuerpo: int) -> str:
    """Módulo 11 con pesos 2..7 desde la derecha; 11 → 0 y 10 → K."""
    suma = sum(int(d) * (2 + i % 6) for i, d in enumerate(reversed(str(cuerpo))))
    resto = 11 - suma % 11
    return {11: "0", 10: "K"}.get(resto, str(resto))


def parsear_rut(texto: str) -> Rut:
    coincidencia = _FORMATO.match(_SEPARADORES_IGNORADOS.sub("", texto).upper())
    if coincidencia is None:
        raise RutInvalido("El RUT no tiene un formato válido.")
    cuerpo, dv = int(coincidencia[1]), coincidencia[2]
    if cuerpo == 0 or digito_verificador(cuerpo) != dv:
        raise RutInvalido("El dígito verificador no corresponde.")
    return Rut(cuerpo, dv)
