import requests

from app import parsear
from estilo import CSS, tema
from interfaz import construir


def test_arranca_y_sirve(estado):
    demo = construir(estado)
    demo.launch(prevent_thread_lock=True, server_port=7899, theme=tema(), css=CSS, quiet=True)
    try:
        r = requests.get("http://127.0.0.1:7899/", timeout=10)
        assert r.status_code == 200
        assert "fonts.googleapis" not in r.text
        tema_css = requests.get("http://127.0.0.1:7899/theme.css", timeout=10)
        assert tema_css.status_code == 200
        assert "fonts.googleapis" not in tema_css.text and "fonts.gstatic" not in tema_css.text
    finally:
        demo.close()


def test_argumentos():
    a = parsear(["--red-local", "--puerto", "8000"])
    assert a.red_local and a.puerto == 8000 and not a.compartir
    assert parsear([]).puerto == 7860
