"""TD-15 y TD-18: reglas de orden como funciones puras (CP-09, CP-12 sin TD-19)."""

from datetime import datetime, timedelta

from atencion.motor import (
    Candidato,
    PuestoLibre,
    ReglaCola,
    ciclo_de,
    elegir,
    ordenar_puestos,
    secuencia,
)

INICIO = datetime(2026, 12, 2, 9, 0)


def turno(
    id: int, minuto: int, servicio: str = "A", cola: int = 1, preferencial: bool = False
) -> Candidato:
    return Candidato(id, cola, servicio, preferencial, INICIO + timedelta(minutes=minuto))


EMISION = {1: ReglaCola()}


class TestOrdenDeEmision:
    def test_cp09_usa_la_hora_de_emision_aunque_lleguen_desordenados(self) -> None:
        candidatos = [turno(1, 10), turno(2, 0), turno(3, 5)]
        assert [c.id for c in secuencia(candidatos, ReglaCola(), 3)] == [2, 3, 1]

    def test_cp09_a_igual_hora_gana_el_registrado_primero(self) -> None:
        eleccion = elegir([turno(7, 0), turno(4, 0)], EMISION)
        assert eleccion is not None and eleccion.turno == 4

    def test_sin_candidatos_no_hay_eleccion(self) -> None:
        assert elegir([], EMISION) is None

    def test_sin_regla_preferencial_la_preferencia_no_cambia_el_orden(self) -> None:
        candidatos = [turno(1, 0), turno(2, 5, preferencial=True)]
        eleccion = elegir(candidatos, EMISION)
        assert eleccion is not None and (eleccion.turno, eleccion.regla) == (1, "emision")


class TestPreferencial:
    REGLA = {1: ReglaCola(preferencial=True)}

    def test_cp12_preferenciales_primero_y_entre_ellos_por_emision(self) -> None:
        a001 = turno(1, 0)
        a002 = turno(2, 5, preferencial=True)
        a003 = turno(3, 10, preferencial=True)
        orden = secuencia([a001, a002, a003], self.REGLA[1], 3)
        assert [c.id for c in orden] == [2, 3, 1]

    def test_la_eleccion_informa_la_regla_aplicada(self) -> None:
        eleccion = elegir([turno(1, 0), turno(2, 5, preferencial=True)], self.REGLA)
        assert eleccion is not None and (eleccion.turno, eleccion.regla) == (2, "preferencial")


class TestAlternancia:
    CICLO = ciclo_de({"A": 2, "B": 1})

    def test_el_ciclo_repite_cada_servicio_segun_su_peso_en_orden(self) -> None:
        assert self.CICLO == ("A", "A", "B")
        assert ciclo_de({"B": 1, "A": 2}) == ("A", "A", "B")
        assert ciclo_de({}) == ()

    def test_cp09_con_ambas_colas_abastecidas_reproduce_a_a_b(self) -> None:
        candidatos = [turno(i, i, "A") for i in range(1, 5)] + [
            turno(10 + i, i, "B") for i in range(1, 3)
        ]
        orden = secuencia(candidatos, ReglaCola(ciclo=self.CICLO), 6)
        assert [c.servicio for c in orden] == ["A", "A", "B", "A", "A", "B"]

    def test_cp09_con_b_vacia_sigue_con_a(self) -> None:
        candidatos = [turno(i, i, "A") for i in range(1, 5)]
        orden = secuencia(candidatos, ReglaCola(ciclo=self.CICLO), 4)
        assert [c.id for c in orden] == [1, 2, 3, 4]

    def test_cp09_con_horas_iguales_dentro_del_servicio_gana_el_registrado_primero(self) -> None:
        candidatos = [turno(5, 0, "A"), turno(3, 0, "A"), turno(9, 0, "B")]
        orden = secuencia(candidatos, ReglaCola(ciclo=self.CICLO), 3)
        assert [c.id for c in orden] == [3, 5, 9]

    def test_la_eleccion_avanza_la_posicion_del_ciclo(self) -> None:
        candidatos = [turno(1, 0, "A"), turno(2, 1, "B")]
        eleccion = elegir(candidatos, {1: ReglaCola(ciclo=self.CICLO, posicion=2)})
        assert eleccion is not None
        assert (eleccion.turno, eleccion.posicion, eleccion.regla) == (2, 0, "alternancia")

    def test_si_falta_el_servicio_del_turno_se_salta_y_la_posicion_sigue_al_usado(self) -> None:
        eleccion = elegir([turno(1, 0, "A")], {1: ReglaCola(ciclo=self.CICLO, posicion=2)})
        assert eleccion is not None and (eleccion.turno, eleccion.posicion) == (1, 1)

    def test_un_servicio_fuera_del_ciclo_se_atiende_por_emision(self) -> None:
        eleccion = elegir([turno(1, 0, "R")], {1: ReglaCola(ciclo=self.CICLO)})
        assert eleccion is not None and (eleccion.turno, eleccion.regla) == (1, "emision")

    def test_la_preferencia_va_antes_que_el_ciclo_y_no_lo_avanza(self) -> None:
        candidatos = [turno(1, 0, "A"), turno(2, 9, "B", preferencial=True)]
        regla = ReglaCola(preferencial=True, ciclo=self.CICLO, posicion=0)
        eleccion = elegir(candidatos, {1: regla})
        assert eleccion is not None
        assert (eleccion.turno, eleccion.regla, eleccion.posicion) == (2, "preferencial", None)


class TestVariasColas:
    def test_entre_colas_gana_la_cabeza_mas_antigua(self) -> None:
        candidatos = [turno(1, 5, cola=1), turno(2, 0, "B", cola=2)]
        eleccion = elegir(candidatos, {1: ReglaCola(), 2: ReglaCola()})
        assert eleccion is not None and (eleccion.turno, eleccion.cola) == (2, 2)

    def test_una_cabeza_preferencial_va_antes_que_otra_cola(self) -> None:
        candidatos = [turno(1, 0, cola=1), turno(2, 9, "B", cola=2, preferencial=True)]
        reglas = {1: ReglaCola(), 2: ReglaCola(preferencial=True)}
        eleccion = elegir(candidatos, reglas)
        assert eleccion is not None and eleccion.turno == 2

    def test_a_igual_hora_entre_colas_gana_el_registrado_primero(self) -> None:
        candidatos = [turno(8, 0, cola=1), turno(3, 0, "B", cola=2)]
        eleccion = elegir(candidatos, {1: ReglaCola(), 2: ReglaCola()})
        assert eleccion is not None and eleccion.turno == 3


class TestOrdenDePuestos:
    V1 = PuestoLibre(1, "V1", INICIO + timedelta(minutes=5))
    V2 = PuestoLibre(2, "V2", INICIO)
    V3 = PuestoLibre(3, "V3", INICIO + timedelta(minutes=1))

    def test_cp10_mayor_tiempo_disponible_elige_al_libre_hace_mas(self) -> None:
        orden = ordenar_puestos([self.V1, self.V2, self.V3], "mayor_tiempo", None)
        assert [p.nombre for p in orden] == ["V2", "V3", "V1"]

    def test_a_igual_tiempo_disponible_decide_el_nombre(self) -> None:
        b = PuestoLibre(9, "B", INICIO)
        a = PuestoLibre(8, "A", INICIO)
        assert [p.nombre for p in ordenar_puestos([b, a], "mayor_tiempo", None)] == ["A", "B"]

    def test_cp10_rotacion_parte_por_el_primero_y_sigue_al_ultimo_usado(self) -> None:
        puestos = [self.V2, self.V3, self.V1]
        assert [p.nombre for p in ordenar_puestos(puestos, "rotacion", None)] == ["V1", "V2", "V3"]
        assert [p.nombre for p in ordenar_puestos(puestos, "rotacion", "V1")] == ["V2", "V3", "V1"]
        assert [p.nombre for p in ordenar_puestos(puestos, "rotacion", "V3")] == ["V1", "V2", "V3"]

    def test_la_rotacion_sigue_aunque_el_ultimo_ya_no_este_libre(self) -> None:
        orden = ordenar_puestos([self.V1, self.V3], "rotacion", "V2")
        assert [p.nombre for p in orden] == ["V3", "V1"]
