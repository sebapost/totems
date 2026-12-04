"""Resumen de tiempos y verificación de consistencia de la prueba de carga."""

import pytest

from carga.metricas import Medicion, percentil, problemas, resumir


class TestPercentil:
    def test_rango_mas_cercano(self) -> None:
        valores = [float(v) for v in range(1, 101)]
        assert (percentil(valores, 50), percentil(valores, 95), percentil(valores, 100)) == (
            50.0,
            95.0,
            100.0,
        )

    def test_un_valor(self) -> None:
        assert percentil([0.2], 95) == 0.2

    def test_sin_valores_no_hay_percentil(self) -> None:
        with pytest.raises(ValueError):
            percentil([], 50)


def test_resumen_por_operacion_en_milisegundos() -> None:
    medicion = Medicion()
    for segundos in (0.010, 0.020, 0.030, 0.040):
        medicion.tiempo("emision", segundos)
    medicion.error("emision", "503")
    medicion.error("llamar", "timeout")

    resumen = resumir(medicion)

    assert resumen["emision"] == {
        "n": 4,
        "errores": 1,
        "p50_ms": 20.0,
        "p95_ms": 40.0,
        "p99_ms": 40.0,
        "max_ms": 40.0,
        "motivos": {"503": 1},
    }
    assert resumen["llamar"] == {"n": 0, "errores": 1, "motivos": {"timeout": 1}}


class TestProblemas:
    def test_un_recorrido_consistente_no_tiene_problemas(self) -> None:
        assert problemas(emitidos=["A001", "R001"], atendidos=["R001", "A001"]) == []

    def test_al_drenar_la_cola_todo_turno_emitido_se_atiende(self) -> None:
        assert problemas(emitidos=["A001", "A002"], atendidos=["A001"]) == [
            "emitido y no atendido: A002"
        ]

    def test_un_codigo_emitido_dos_veces(self) -> None:
        assert problemas(emitidos=["A001", "A001"], atendidos=["A001"]) == [
            "emitido dos veces: A001"
        ]

    def test_un_turno_atendido_por_dos_puestos(self) -> None:
        assert problemas(emitidos=["A001"], atendidos=["A001", "A001"]) == [
            "atendido dos veces: A001"
        ]

    def test_se_atiende_un_turno_que_no_se_emitio(self) -> None:
        assert problemas(emitidos=["A001"], atendidos=["A001", "A009"]) == [
            "atendido sin emitir: A009"
        ]
