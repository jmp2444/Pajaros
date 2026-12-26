"""La cuenta final: juntar ventanas, lugar, seguridad y umbrales."""
import numpy as np

from comun import aves
from decidir import S, con_lugar, decidir, es_ave, juntar, log_softmax, que_tan_comun, seguridad

C = {"lugar_peso": 1.0, "lugar_piso": 1e-3, "lugar_desconocida": 0.01, "umbral_ave": 0.6, "umbral_quiza": 0.3,
     "umbral_no_ave": 0.5, "ave_base": 0.0, "ave_pesos": {"ave": 1.0, "otro": -1.0}}


def test_seguridad_suma_uno_y_la_temperatura_no_cambia_el_orden():
    x = np.random.default_rng(0).normal(0, 40, (4, S))
    p, q = seguridad(x), seguridad(x, 3.0)
    assert np.allclose(p.sum(1), 1) and np.allclose(q.sum(1), 1)
    assert (p.argmax(1) == q.argmax(1)).all() and (q.max(1) <= p.max(1) + 1e-12).all()


def test_juntar_manda_el_mejor_momento():
    s = np.full((6, S), -10.0)
    s[3, 7] = 8.0                                     # canta en una sola de las seis ventanas
    r = juntar(s)
    assert r.argmax() == 7 and 8 - np.log(6) - 1e-6 <= r[7] <= 8
    assert np.allclose(juntar(s[:1], 0.5), s[0])      # una sola ventana queda igual
    assert juntar(s, 0.5)[7] < r[7] < juntar(s, 5.0)[7] <= 8


def test_el_lugar_desempata_y_sin_dato_no_es_cero():
    s = np.full(S, -10.0)
    s[[5, 900]] = [3.0, 2.8]
    g = np.full(S, 0.001)
    g[[5, 900]] = [0.001, 0.9]
    assert con_lugar(s, None, C).argmax() == 5
    assert con_lugar(s, g, C).argmax() == 900
    g[5] = np.nan
    r = con_lugar(s, g, C)
    assert np.isfinite(r).all() and r[5] > s[5] + np.log(0.005)


def test_sin_lugar_cuenta_un_poco_que_tan_comun_es_el_ave():
    numero, l = {x["nombre_cientifico"]: i for i, x in enumerate(aves())}, que_tan_comun()
    comun, rara = numero["Turdus merula"], numero["Erythropitta meeki"]
    assert l.shape == (S,) and abs(l.mean()) < 1e-3 and np.isfinite(l).all() and l[comun] > 5 > 0 > l[rara]
    s, c = np.full((2, S), -10.0, np.float32), C | {"comun_peso": 0.2}
    s[:, comun], s[:, rara] = 3.0, 3.5
    assert (con_lugar(s, None, C).argmax(1) == rara).all() and (con_lugar(s, None, c).argmax(1) == comun).all()
    g = np.full((2, S), 0.5)                          # si se sabe el lugar, manda el lugar
    assert (con_lugar(s, g, c) == con_lugar(s, g, C)).all()
    assert np.allclose(con_lugar(s[:, :50], None, c, l[:50]), con_lugar(s, None, c)[:, :50])


def test_estados():
    p = np.full(S, 1e-6)
    for valor, estado in ((0.7, "ave"), (0.4, "quiza"), (0.1, "no_la_conozco")):
        p[7] = valor
        assert decidir(p, C)[0] == estado and decidir(p, C)[1][0] == 7
    assert decidir(p, C, ave=0.2)[0] == "no_es_ave"


def test_es_ave():
    assert es_ave({"ave": 5.0, "otro": -3.0}, C) > 0.99
    assert es_ave({"ave": -3.0, "otro": 5.0}, C) < 0.01


def test_log_softmax_no_se_desborda():
    assert np.isfinite(log_softmax(np.array([[1e4, -1e4, 0.0]]))[0, 0])
