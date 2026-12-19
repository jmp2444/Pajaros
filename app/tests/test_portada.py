from fichas import Foto
from portada import PORTADA, SILUETAS, encabezado


def _fotos(tmp_path, claves):
    return {c: Foto(tmp_path / f"{i}.jpg", "A", "cc-by", "u") for i, c in enumerate(claves)}


def test_con_todas_las_fotos(tmp_path):
    h = encabezado(_fotos(tmp_path, PORTADA))
    assert "¿Quién canta?" in h and h.count("<img") == len(PORTADA)
    assert "créditos en la pestaña Hackatón" in h


def test_usa_solo_las_que_hay(tmp_path):
    assert encabezado(_fotos(tmp_path, PORTADA[:2])).count("<img") == 2


def test_sin_fotos_sigue_siendo_un_encabezado():
    h = encabezado({})
    assert "<img" not in h and "¿Quién canta?" in h and "créditos" not in h


def test_siluetas_son_un_svg_valido():
    assert SILUETAS.startswith("data:image/svg+xml") and "%3Csvg" in SILUETAS
