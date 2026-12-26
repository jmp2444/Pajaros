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
    v[:, 512:] *= 9
    dos, uno = normalizar(v), normalizar(v, "grande")
    assert np.allclose(np.linalg.norm(dos, axis=1), 1, atol=1e-5) and np.allclose(np.linalg.norm(uno, axis=1), 1, atol=1e-5)
    # en el mediano cada mitad vale igual; en el grande manda la mas larga
    assert np.allclose(np.linalg.norm(dos[:, :512], axis=1), 0.5 ** 0.5, atol=1e-5) and np.linalg.norm(uno[:, :512], axis=1).max() < 0.2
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
    x, xa = centro[y] + al(400, 24), centro[ya] + al(8000, 24)
    juez = Jurado(xa, xa, ya)
    con, sin = (juez.medir(dict(zip("wb", formula(resumir(x, y, g), 0.3, 1.0)))) for g in (genero, 0 * genero))
    assert con["top1"] > sin["top1"] + 0.005 and con["error"] < sin["error"]


def test_el_nombre_ayuda_a_las_especies_con_pocas_fotos_o_ninguna():
    """300 especies cuyo nombre da una pista de como se ven. 30 no tienen fotos y las demas, dos: con la pista acierta mas en todas."""
    torch = pytest.importorskip("torch")
    from entrenar_ojo import Jurado, formula, resumir, segun_el_nombre
    azar = torch.Generator().manual_seed(0)
    al = lambda *t: torch.randn(*t, generator=azar)
    nombre, genero = al(300, 16), torch.arange(300) // 3
    centro = nombre @ al(16, 24) / 3 + 0.4 * al(300, 24)
    y, ya = torch.arange(270).repeat_interleave(2), torch.arange(300).repeat_interleave(20)
    x, xa = centro[y] + al(540, 24), centro[ya] + al(6000, 24)
    r = resumir(x, y, genero)
    previa, explica = segun_el_nombre(r, nombre)
    assert 0.4 < explica < 1
    con, sin = (dict(zip("wb", formula(r, 0.3, 1.0, p))) for p in (previa, None))
    todas, nuevas = Jurado(xa, xa, ya), Jurado(xa[5400:], xa[5400:], ya[5400:])
    assert todas.medir(con)["top1"] > todas.medir(sin)["top1"] + 0.03
    assert nuevas.medir(con)["top1"] > 0.15 and nuevas.medir(sin)["top1"] < 0.05


def test_la_app_da_lo_mismo_que_el_entrenamiento(monkeypatch):
    """Las piezas que se guardan dan el puntaje de la red entrenada; con fuerza 0, el de la formula."""
    torch = pytest.importorskip("torch")
    import decidir
    from entrenar_ojo import Cabeza, con_fuerza
    azar = np.random.default_rng(1)
    v, w0, b0 = azar.normal(size=(6, 32)), torch.tensor(azar.normal(size=(7, 32)) * 9).float(), torch.tensor(azar.normal(size=7)).float()
    x = torch.from_numpy(normalizar(v)).float()
    torch.manual_seed(0)
    red = Cabeza(w0 / 3, b0 / 3, x, 16, 0.5).eval()
    assert torch.allclose(red(x) * 3, x @ w0.T + b0, atol=1e-4)
    with torch.no_grad():
        red.sube.weight.normal_(0, 0.5)
        red.w.add_(0.1)
    for fuerza, espera in ((1.0, red(x) * 3), (0.0, x @ w0.T + b0)):
        piezas = {k: q.numpy() for k, q in con_fuerza(red.piezas(3), w0, b0, fuerza).items()}
        monkeypatch.setattr(decidir, "cabeza_foto", lambda red="mediano": piezas | {"especies": np.arange(7) * 5, "w_ave": np.ones(32), "b_ave": 0.0})
        s = decidir.puntaje_foto(v, v)
        assert s.shape == (6, decidir.S) and np.allclose(s[:, ::5][:, :7], espera.detach().numpy(), atol=1e-3)
        assert (s[:, 1] < s[:, 0:35:5].min(1)).all()                  # la que la cabeza no conoce queda debajo de todas
    otra = decidir.puntaje_foto(v[::-1], v)                           # el recorte pesa el doble que la foto entera
    assert np.allclose(otra[:, :35:5], (s[::-1] / 3 + 2 * s / 3)[:, :35:5], atol=1e-3)
    assert np.allclose(decidir.senales_foto(v, v, s)["ave"], x.numpy().sum(1), atol=1e-4)
    junto = decidir.con_el_grande(s, otra, {"peso_grande": 0.75})
    assert np.allclose(junto, 0.25 * s + 0.75 * otra, atol=1e-4)


def test_descontar_la_cantidad_de_fotos_ayuda_a_las_que_tienen_pocas():
    """30 especies con 60 fotos y 30 con 3. Sin el descuento, ante la duda contesta una de las primeras."""
    torch = pytest.importorskip("torch")
    from types import SimpleNamespace
    from decidir import puntuar
    from entrenar_ojo import Jurado, con_fuerza, entrenar, formula, parecido, resumir
    azar = torch.Generator().manual_seed(0)
    al = lambda *t: torch.randn(*t, generator=azar)
    centro, y, ya = 0.8 * al(60, 24), torch.arange(60).repeat_interleave(torch.tensor([60] * 30 + [3] * 30)), torch.arange(60).repeat_interleave(40)
    x, xa, hay = centro[y] + al(len(y), 24), centro[ya] + al(len(ya), 24), np.bincount(y)
    w0, b0 = formula(resumir(x, y, torch.arange(60) // 4), 0.3, 1.0)
    pocas, sale = (ya >= 30).numpy(), []
    for reparto in (0.0, 1.0):
        torch.manual_seed(0)
        args = SimpleNamespace(vueltas=4, lote=90, adapta=16, seco=0.0, paso=1e-3, paso_propio=0.02, freno=0.0, reparto=reparto, suave=0.2, nitidez=12.0, fuerzas=(1.0,))
        c, fuerza, m, historia = entrenar(x, y, hay, w0, b0, 1.0, Jurado(xa, xa, ya), "cpu", args, parecido(w0))
        assert fuerza == 1.0 and 1 <= len(historia) <= 4
        bien = puntuar(xa.numpy(), {k: v.numpy() for k, v in con_fuerza(c, w0, b0, fuerza).items()}).argmax(1) == ya.numpy()
        sale.append((bien[pocas].mean(), bien.mean()))
    (sin, sin_todas), (con, con_todas) = sale
    assert con > sin + 0.05 and con_todas > sin_todas, sale
