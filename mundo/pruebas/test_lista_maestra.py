"""Comprueba la lista maestra y los cruces de nombres. Uso: python -m pytest mundo/pruebas -q"""
import csv
from pathlib import Path

import pytest

DATOS = Path(__file__).resolve().parent.parent / "datos"


def leer(nombre):
    with open(DATOS / nombre, encoding="utf-8") as f:
        return list(csv.DictReader(f))


AVES = leer("especies_mundo.csv")
NOMBRES = {x["nombre_cientifico"] for x in AVES}


def test_lista_completa_y_sin_repetidos():
    assert len(AVES) == 11131 == len(NOMBRES)
    assert [int(x["indice"]) for x in AVES] == list(range(len(AVES)))


@pytest.mark.parametrize("modelo,salidas,minimo", [
    ("birdnet", 11725, 9700), ("birdnet_fuente", 16852, 10600), ("birdnet_movil", 10064, 8000), ("perch", 14795, 10200), ("geo", 14082, 10300), ("inat", 11387, 11000)])
def test_cada_modelo_cubre_lo_que_se_reporta(modelo, salidas, minimo):
    f = leer(f"etiquetas_{modelo}.csv")
    assert len(f) == salidas
    assert len({x["especie"] for x in f} - {""}) >= minimo
    for x in f:
        assert (int(x["avilist"]) >= 0) == bool(x["especie"])
        if x["especie"]:
            assert AVES[int(x["avilist"])]["nombre_cientifico"] == x["especie"]


@pytest.mark.parametrize("modelo", ["birdnet", "birdnet_fuente", "birdnet_movil", "perch", "geo"])
def test_las_salidas_van_en_orden(modelo):
    assert [int(x["salida"]) for x in leer(f"etiquetas_{modelo}.csv")] == list(range(len(leer(f"etiquetas_{modelo}.csv"))))


@pytest.mark.parametrize("modelo,etiqueta,especie", [
    ("perch", "Cyanocorax caeruleus", "Cyanocorax coeruleus"),      # cambio de ortografia, no Urocissa caerulea
    ("perch", "Coccothraustes vespertinus", "Hesperiphona vespertina"),
    ("birdnet", "Corvus cornix", "Corvus corone"),                  # AviList las junta
    ("inat", "Corvus moriorum", ""),                                # extinta: no se inventa pareja
    ("inat", "Icterus bullockii", "Icterus bullockiorum")])
def test_sinonimos_revisados_a_mano(modelo, etiqueta, especie):
    assert next(x["especie"] for x in leer(f"etiquetas_{modelo}.csv") if x["etiqueta"] == etiqueta) == especie


def test_las_aves_del_proyecto_conservan_su_nombre():
    es = {x["nombre_cientifico"]: x["nombre_es"] for x in AVES}
    assert es["Turdus fuscater"] == "mirla patinaranja"
    assert es["Zonotrichia capensis"] == "copetón"
    assert es["Rallus semiplumbeus"] == "tingua bogotana"


def test_ninguna_ave_de_la_lista_cuenta_como_otra_cosa():
    """La tabla de BirdNET trae 80 aves sin clase o con una errada: contarlas como ruido las borraba del modelo."""
    for t in ("birdnet", "birdnet_movil", "birdnet_fuente", "perch", "geo", "inat"):
        mal = [x["etiqueta"] for x in leer(f"etiquetas_{t}.csv") if int(x["avilist"]) < 0 and x["etiqueta"] in NOMBRES]
        assert not mal, (t, mal[:5])
