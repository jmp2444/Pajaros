"""El examen no se puede colar en el entrenamiento: por persona, por identidad ni por dia y sitio."""
import re

import numpy as np
import pytest

from audios_repetidos import marcas
from comun import DATOS, leer
from entrenar_oido import ENTRENA, del_examen, las_que_validan, para_entrenar
from fotos import leer_lista
from limpieza import choca, fotos_limpias, limpiar, otras_cuentas, quien, sin_repetir
from listar_fotos import quienes_pasan
from listar_sonido import persona
from medir_foto import una_por_observacion


def fila(e, f, la, lo, autor="Ana"):
    return {"especie": e, "fecha": f, "lat": la, "lon": lo, "autor": autor}


EXAMEN = [fila("Turdus fuscater", "2026-05-01", "4.71", "-74.07", "Luis Peña"), fila("Colibri coruscans", "2026-06-02", "", "", "luisp")]


def test_choca():
    casos = [(fila("Turdus fuscater", "2026-05-01", "4.70", "-74.06"), True),      # el amigo que grabo al lado
             (fila("Turdus fuscater", "2026-05-01", "4.55", "-74.20"), True),      # el sitio de una amenazada sale corrido
             (fila("Turdus fuscater", "2026-08-15", "4.705", "-74.072"), True),    # volvio al mismo arbol
             (fila("Turdus fuscater", "2026-05-02", "4.69", "-74.05"), False),     # otro dia, otra parte de la ciudad
             (fila("Turdus fuscater", "2026-05-01", "6.20", "-75.50"), False),     # otra ciudad
             (fila("Turdus merula", "2026-05-01", "4.71", "-74.07"), False),       # otra especie
             (fila("Turdus fuscater", "2026-05-01", "", ""), True),                # sin sitio: por si acaso, fuera
             (fila("Colibri coruscans", "2026-06-02", "4.7", "-74"), True)]
    assert choca([c for c, _ in casos], EXAMEN) == [r for _, r in casos]
    assert len(limpiar([c for c, _ in casos], EXAMEN)) == 3
    assert not limpiar([fila("Turdus merula", "2026-01-01", "50", "3", "LUIS PENA")], EXAMEN)       # la misma persona, otra ave


def test_nadie_del_examen_de_sonido_entrena_ni_valida():
    quien = lambda filas: {persona(x["autor"]) for x in filas}
    examen, valida = [x for x in del_examen() if x["parte"] == "examen"], las_que_validan()
    entrenan = [x for t, p, _ in ENTRENA for x in leer(DATOS / f"{t}.csv") if x["parte"] == p and para_entrenar(x)]
    assert len(examen) > 6000 and len(entrenan) > 20000 and len(valida) > 3000
    assert not quien(examen) & quien(entrenan) and not quien(examen) & quien(valida) and not quien(valida) & quien(entrenan)
    assert len(otras_cuentas()) > 40 and not otras_cuentas() & quien(entrenan + valida)
    assert not {x["id"] for x in examen} & {x["id"] for x in entrenan + valida}
    assert all(x["fecha"] >= "2026-04-01" for x in examen + valida)
    assert not any(re.search(r"\bnd\b", x["licencia"].lower()) for x in entrenan)          # "cc-by-nc-nd" y ".../by-nc-nd/4.0/"
    assert not any(choca(limpiar(entrenan, examen), examen))


def test_un_nombre_de_pila_o_en_otro_alfabeto_no_junta_dos_cuentas():
    foto = lambda autor, cuenta: fila("Turdus merula", "2026-01-01", "50", "3", autor) | {"persona": cuenta}
    distintas = [foto("Alex", "1"), foto("alex", "2"), foto("管牧山", "3"), foto("Илья Сухов", "4"), foto("", "5")]
    assert len({quien(x) for x in distintas}) == 5
    assert quien(foto("Luis Peña", "6")) == quien(foto("LUIS PENA", "7")) == quien(fila("Turdus merula", "2026-01-01", "50", "3", "luis peña"))
    assert quien(fila("Turdus merula", "2026-01-01", "50", "3", "Илья Сухов")) == "Илья Сухов"


def test_quien_esta_en_el_examen_de_raras_no_entrena_con_esa_especie():
    otra, misma = fila("Turdus merula", "2026-01-01", "50", "3", "LUIS PENA"), fila("Turdus fuscater", "2020-01-01", "6", "-75", "luis peña")
    assert sin_repetir([otra, misma, fila("Turdus fuscater", "2026-05-01", "4.70", "-74.06")], EXAMEN) == [otra]
    raras, primero = leer_lista(DATOS / "fotos_raras.csv.gz"), {x["especie"] for x in leer_lista(parte="examen")}
    assert len(raras) > 4000 and not primero & {x["especie"] for x in raras} and all(x["fecha"] >= "2026-03-01" for x in raras)
    pares = lambda filas: {(x["especie"], x["persona"]) for x in filas}
    for parte in ("entrena", "ajuste"):
        quedan = fotos_limpias(leer_lista(parte=parte), parte)
        assert len(quedan) > 0.9 * len(leer_lista(parte=parte)) and not pares(quedan) & pares(raras)
        assert not {x["foto"] for x in quedan} & {x["foto"] for x in raras}


def test_la_misma_cuenta_con_otro_nombre_no_entrena():
    foto = lambda e, autor, cuenta: fila(e, "2019-01-01", "50", "3", autor) | {"persona": cuenta}
    examen = [foto("Turdus fuscater", "James Eaton", "9") | {"fecha": "2026-05-01"}]
    otra, ajena = foto("Turdus merula", "james_birdtourasia", "9"), foto("Turdus merula", "Ana", "10")
    assert limpiar([otra, ajena], examen) == [ajena]
    assert sin_repetir([otra, ajena, foto("Turdus fuscater", "james_birdtourasia", "9")], examen) == [otra, ajena]


def test_nadie_del_examen_de_fotos_entrena_por_ninguna_lista():
    examen, raras = leer_lista(parte="examen"), leer_lista(DATOS / "fotos_raras.csv.gz")
    gente, pares, numeros = {x["persona"] for x in examen}, {(x["especie"], x["persona"]) for x in raras}, {x["foto"] for x in examen + raras}
    assert len(examen) > 16000
    for lista in ("fotos_unicas", "fotos_commons"):
        filas = leer_lista(DATOS / f"{lista}.csv.gz")
        quedan = fotos_limpias(filas)
        assert len(quedan) > 1000 and len({x["foto"] for x in filas}) == len(filas)
        assert not {x["persona"] for x in quedan} & gente and not {(x["especie"], x["persona"]) for x in quedan} & pares and not {x["foto"] for x in quedan} & numeros
        assert not any(re.search(r"\bnd\b", x["licencia"].lower()) for x in filas)
    pasan = {x["persona"] for x in leer(DATOS / "pasan_a_entrenar.csv")}
    assert pasan and not pasan & {x["persona"] for x in leer_lista() if x["parte"] != "entrena"} and pasan & {x["persona"] for x in leer_lista(DATOS / "fotos_unicas.csv.gz")}


def test_pasan_a_entrenar_las_menos_personas_que_alcancen():
    solo_de = {1: {"a", "b"}, 2: {"b", "c"}, 3: {"c"}, 4: {"d"}, 5: {"d"}}
    assert quienes_pasan(solo_de, {1: 9, 2: 1, 3: 2, 4: 7, 5: 0}) == [2, 5, 1]              # 5 cubre lo mismo que 4 y no saca nada del examen
    assert quienes_pasan({}, {}) == []


def test_el_mismo_audio_se_reconoce_aunque_el_archivo_este_corrido():
    azar = np.random.default_rng(0)
    a, otro = azar.bytes(70_000), azar.bytes(70_000)
    iguales = lambda x, y: len(np.intersect1d(marcas(x), marcas(y)))
    assert iguales(b"etiqueta de otro sitio" + a, a) > 20 and not iguales(a, otro) and not len(marcas(bytes(70_000)))


def test_dos_fotos_del_mismo_rato_cuentan_una_vez():
    f = [fila("Turdus fuscater", "2026-05-01", la, "-74.07") | {"persona": p, "foto": str(i)} for i, (la, p) in enumerate((("4.71", "1"), ("4.71", "1"), ("4.71", "2"), ("4.80", "1")))]
    assert [x["foto"] for x in una_por_observacion(f)] == ["0", "2", "3"]


@pytest.mark.parametrize("campo", ["foto", "persona"])
def test_fotos_sin_repetidos_entre_partes(campo):
    f = leer_lista()
    por = {p: {x[campo] for x in f if x["parte"] == p} for p in ("entrena", "ajuste", "examen")}
    assert not por["entrena"] & por["examen"] and not por["entrena"] & por["ajuste"] and not por["ajuste"] & por["examen"]
    assert all(x["fecha"] >= "2026-03-01" for x in f if x["parte"] != "entrena")


def test_el_control_del_examen_mira_la_fila_con_que_se_entreno():
    """Un audio anotado con dos especies: una choca con el examen y la otra no. Entrenar usa la limpia, y el control tiene que saberlo."""
    from medir_sonido import las_que_chocan
    fila = lambda n, especie, autor, lat, dia="2026-05-20": {"id": n, "especie": especie, "autor": autor, "fecha": dia, "lat": lat, "lon": "16.75"}
    examen = [fila("E1", "Lanius collurio", "ana", "47.752", "2026-07-05"), fila("E2", "Turdus merula", "luis", "10")]
    dos = [fila("A", "Nycticorax nycticorax", "eva", "47.753"), fila("A", "Lanius collurio", "eva", "47.753")]
    assert las_que_chocan({"A"}, dos, examen) == set() == las_que_chocan({"A"}, dos[::-1], examen)
    assert las_que_chocan({"A"}, dos[1:], examen) == {"A"}                                  # si solo estuviera la que choca, no empieza
    assert las_que_chocan({"B"}, [fila("B", "Parus major", "luis", "47")], examen) == {"B"}   # alguien del examen
    assert las_que_chocan({"C"}, dos, examen) == {"C"}                                      # una que no esta en las listas
