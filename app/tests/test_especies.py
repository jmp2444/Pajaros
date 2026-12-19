import json

from conftest import RAIZ
from especies import AVES, ZONAS, nombre_comun, zona


def test_mismas_23_aves_que_el_modelo():
    r1 = json.loads((RAIZ / "runs/R1-ajuste-ruido/config.json").read_text())
    assert AVES == sorted(AVES) and len(AVES) == 23
    assert set(AVES) == set(r1["especies"]) - {"sin_ave"}
    assert sum(len(v) for v in ZONAS.values()) == 23


def test_nombres():
    assert nombre_comun("Turdus fuscater") == "Mirla patinaranja"
    assert nombre_comun("Rallus semiplumbeus") == "Tingua bogotana"
    assert nombre_comun("sin_ave") == "Ningún ave (ruido de ciudad)"
    assert nombre_comun("Momotus aequatorialis") == "Barranquero"
    assert nombre_comun("Xus yus") == "Xus yus"
    assert zona("Zenaida auriculata") == "Calle"
