"""Tiempos y consistencia de la prueba de carga. Funciones puras."""

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Medicion:
    """Duraciones en segundos y errores, por operación."""

    tiempos: dict[str, list[float]] = field(default_factory=lambda: defaultdict(list))
    errores: dict[str, Counter[str]] = field(default_factory=lambda: defaultdict(Counter))

    def tiempo(self, operacion: str, segundos: float) -> None:
        self.tiempos[operacion].append(segundos)

    def error(self, operacion: str, motivo: str) -> None:
        self.errores[operacion][motivo] += 1


def percentil(valores: list[float], p: float) -> float:
    """Rango más cercano: el menor valor con al menos p % de las muestras a su izquierda."""
    if not valores:
        raise ValueError("sin valores")
    ordenados = sorted(valores)
    return ordenados[max(math.ceil(p / 100 * len(ordenados)), 1) - 1]


def resumir(medicion: Medicion) -> dict[str, dict[str, Any]]:
    """Por operación: muestras, errores con su motivo y percentiles en milisegundos."""
    resumen: dict[str, dict[str, Any]] = {}
    for operacion in sorted(set(medicion.tiempos) | set(medicion.errores)):
        valores = medicion.tiempos.get(operacion, [])
        motivos = medicion.errores.get(operacion, Counter())
        fila: dict[str, Any] = {"n": len(valores), "errores": sum(motivos.values())}
        if valores:
            for nombre, p in (("p50_ms", 50), ("p95_ms", 95), ("p99_ms", 99), ("max_ms", 100)):
                fila[nombre] = round(percentil(valores, p) * 1000, 1)
        if motivos:
            fila["motivos"] = dict(sorted(motivos.items()))
        resumen[operacion] = fila
    return resumen


def problemas(emitidos: list[str], atendidos: list[str]) -> list[str]:
    """Lo que no debe ocurrir bajo concurrencia (PR-08, PR-19).

    Se evalúa con la cola drenada: cada turno emitido se atiende una sola vez.
    """
    hallados = [f"emitido dos veces: {c}" for c, n in sorted(Counter(emitidos).items()) if n > 1]
    hallados += [f"atendido dos veces: {c}" for c, n in sorted(Counter(atendidos).items()) if n > 1]
    hallados += [f"atendido sin emitir: {c}" for c in sorted(set(atendidos) - set(emitidos))]
    hallados += [f"emitido y no atendido: {c}" for c in sorted(set(emitidos) - set(atendidos))]
    return hallados
