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

    def test_un_boton_final_puede_emitir_turnos_preferenciales(self) -> None:
        definicion = leer_definicion(
            con(lambda d: pantalla(d, "inicio")["botones"][1]["emitir"].update(preferencial=True))
        )
        farmacia = definicion.pantallas["inicio"].botones[1].accion
        assert farmacia == Emitir("B", None, preferencial=True)
        muestras = leer_definicion(flujo_valido()).pantallas["inicio"].botones[1].accion
        assert muestras == Emitir("B", None, preferencial=False)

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
            (
                lambda d: pantalla(d, "inicio")["botones"][1]["emitir"].update(preferencial="sí"),
                "farmacia",
            ),
        ],
    )
    def test_estructura_invalida_identifica_el_paso(self, cambio: Any, mensaje: str) -> None:
        with pytest.raises(DefinicionInvalida) as error:
            leer_definicion(con(cambio))
        assert mensaje in str(error.value)

    @pytest.mark.parametrize("raiz", [None, [], "texto", 3])
    def test_la_raiz_debe_ser_un_objeto(self, raiz: Any) -> None:
        with pytest.raises(DefinicionInvalida, match=r"^Definición"):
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


class TestUbicacionDeLosErrores:
    """Cada error de estructura identifica el paso (CP-03)."""

    @pytest.mark.parametrize(
        ("cambio", "ubicacion"),
        [
            (lambda d: d["pantallas"].append("texto"), "Pantalla"),
            (lambda d: d["pantallas"].append({"titulo": "x", "botones": []}), "Pantalla"),
            (lambda d: pantalla(d, "lab").update(botones="x"), "Pantalla «lab»"),
            (lambda d: pantalla(d, "rut").update(campos="x"), "Pantalla «rut»"),
            (lambda d: pantalla(d, "rut")["campos"].append("x"), "Pantalla «rut»"),
            (lambda d: pantalla(d, "rut")["campos"][0].pop("id"), "Pantalla «rut»"),
            (lambda d: pantalla(d, "rut")["campos"][0].pop("tipo"), "campo «rut»"),
            (lambda d: pantalla(d, "rut")["campos"][0].pop("etiqueta"), "campo «rut»"),
            (
                lambda d: pantalla(d, "rut")["campos"].append(
                    {"id": "rut", "tipo": "rut", "etiqueta": "Otra vez"}
                ),
                "Pantalla «rut», campos",
            ),
            (lambda d: pantalla(d, "lab")["botones"].append("x"), "Pantalla «lab»"),
            (lambda d: pantalla(d, "lab")["botones"][0].pop("id"), "Pantalla «lab»"),
            (lambda d: pantalla(d, "lab")["botones"][0].update(ir_a=""), "botón «muestras»"),
            (
                lambda d: pantalla(d, "inicio")["botones"][1].update(emitir="B"),
                "botón «farmacia», emitir",
            ),
            (
                lambda d: pantalla(d, "rut")["botones"][1]["emitir"].update(ventanilla=1),
                "botón «v1»",
            ),
            (
                lambda d: pantalla(d, "lab")["botones"].append(
                    {"id": "muestras", "texto": "otra", "ir_a": "rut"}
                ),
                "Pantalla «lab», botones",
            ),
            (lambda d: d.update(pantallas="x"), "Definición"),
            (lambda d: d.pop("inicio"), "Definición"),
            (lambda d: d["pantallas"].append(copy.deepcopy(d["pantallas"][0])), "Pantallas"),
        ],
    )
    def test_el_error_nombra_donde_ocurre(self, cambio: Any, ubicacion: str) -> None:
        with pytest.raises(DefinicionInvalida) as error:
            leer_definicion(con(cambio))
        assert ubicacion in str(error.value)
        assert not str(error.value).startswith("None")

    @pytest.mark.parametrize(
        ("segundos", "valido"), [(9, False), (10, True), (600, True), (601, False)]
    )
    def test_limites_de_inactividad(self, segundos: int, valido: bool) -> None:
        datos = con(lambda d: d.update(inactividad_segundos=segundos))
        if valido:
            assert leer_definicion(datos).inactividad_segundos == segundos
        else:
            with pytest.raises(DefinicionInvalida):
                leer_definicion(datos)


def test_una_cadena_larga_hasta_el_servicio_es_valida() -> None:
    """La emisión está a tres pantallas del inicio, sin atajos."""
    datos = {
        "inicio": "a",
        "pantallas": [
            {"id": "a", "titulo": "A", "botones": [{"id": "b", "texto": "B", "ir_a": "b"}]},
            {"id": "b", "titulo": "B", "botones": [{"id": "c", "texto": "C", "ir_a": "c"}]},
            {"id": "c", "titulo": "C", "botones": [{"id": "d", "texto": "D", "ir_a": "d"}]},
            {
                "id": "d",
                "titulo": "D",
                "botones": [{"id": "s", "texto": "S", "emitir": {"servicio": "A"}}],
            },
        ],
    }
    assert errores_de_publicacion(datos, CATALOGO) == []


def test_un_ciclo_sin_salida_es_un_error() -> None:
    datos = {
        "inicio": "a",
        "pantallas": [
            {"id": "a", "titulo": "A", "botones": [{"id": "b", "texto": "B", "ir_a": "b"}]},
            {"id": "b", "titulo": "B", "botones": [{"id": "a", "texto": "A", "ir_a": "a"}]},
        ],
    }
    assert len(errores_de_publicacion(datos, CATALOGO)) == 2


def test_el_borrador_inicial_de_un_flujo_nuevo_se_puede_leer() -> None:
    from flujos.models import borrador_inicial

    definicion = leer_definicion(borrador_inicial())
    assert (definicion.inicio, definicion.inactividad_segundos) == ("inicio", 60)
