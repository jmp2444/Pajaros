"""La cuenta final: mezcla de modelos, lugar y umbrales."""
import numpy as np

from comun import aves
from decidir import conoce, decidir, mezclar, resumir, seguridad

S = len(aves())
C = {"pesos": {"birdnet": 1.0, "perch": 0.5}, "neutro": {"birdnet": -6.0, "perch": -8.0}, "lugar_peso": 1.0,
     "lugar_piso": 1e-3, "lugar_desconocida": 0.01, "umbral_ave": 0.6, "umbral_quiza": 0.3}


def test_seguridad_suma_uno():
    p = seguridad(np.random.default_rng(0).normal(0, 40, (4, S)))
    assert np.allclose(p.sum(1), 1) and (p >= 0).all()


def test_la_que_un_modelo_no_conoce_no_queda_condenada():
    solo_perch = np.flatnonzero(conoce("perch") & ~conoce("birdnet"))
    assert len(solo_perch) > 20
    b, p = np.full((1, S), -10.0), np.full((1, S), -20.0)
    b[0, ~conoce("birdnet")] = -30
    p[0, solo_perch[0]] = -0.1
    assert mezclar({"birdnet": b, "perch": p}, None, C)[0].argmax() == solo_perch[0]


def test_el_lugar_desempata():
    b = np.full((1, S), -10.0)
    dos = np.flatnonzero(conoce("birdnet") & conoce("perch"))[[5, 900]]
    b[0, dos] = [3.0, 2.8]
    g = np.full((1, S), 0.001)
    g[0, dos] = [0.001, 0.9]
    c = C | {"pesos": {"birdnet": 1.0}}
    assert mezclar({"birdnet": b}, None, c)[0].argmax() == dos[0]
    assert mezclar({"birdnet": b}, g, c)[0].argmax() == dos[1]
    g[0, dos[1]] = np.nan                                       # sin dato no es lo mismo que "no vive ahi"
    assert np.isfinite(mezclar({"birdnet": b}, g, c)).all()


def test_estados():
    p = np.full(S, 1e-6)
    for valor, estado in ((0.7, "ave"), (0.4, "quiza"), (0.1, "no_la_conozco")):
        p[7] = valor
        assert decidir(p, C)[0] == estado and decidir(p, C)[1][0] == 7
    assert decidir(p, C, no_ave=True)[0] == "no_es_ave"


def test_resumir_perch_es_una_torta():
    x = np.random.default_rng(0).normal(0, 3, (3, S))
    r = resumir("perch", x)
    assert r.shape == (S,) and r.max() <= 0
    assert np.allclose(resumir("birdnet", x), x.mean(0), atol=1e-5)
