"""Encuadre, recorte automatico y cabeza de las fotos."""
import numpy as np
import pytest
from PIL import Image

from ojo import a_entrada, caja_del_ave, encuadrar, normalizar


def mapa(filas, columnas, valor=0.9):
    m = np.full((18, 18), 0.02)
    m[filas, columnas] = valor
    return m


def test_encuadrar_toma_el_centro():
    f = Image.new("RGB", (400, 200), "black")
    f.paste("white", (100, 0, 300, 200))
    q = encuadrar(f)
    assert q.shape == (252, 252, 3) and q[:, 4:-4].min() > 250          # el borde se mezcla con el pixel vecino
    assert encuadrar(f, (0, 0, 90)).max() == 0


def test_recorta_alrededor_del_ave_y_no_se_sale_de_la_foto():
    x, y, l = caja_del_ave(mapa(slice(8, 11), slice(8, 11)), 500, 500)
    assert abs(x + l / 2 - 264) < 1 and abs(y + l / 2 - 264) < 1 and 110 < l < 130
    x, y, l = caja_del_ave(mapa(slice(0, 2), slice(16, 18)), 640, 480)
    assert x + l <= 640 and y >= 0 and l >= 0.25 * 480
    # en una foto apaisada el mapa cubre solo el cuadrado del centro
    x, _, l = caja_del_ave(mapa(slice(8, 10), slice(8, 10)), 1000, 500)
    assert abs(x + l / 2 - 500) < 1


def test_no_recorta_si_no_hay_ave_o_ya_llena_la_foto():
    assert caja_del_ave(np.full((18, 18), 0.1), 500, 400) is None
    assert caja_del_ave(mapa(slice(1, 17), slice(1, 17)), 500, 400) is None


def test_con_dos_aves_escoge_la_mas_grande():
    m = mapa(slice(2, 4), slice(2, 4)) + mapa(slice(10, 15), slice(10, 15))
    x, y, l = caja_del_ave(np.clip(m, 0, 1), 900, 900)
    assert x < 12.5 * 50 < x + l and y < 12.5 * 50 < y + l and x > 4 * 50


def test_los_vectores_quedan_de_largo_uno():
    v = np.random.default_rng(0).normal(size=(3, 1024))
    assert np.allclose(np.linalg.norm(normalizar(v), axis=1), 1, atol=1e-5)
    x = a_entrada(np.array([0, 255], np.uint8).repeat(252 * 252 * 3).reshape(2, 252, 252, 3))
    assert x.shape == (2, 3, 252, 252) and x[0].max() == -1 and x[1].min() == 1


def test_la_formula_usa_el_genero_cuando_hay_pocas_fotos():
    """40 generos de 5 especies que se parecen entre si, con 2 fotos cada una: apoyarse en el genero acierta mas."""
    torch = pytest.importorskip("torch")
    from entrenar_ojo import Jurado, formula, resumir
    azar = torch.Generator().manual_seed(0)
    al = lambda *t: torch.randn(*t, generator=azar)
    genero = torch.arange(40).repeat_interleave(5)
    centro = 2 * al(40, 24)[genero] + 0.8 * al(200, 24)
    y, ya = torch.arange(200).repeat_interleave(2), torch.arange(200).repeat_interleave(40)
    x, juez = centro[y] + al(400, 24), Jurado(centro[ya] + al(8000, 24), ya)
    con, sin = (juez.medir(*formula(resumir(x, y, g), 0.3, 1.0)) for g in (genero, 0 * genero))
    assert con["top1"] > sin["top1"] + 0.005 and con["error"] < sin["error"]
