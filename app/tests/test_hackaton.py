from conftest import APP
from especies import AVES, nombre_comun
from hackaton import cuadricula_aves, leer_hackaton
from tarjetas import PREFIJO_ARCHIVOS


def test_sin_archivo(tmp_path):
    assert "Pendiente: aquí va cómo se hizo el proyecto." in leer_hackaton(tmp_path / "no.md")


def test_seccion_sin_rellenar(tmp_path):
    (tmp_path / "h.md").write_text("## Los datos\n> Ayuda: cuántos cantos\n")
    t = leer_hackaton(tmp_path / "h.md")
    assert "## Los datos" in t and "Pendiente" in t and "Ayuda" not in t


def test_seccion_rellenada(tmp_path):
    (tmp_path / "h.md").write_text("## Los datos\n> Ayuda: cuántos cantos\n1.752 cantos\n")
    t = leer_hackaton(tmp_path / "h.md")
    assert "1.752 cantos" in t and "Ayuda" not in t and "Pendiente" not in t


def test_imagen_relativa(tmp_path):
    (tmp_path / "h.md").write_text("## A\n![red](hackaton/red.png)\n")
    assert PREFIJO_ARCHIVOS in leer_hackaton(tmp_path / "h.md")


def test_imagen_remota_no_se_toca(tmp_path):
    (tmp_path / "h.md").write_text("## A\n![x](https://ejemplo.org/x.png)\n")
    assert "https://ejemplo.org/x.png" in leer_hackaton(tmp_path / "h.md") and PREFIJO_ARCHIVOS not in leer_hackaton(tmp_path / "h.md")


def test_plantilla_tiene_siete_secciones():
    lineas = (APP / "hackaton.md").read_text(encoding="utf-8").splitlines()
    assert sum(1 for l in lineas if l.startswith("## ")) == 7


def test_plantilla_sin_rellenar_se_ve_pendiente():
    t = leer_hackaton(APP / "hackaton.md")
    assert t.count("Pendiente") == 7 and "Ayuda" not in t


def test_cuadricula():
    h = cuadricula_aves({})
    assert all(z in h for z in ["Calle", "Barrio y cerros", "Sabana", "Con historia"])
    assert all(nombre_comun(a) in h for a in AVES)


def test_creditos_de_las_fotos(tmp_path):
    from fichas import Foto
    f = Foto(tmp_path / "a.jpg", "(c) Ana, some rights reserved (CC BY)", "cc-by", "https://inat/1")
    h = cuadricula_aves({"Turdus fuscater": f})
    assert "Créditos de las fotos" in h and "Ana" in h and "CC BY" in h and 'href="https://inat/1"' in h
    assert "some rights reserved" not in h
