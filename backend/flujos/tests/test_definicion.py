"""TD-05/TD-06: lectura de la definición y validación antes de publicar (funciones puras)."""

import copy
from typing import Any

import pytest

from flujos.definicion import (
    Catalogo,
    DefinicionInvalida,
    Emitir,
    IrA,
    errores_de_publicacion,
    leer_definicion,
)

CATALOGO = Catalogo(servicios={"A", "B"}, atiende={"V1": {"A"}, "V2": {"A"}, "V3": {"B"}})


def flujo_valido() -> dict[str, Any]:
    """Categoría → subcategoría → RUT → servicio, más un botón directo (CP-05)."""
    return {
        "inicio": "inicio",
        "inactividad_segundos": 45,
        "pantallas": [
            {
                "id": "inicio",
                "titulo": "¿Qué necesita?",
                "botones": [
                    {"id": "lab", "texto": "Laboratorio", "ir_a": "lab"},
                    {"id": "farmacia", "texto": "Farmacia", "emitir": {"servicio": "B"}},
                ],
            },
            {
                "id": "lab",
                "titulo": "Laboratorio",
                "botones": [{"id": "muestras", "texto": "Toma de muestras", "ir_a": "rut"}],
            },
            {
                "id": "rut",
                "titulo": "Identificación",
                "campos": [
                    {"id": "rut", "tipo": "rut", "etiqueta": "Ingrese su RUT", "obligatorio": True}
                ],
                "botones": [
                    {"id": "general", "texto": "Atención general", "emitir": {"servicio": "A"}},
                    {
                        "id": "v1",
                        "texto": "Atención en ventanilla 1",
                        "emitir": {"servicio": "A", "ventanilla": "V1"},
                    },
                ],
            },
        ],
    }


def con(cambio: Any) -> dict[str, Any]:
    datos = copy.deepcopy(flujo_valido())
    cambio(datos)
    return datos


def pantalla(datos: dict[str, Any], id_: str) -> dict[str, Any]:
    return next(p for p in datos["pantallas"] if p["id"] == id_)


class TestLectura:
    def test_lee_pantallas_botones_y_campos_en_orden(self) -> None:
        definicion = leer_definicion(flujo_valido())
        assert definicion.inicio == "inicio"
        assert definicion.inactividad_segundos == 45
        assert [p.id for p in definicion.pantallas.values()] == ["inicio", "lab", "rut"]
        inicio = definicion.pantallas["inicio"]
        assert [b.texto for b in inicio.botones] == ["Laboratorio", "Farmacia"]
        assert inicio.botones[0].accion == IrA("lab")
        assert inicio.botones[1].accion == Emitir("B", None)
        campo = definicion.pantallas["rut"].campos[0]
        assert (campo.id, campo.tipo, campo.obligatorio) == ("rut", "rut", True)
        assert definicion.pantallas["rut"].botones[1].accion == Emitir("A", "V1")

    def test_inactividad_por_omision_es_60_segundos(self) -> None:
        datos = con(lambda d: d.pop("inactividad_segundos"))
        assert leer_definicion(datos).inactividad_segundos == 60

    def test_campo_opcional_por_omision(self) -> None:
        datos = con(lambda d: pantalla(d, "rut")["campos"][0].pop("obligatorio"))
        assert leer_definicion(datos).pantallas["rut"].campos[0].obligatorio is False

    @pytest.mark.parametrize(
        ("cambio", "mensaje"),
        [
            (lambda d: d.pop("pantallas"), "pantallas"),
            (lambda d: d.update(pantallas=[]), "pantallas"),
            (lambda d: d.update(inicio=3), "inicio"),
            (lambda d: d.update(inactividad_segundos=5), "inactividad"),
            (lambda d: d.update(inactividad_segundos="60"), "inactividad"),
            (lambda d: d["pantallas"].append({"id": "lab", "titulo": "x", "botones": []}), "lab"),
            (lambda d: pantalla(d, "lab").pop("titulo"), "lab"),
            (
                lambda d: pantalla(d, "lab")["botones"][0].update(emitir={"servicio": "A"}),
                "muestras",
            ),
            (lambda d: pantalla(d, "lab")["botones"][0].pop("ir_a"), "muestras"),
            (lambda d: pantalla(d, "lab")["botones"][0].pop("texto"), "muestras"),
            (
                lambda d: pantalla(d, "lab")["botones"].append(
                    {"id": "muestras", "texto": "otra", "ir_a": "rut"}
                ),
                "muestras",
            ),
            (lambda d: pantalla(d, "rut")["campos"][0].update(tipo="email"), "rut"),
            (lambda d: pantalla(d, "rut")["campos"][0].update(obligatorio="sí"), "rut"),
            (lambda d: pantalla(d, "inicio")["botones"][1]["emitir"].pop("servicio"), "farmacia"),
        ],
    )
    def test_estructura_invalida_identifica_el_paso(self, cambio: Any, mensaje: str) -> None:
        with pytest.raises(DefinicionInvalida) as error:
            leer_definicion(con(cambio))
        assert mensaje in str(error.value)

    @pytest.mark.parametrize("raiz", [None, [], "texto", 3])
    def test_la_raiz_debe_ser_un_objeto(self, raiz: Any) -> None:
        with pytest.raises(DefinicionInvalida):
            leer_definicion(raiz)


class TestPublicacion:
    def test_un_flujo_valido_no_tiene_errores(self) -> None:
        assert errores_de_publicacion(flujo_valido(), CATALOGO) == []

    def test_un_flujo_solo_de_botones_es_valido(self) -> None:
        datos = {
            "inicio": "inicio",
            "pantallas": [
                {
                    "id": "inicio",
                    "titulo": "Servicios",
                    "botones": [{"id": "b", "texto": "Farmacia", "emitir": {"servicio": "B"}}],
                }
            ],
        }
        assert errores_de_publicacion(datos, CATALOGO) == []

    def test_devuelve_los_errores_de_estructura(self) -> None:
        errores = errores_de_publicacion(con(lambda d: d.update(inicio=3)), CATALOGO)
        assert len(errores) == 1
        assert "inicio" in errores[0]

    def test_inicio_inexistente(self) -> None:
        errores = errores_de_publicacion(con(lambda d: d.update(inicio="nada")), CATALOGO)
        assert any("nada" in e for e in errores)

    def test_destino_inexistente_identifica_pantalla_y_boton(self) -> None:
        errores = errores_de_publicacion(
            con(lambda d: pantalla(d, "lab")["botones"][0].update(ir_a="fantasma")), CATALOGO
        )
        assert len(errores) == 1
        assert all(texto in errores[0] for texto in ("lab", "muestras", "fantasma"))

    def test_pantalla_sin_salida_hacia_un_servicio(self) -> None:
        def sin_salida(d: dict[str, Any]) -> None:
            pantalla(d, "lab")["botones"] = [{"id": "volver", "texto": "Volver", "ir_a": "inicio"}]

        datos = con(sin_salida)
        pantalla(datos, "inicio")["botones"] = [pantalla(datos, "inicio")["botones"][0]]
        errores = errores_de_publicacion(datos, CATALOGO)
        assert any("inicio" in e and "servicio" in e for e in errores)
        assert any("lab" in e and "servicio" in e for e in errores)

    def test_un_ciclo_con_salida_es_valido(self) -> None:
        datos = con(
            lambda d: pantalla(d, "lab")["botones"].append(
                {"id": "volver", "texto": "Volver", "ir_a": "inicio"}
            )
        )
        assert errores_de_publicacion(datos, CATALOGO) == []

    def test_pantalla_sin_botones_es_un_callejon(self) -> None:
        datos = con(lambda d: pantalla(d, "lab").update(botones=[]))
        assert any("lab" in e for e in errores_de_publicacion(datos, CATALOGO))

    def test_las_pantallas_inalcanzables_no_se_exigen(self) -> None:
        datos = con(
            lambda d: d["pantallas"].append({"id": "borrador", "titulo": "Sin usar", "botones": []})
        )
        assert errores_de_publicacion(datos, CATALOGO) == []

    def test_servicio_inexistente(self) -> None:
        datos = con(lambda d: pantalla(d, "inicio")["botones"][1].update(emitir={"servicio": "Z"}))
        errores = errores_de_publicacion(datos, CATALOGO)
        assert any("farmacia" in e and "Z" in e for e in errores)

    def test_ventanilla_fija_inexistente(self) -> None:
        datos = con(
            lambda d: pantalla(d, "rut")["botones"][1].update(
                emitir={"servicio": "A", "ventanilla": "V9"}
            )
        )
        assert any("V9" in e for e in errores_de_publicacion(datos, CATALOGO))

    def test_ventanilla_fija_que_no_atiende_el_servicio(self) -> None:
        # CP-04: el destino fijo V3 para A se rechaza.
        datos = con(
            lambda d: pantalla(d, "rut")["botones"][1].update(
                emitir={"servicio": "A", "ventanilla": "V3"}
            )
        )
        errores = errores_de_publicacion(datos, CATALOGO)
        assert len(errores) == 1
        assert all(texto in errores[0] for texto in ("rut", "v1", "V3", "A"))
