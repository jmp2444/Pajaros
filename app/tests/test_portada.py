from fichas import Foto
from conftest import APP
from portada import PORTADA, SILUETAS, banda, encabezado


def _fotos(tmp_path, claves):
    return {c: Foto(tmp_path / f"{i}.jpg", "A", "cc-by", "u") for i, c in enumerate(claves)}


def test_con_todas_las_fotos(tmp_path):
    h = encabezado(_fotos(tmp_path, PORTADA), tmp_path)
    assert "¿Quién canta?" in h and h.count("<img") == len(PORTADA)
    assert "créditos en la pestaña Hackatón" in h


def test_usa_solo_las_que_hay(tmp_path):
    assert encabezado(_fotos(tmp_path, PORTADA[:2]), tmp_path).count("<img") == 2


def test_sin_fotos_sigue_siendo_un_encabezado(tmp_path):
    h = encabezado({}, tmp_path)
    assert "<img" not in h and "¿Quién canta?" in h and "créditos" not in h


def test_siluetas_son_un_svg_valido():
    assert SILUETAS.startswith("data:image/svg+xml") and "%3Csvg" in SILUETAS


def _fondos(tmp_path, *nombres):
    for n in nombres:
        (tmp_path / n).write_bytes(b"jpg")
    return tmp_path


def test_hero_con_imagen_de_fondo(tmp_path):
    h = encabezado({}, _fondos(tmp_path, "hero.jpg"))
    assert 'class="portada hero"' in h and "hero.jpg" in h and "¿Quién canta?" in h and "<img" in h


def test_el_hero_manda_sobre_la_tira_de_fotos(tmp_path):
    h = encabezado(_fotos(tmp_path, PORTADA), _fondos(tmp_path, "hero.jpg"))
    assert h.count("<img") == 1 and 'class="tira"' not in h


def test_banda_por_pestana(tmp_path):
    f = _fondos(tmp_path, "hero.jpg")
    b = banda("resultados", f)
    assert 'class="banda"' in b and "hero.jpg" in b
    assert banda("foto", f) == ""                                       # foto necesita colibri.jpg
    assert banda("sonido", f) == ""                                     # el encabezado ya es esa imagen


def test_banda_de_fotos_aportadas_dice_autor_por_confirmar(tmp_path):
    f = _fondos(tmp_path, "colibri.jpg", "jilguero.jpg")
    assert "autor por confirmar" in banda("foto", f) and "autor por confirmar" in banda("hackaton", f)


def test_banda_desconocida_o_sin_carpeta(tmp_path):
    assert banda("no_existe", tmp_path) == "" and banda("resultados", tmp_path / "no") == ""


def test_las_imagenes_del_repo_estan():
    for n in ("hero.jpg", "colibri.jpg", "jilguero.jpg"):
        assert (APP / "fondos" / n).is_file(), n
