import json

from fichas import Dato, armar_ficha, leer_fichas, leer_fotos


def test_lista_y_objeto(tmp_path):
    (tmp_path / "a.json").write_text(json.dumps([{"nombre_cientifico": "Turdus fuscater", "nombre_comun": "Mirla"}]))
    (tmp_path / "b.json").write_text(json.dumps({"Turdus fuscater": {"nombre_comun": "Mirla"}}))
    assert leer_fichas(tmp_path / "a.json")["Turdus fuscater"]["nombre_comun"] == "Mirla"
    assert leer_fichas(tmp_path / "b.json")["Turdus fuscater"]["nombre_comun"] == "Mirla"


def test_json_roto_o_ausente(tmp_path):
    (tmp_path / "r.json").write_text("{")
    assert leer_fichas(tmp_path / "r.json") == {} and leer_fichas(tmp_path / "no.json") == {}


def test_datos_y_fuentes():
    f = {"Turdus fuscater": {
        "datos_curiosos": [{"texto": "Canta al amanecer", "fuente": "https://ebird.org/a"}, "Es común"],
        "fuentes": ["https://ebird.org/b"], "por_verificar": ["Dato secreto"]}}
    d = armar_ficha("Turdus fuscater", f, {}).datos
    assert d[0] == Dato("Canta al amanecer", ("https://ebird.org/a",))
    assert d[1] == Dato("Es común", ("https://ebird.org/b",))
    assert all("secreto" not in x.texto for x in d)


def test_dato_suelto_sin_fuentes_no_se_muestra():
    assert armar_ficha("Turdus fuscater", {"Turdus fuscater": {"datos_curiosos": ["x"]}}, {}).datos == ()


def test_amenaza():
    f = armar_ficha("Cistothorus apolinari", {"Cistothorus apolinari": {"categoria_uicn": "en"}}, {})
    assert (f.uicn, f.uicn_provisional) == ("EN", False)
    g = armar_ficha("Rallus semiplumbeus", {}, {})
    assert (g.uicn, g.uicn_provisional, g.colombia) == ("VU", True, "por verificar")
    assert armar_ficha("Turdus fuscater", {}, {}).comun == "Mirla patinaranja"


def test_fotos_csv(tmp_path):
    (tmp_path / "Turdus_fuscater.jpg").write_bytes(b"x")
    (tmp_path / "fotos.csv").write_text("especie,archivo,autor,licencia,url\n"
        "Turdus fuscater,Turdus_fuscater.jpg,Ana,cc-by,https://inat/1\n"
        "Mimus gilvus,Mimus_gilvus.jpg,Bo,cc0,https://inat/2\n")
    fotos = leer_fotos(tmp_path)
    assert list(fotos) == ["Turdus fuscater"] and fotos["Turdus fuscater"].autor == "Ana"
