from config import leer_config


def test_por_defecto_si_no_hay_archivo(tmp_path):
    c = leer_config(tmp_path / "no.json")
    assert c["umbral_sonido"] == 0.40 and c["umbral_alerta"] == 0.60
    assert c["provisional"] == {"umbral_sonido", "umbral_foto", "umbral_alerta"}


def test_valor_del_archivo_deja_de_ser_provisional(tmp_path):
    (tmp_path / "c.json").write_text('{"umbral_sonido": 0.55, "provisional": []}')
    c = leer_config(tmp_path / "c.json")
    assert c["umbral_sonido"] == 0.55 and "umbral_sonido" not in c["provisional"]
    assert c["umbral_alerta"] == 0.60 and "umbral_alerta" in c["provisional"]


def test_archivo_roto_da_por_defecto(tmp_path):
    (tmp_path / "c.json").write_text("{")
    assert leer_config(tmp_path / "c.json")["umbral_foto"] == 0.40
