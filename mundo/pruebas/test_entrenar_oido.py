"""Piezas del entrenamiento de la cabeza de sonido que no necesitan los datos grandes."""
import numpy as np
import pytest

torch = pytest.importorskip("torch")
from entrenar_oido import a_byte, de_byte, fecha_util, para_validar  # noqa: E402


def test_el_lugar_en_un_byte_no_pierde_nada_que_importe():
    g = np.array([[np.nan, 0.0, 1e-7, 1e-6, 1e-4, 0.01, 0.3, 1.0]])
    lg, nada = de_byte(a_byte(g))
    assert nada.tolist() == [[True] + [False] * 7]
    assert np.allclose(lg[0, 1:].numpy(), np.log(np.maximum(g[0, 1:], 1e-6)), atol=0.03)


def test_fechas_incompletas_no_tumban_el_lugar():
    assert fecha_util("2026-05-03") == "2026-05-03"
    for f in ("2026-00-00", "2026-05-00", "2026", ""):
        assert fecha_util(f) == "2026-06-15"


def test_validan_personas_completas_y_siempre_las_mismas():
    assert para_validar("Ana Ruiz") == para_validar("ana  ruiz")
    parte = np.mean([para_validar(f"persona {i}") for i in range(4000)])
    assert 0.22 < parte < 0.28
