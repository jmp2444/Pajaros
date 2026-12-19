import json

import pytest

from resultados import cargar_resultados, figuras, html_resultados

CABECERA = "epoca,loss_entrena,loss_valida,top1,top3,f1,segundos\n"
R1_JSON = {
    "modelo": "R1-ajuste-ruido", "tipo": "sonido", "descripcion": "EfficientNet-B0, ajuste fino con ruido de ciudad",
    "pruebas": {
        "validacion": {"top1": 0.783, "top3": 0.902, "f1_macro": 0.745, "ic95_top1": [0.730, 0.836], "n": 244},
        "examen": {"top1": None, "top3": None, "f1_macro": None, "ic95_top1": None, "n": None},
        "calle": {"top1": None, "top3": None, "f1_macro": None, "ic95_top1": None, "n": None}},
    "no_la_conozco": {"umbral": None, "rechaza_desconocidas": None, "n": None},
    "figuras": ["runs/R1-ajuste-ruido/curvas.png"],
}
FOTO_JSON = {"modelo": "ResNet50", "tipo": "foto", "descripcion": "ResNet50 congelada",
             "pruebas": {"validacion": {"top1": 0.9, "top3": 0.97, "f1_macro": 0.88, "ic95_top1": [0.85, 0.94], "n": 120}}}


@pytest.fixture
def raiz(tmp_path):
    (tmp_path / "resultados").mkdir()
    (tmp_path / "imagen").mkdir()
    (tmp_path / "resultados/R1-ajuste-ruido.json").write_text(json.dumps(R1_JSON))
    (tmp_path / "imagen/resultados.json").write_text(json.dumps(FOTO_JSON))
    for nombre, f1 in (("R1-ajuste-ruido", [.5, .7, .74]), ("R2-desde-cero", [.50, .74, .73])):
        d = tmp_path / "runs" / nombre
        d.mkdir(parents=True)
        (d / "metricas.csv").write_text(CABECERA + "".join(
            f"{i},1.0,1.0,{f + .05:.3f},{f + .1:.3f},{f},10\n" for i, f in enumerate(f1, 1)))
    return tmp_path


def test_json_con_nulls(raiz):
    r1 = next(r for r in cargar_resultados(raiz) if r.modelo == "R1-ajuste-ruido")
    assert r1.origen == "json" and r1.pruebas["examen"].top1 is None and r1.pruebas["validacion"].n == 244


def test_run_sin_json_usa_mejor_f1(raiz):
    r2 = next(r for r in cargar_resultados(raiz) if r.modelo == "R2-desde-cero")
    assert r2.origen == "metricas.csv" and r2.pruebas["validacion"].f1_macro == .74


def test_sin_duplicados(raiz):
    assert [r.modelo for r in cargar_resultados(raiz)].count("R1-ajuste-ruido") == 1


def test_html(raiz):
    h = html_resultados(cargar_resultados(raiz), "R1-ajuste-ruido")
    for texto in ["78 %", "73–84 %", "n = 244", "pendiente", "validación, incluye ruido de ciudad", "Modelo de fotos"]:
        assert texto in h


def test_json_roto_se_ignora(raiz):
    (raiz / "resultados/roto.json").write_text("{")
    assert len(cargar_resultados(raiz)) == 3


def test_figuras(raiz):
    (raiz / "runs/R1-ajuste-ruido/curvas.png").write_bytes(b"png")
    assert any("curvas.png" in pie for _, pie in figuras(raiz))


def test_portada_nunca_sale_de_metricas_csv(raiz):
    h = html_resultados(cargar_resultados(raiz), "R2-desde-cero")   # R2 solo tiene metricas.csv
    portada = h.split('class="portada"')[1].split('class="corridas"')[0]
    assert "pendiente" in portada and "74 %" not in portada


def test_sin_nada_no_falla(tmp_path):
    h = html_resultados(cargar_resultados(tmp_path), "R1-ajuste-ruido")
    assert "pendiente" in h and figuras(tmp_path) == []
