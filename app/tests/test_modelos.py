from especies import AVES
from modelos import cargar_foto, cargar_sonido, prediccion_de_prueba


def test_prueba_determinista(wav):
    a = prediccion_de_prueba(str(wav), AVES)
    assert a == prediccion_de_prueba(str(wav), AVES)
    assert abs(sum(p for _, p in a) - 1) < 1e-6 and {e for e, _ in a} == set(AVES)
    assert [p for _, p in a] == sorted((p for _, p in a), reverse=True)


def test_sonido_real(wav):
    m = cargar_sonido()
    assert m.real and m.tipo == "sonido" and "efficientnet_b0" in m.detalle.lower()
    pred = m.predecir(str(wav))
    assert len(pred) == 24 and abs(sum(p for _, p in pred) - 1) < 1e-4


def test_sonido_sin_pesos(tmp_path, wav):
    m = cargar_sonido(tmp_path / "no.pt")
    assert not m.real and "MODELO DE PRUEBA" in m.detalle and len(m.predecir(str(wav))) == 24


def test_foto_sin_modelo(tmp_path, jpg):
    m = cargar_foto(tmp_path)
    assert not m.real and len(m.predecir(str(jpg))) == 23


def test_foto_con_predecir_propio(tmp_path):
    (tmp_path / "predecir.py").write_text(
        "def predecir(ruta):\n    return [('Turdus fuscater', .9), ('Mimus gilvus', .1)]\n")
    m = cargar_foto(tmp_path)
    assert m.real and m.predecir("x.jpg")[0][0] == "Turdus fuscater"


def test_foto_que_falla_al_importar(tmp_path):
    (tmp_path / "predecir.py").write_text("import paquete_que_no_existe\n")
    m = cargar_foto(tmp_path)
    assert not m.real and "MODELO DE PRUEBA" in m.detalle
