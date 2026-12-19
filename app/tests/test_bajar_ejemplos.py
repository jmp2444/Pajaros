import csv
from pathlib import Path

from bajar_ejemplos import Candidato, candidatos, escoger, sirve
from conftest import RAIZ


def test_nunca_entrena_ni_examen():
    grab = {f["grabacion"]: f["parte"] for f in csv.DictReader(open(RAIZ / "data/trozos.csv", encoding="utf-8"))}
    lista = candidatos(RAIZ, por_especie=3)
    assert lista
    for c in lista:
        assert grab.get(c.archivo.stem, "calle") not in {"entrena", "examen"}


def test_candidatos_cubren_los_casos():
    casos = {c.caso for c in candidatos(RAIZ, por_especie=2)}
    assert casos >= {"ave", "amenazada", "desconocida"}


def test_sirve_por_caso():
    cfg = {"umbral_sonido": .4, "umbral_alerta": .6}
    ave = Candidato(Path("a.wav"), "Turdus fuscater", "ave", "validación", "A", "cc-by", "u")
    assert sirve(ave, [("Turdus fuscater", .8), ("B", .1), ("C", .1)], cfg)
    assert not sirve(ave, [("Mimus gilvus", .8), ("B", .1), ("C", .1)], cfg)
    ame = Candidato(Path("b.wav"), "Rallus semiplumbeus", "amenazada", "validación", "A", "cc-by", "u")
    assert sirve(ame, [("Rallus semiplumbeus", .7), ("B", .2), ("C", .1)], cfg)
    assert not sirve(ame, [("Rallus semiplumbeus", .5), ("B", .3), ("C", .2)], cfg)
    des = Candidato(Path("c.wav"), "Momotus aequatorialis", "desconocida", "nunca entrenada", "A", "cc-by", "u")
    assert sirve(des, [("Turdus fuscater", .3), ("B", .3), ("C", .2)], cfg)
    assert not sirve(des, [("Turdus fuscater", .9), ("B", .05), ("C", .05)], cfg)
    ruido = Candidato(Path("d.wav"), "sin_ave", "ruido", "ruido de ciudad", "", "", "")
    assert sirve(ruido, [("sin_ave", .9), ("B", .05), ("C", .05)], cfg)


def test_escoger_tres_aves_distintas():
    cfg = {"umbral_sonido": .4, "umbral_alerta": .6}

    def ave(nombre, esp):
        return (Candidato(Path(nombre), esp, "ave", "validación", "A", "cc-by", "u"), [(esp, .9), ("B", .05), ("C", .05)])

    evaluados = [ave("1.wav", "Turdus fuscater"), ave("2.wav", "Turdus fuscater"),
                 ave("3.wav", "Zonotrichia capensis"), ave("4.wav", "Colibri coruscans")]
    elegidos = escoger(evaluados, cfg)
    assert len(elegidos) == 3 and len({c.especie for c in elegidos}) == 3
