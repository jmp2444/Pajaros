from revisar import revisar


def test_revisar_repo_actual():
    filas = {p: e for p, e, _ in revisar()}
    assert filas["Modelo de sonido"] == "real"
    assert filas["Modelo de fotos"] in {"real", "prueba"}
    assert set(filas) >= {"Fichas", "Fotos", "Ejemplos", "Resultados", "Umbrales", "Hackatón"}
    assert set(filas.values()) <= {"real", "prueba", "listo", "falta", "provisional"}


def test_revisar_carpeta_vacia(tmp_path):
    filas = {p: e for p, e, _ in revisar(tmp_path)}
    assert filas["Resultados"] == "falta"
