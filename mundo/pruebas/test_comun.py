"""Las piezas compartidas: pasar las salidas de cada modelo a la lista maestra y cortar el audio."""
import numpy as np
import pytest

from comun import N, SR, a_especies, aves, mapa, ventanas


@pytest.mark.parametrize("modelo,salidas", [("birdnet_fuente", 16852), ("perch", 14795), ("geo", 14082)])
def test_a_especies_deja_el_mayor_de_las_repetidas(modelo, salidas):
    x = np.random.default_rng(0).normal(size=(3, salidas)).astype(np.float32)
    y = a_especies(x, modelo)
    s, e = mapa(modelo)
    lento = np.full((3, len(aves())), -30.0, np.float32)
    for k, i in zip(s, e):
        lento[:, i] = np.maximum(lento[:, i], x[:, k])
    assert np.array_equal(y, lento)


def test_ventanas_de_cinco_segundos():
    rng = np.random.default_rng(0)
    x, ini = ventanas(rng.normal(0, 0.1, SR * 2).astype(np.float32))
    assert x.shape == (1, N) and ini.tolist() == [0]                       # corto: se rellena
    x, ini = ventanas(rng.normal(0, 0.1, SR * 13).astype(np.float32))
    assert x.shape == (3, N) and ini.tolist() == [0, 5, 8]                 # lo que sobra al final tambien cuenta
    assert np.allclose(np.abs(x).max(1), 0.9)


def test_ventanas_escoge_donde_canta():
    y = np.random.default_rng(0).normal(0, 0.001, SR * 50).astype(np.float32)
    t = np.arange(N) / SR
    y[SR * 20:SR * 25] += (0.5 * np.sin(2 * np.pi * 4000 * t)).astype(np.float32)
    _, ini = ventanas(y, maximo=2)
    assert 20 in ini


def test_ventanas_no_se_rompe_con_silencio():
    x, _ = ventanas(np.zeros(SR * 6, np.float32))
    assert np.isfinite(x).all()
