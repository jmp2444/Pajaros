"""Las piezas compartidas: pasar las salidas de cada modelo a la lista maestra y cortar el audio."""
import numpy as np
import pytest

import volumen
from comun import N, SR, a_especies, aves, energia, mapa, partir, ventanas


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


def test_el_volumen_es_el_de_los_tramos_que_se_oyeron(monkeypatch):
    y = np.random.default_rng(0).normal(0, 0.01, SR * 30).astype(np.float32) * np.repeat([1, 6, 2, 5, 3, 4], N)
    e = energia(partir(y)[0])
    assert np.argsort(e).tolist() == [0, 2, 4, 5, 3, 1]
    monkeypatch.setattr(volumen, "volumenes", lambda: {"a": e})
    assert ventanas(y, maximo=3)[1].tolist() == [5, 15, 25]
    assert np.allclose(volumen.de("a", 3), e[[1, 3, 5]] / e[1])
    assert volumen.de("a", 6).argmax() == 1 and volumen.de("otra", 4).tolist() == [1, 1, 1, 1]
