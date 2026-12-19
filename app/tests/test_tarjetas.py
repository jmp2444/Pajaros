from decision import Alerta, decidir
from fichas import Dato, Ficha, Foto, armar_ficha
from modelos import Modelo
from tarjetas import aviso_modelo, pie, porcentaje, tarjeta, tarjeta_error, tarjeta_vacia

P = [("Turdus fuscater", .82), ("Zonotrichia capensis", .09), ("sin_ave", .05), ("Mimus gilvus", .04)]
REAL_SONIDO = Modelo("sonido", True, "efficientnet_b0 · 24 salidas", lambda r: [])
REAL_FOTO = Modelo("foto", True, "resnet50", lambda r: [])
PRUEBA_SONIDO = Modelo("sonido", False, "MODELO DE PRUEBA: no está modelo.pt", lambda r: [])
PRUEBA_FOTO = Modelo("foto", False, "MODELO DE PRUEBA: aún no hay imagen/predecir.py", lambda r: [])


def ficha_de(c):
    return armar_ficha(c, {}, {})


def test_porcentaje():
    assert porcentaje(.823) == "82 %" and porcentaje(.004) == "<1 %" and porcentaje(1.0) == "100 %"


def test_tarjeta_ave():
    h = tarjeta(decidir(P, .4), ficha_de, None, REAL_SONIDO)
    assert "Mirla patinaranja" in h and "<i>Turdus fuscater</i>" in h and "82 %" in h
    assert "MODELO DE PRUEBA" not in h


def test_modelo_de_prueba_se_ve():
    assert "MODELO DE PRUEBA" in tarjeta(decidir(P, .4), ficha_de, None, PRUEBA_SONIDO)


def test_no_la_conozco():
    r = decidir([("Turdus fuscater", .3), ("Mimus gilvus", .3), ("Zenaida auriculata", .2)], .4)
    h = tarjeta(r, ficha_de, None, REAL_SONIDO)
    assert "No la conozco" in h and "Acércate, graba 10 s más o sube una foto" in h and "se parece a" in h
    assert "Prueba con otra foto más de cerca o graba su canto" in tarjeta(r, ficha_de, None, REAL_FOTO)


def test_sin_ave():
    r = decidir([("sin_ave", .8), ("Turdus fuscater", .1), ("Mimus gilvus", .1)], .4)
    assert "No oigo ningún ave" in tarjeta(r, ficha_de, None, REAL_SONIDO)


def test_alerta():
    r = decidir([("Rallus semiplumbeus", .7), ("A", .2), ("B", .1)], .4)
    h = tarjeta(r, ficha_de, Alerta("Rallus semiplumbeus", "VU", True), REAL_SONIDO)
    for texto in ["Posible Tingua bogotana, especie vulnerable (VU) según la UICN", "por confirmar",
                  "Confírmala con una foto antes de reportarla.", "La app no envía nada ni guarda ubicaciones.",
                  "tel:3187125560", "tel:3188277733", "tel:6013778854",
                  "mailto:fauna@ambientebogota.gov.co", "Línea 123"]:
        assert texto in h


def test_escapa_html():
    f = lambda c: Ficha(c, "<script>x</script>", (), None, False, "por verificar", None)
    h = tarjeta(decidir(P, .4), f, None, REAL_SONIDO)
    assert "<script>" not in h and "&lt;script&gt;" in h


def test_dato_enlazado_y_credito_de_foto(tmp_path):
    foto = Foto(tmp_path / "f.jpg", "(c) Ana, some rights reserved (CC BY)", "cc-by", "https://inat/1")
    f = lambda c: Ficha(c, "Mirla", (Dato("Canta", ("https://ebird.org/a",)),), None, False, "por verificar", foto)
    h = tarjeta(decidir(P, .4), f, None, REAL_SONIDO)
    assert 'href="https://ebird.org/a"' in h and "Foto: Ana · CC BY" in h


def test_sin_foto_muestra_recuadro():
    assert 'class="sin-foto"' in tarjeta(decidir(P, .4), ficha_de, None, REAL_SONIDO)


def test_vacia_error_y_pie():
    assert "Sube un audio o elige un ejemplo." in tarjeta_vacia("sonido")
    assert "Sube una foto o tómala con la cámara." in tarjeta_vacia("foto")
    assert "No pude leer" in tarjeta_error("No pude leer este archivo.")
    p = pie([REAL_SONIDO, PRUEBA_FOTO])
    assert "Modelo entrenado hoy por el equipo con pesos propios." in p and "MODELO DE PRUEBA" in p
    assert aviso_modelo(REAL_SONIDO) == ""
