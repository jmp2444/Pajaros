import pytest

from decision import Alerta, Resultado, alerta_para, decidir

P = [("Turdus fuscater", .82), ("Zonotrichia capensis", .09), ("sin_ave", .05), ("Mimus gilvus", .04)]


def test_ave_sobre_umbral():
    r = decidir(P, 0.40)
    assert r.estado == "ave" and r.top3 == P[:3] and r.principal == ("Turdus fuscater", .82)


def test_umbral_exacto_es_ave():
    assert decidir([("A", .40), ("B", .35), ("C", .25)], 0.40).estado == "ave"


def test_bajo_umbral():
    assert decidir([("A", .39), ("B", .35), ("C", .26)], 0.40).estado == "no_la_conozco"


def test_sin_ave_va_antes_que_el_umbral():
    assert decidir([("sin_ave", .30), ("A", .25), ("B", .25), ("C", .20)], 0.40).estado == "sin_ave"


def test_foto_no_usa_sin_ave():
    assert decidir([("sin_ave", .9), ("A", .1)], 0.40, usa_sin_ave=False).estado == "ave"


def test_prediccion_vacia():
    with pytest.raises(ValueError):
        decidir([], 0.40)


def test_alerta():
    r = decidir([("Rallus semiplumbeus", .70), ("A", .2), ("B", .1)], .40)
    assert alerta_para(r, "VU", False, .60) == Alerta("Rallus semiplumbeus", "VU", False)
    assert alerta_para(r, "LC", False, .60) is None
    assert alerta_para(r, None, False, .60) is None


def test_sin_alerta_bajo_umbral_de_alerta_o_si_no_la_conoce():
    r = decidir([("Rallus semiplumbeus", .55), ("A", .3), ("B", .15)], .40)
    assert alerta_para(r, "VU", True, .60) is None
    r2 = decidir([("Rallus semiplumbeus", .35), ("A", .33), ("B", .32)], .40)
    assert alerta_para(r2, "VU", True, .30) is None
