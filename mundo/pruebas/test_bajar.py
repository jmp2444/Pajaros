"""El freno de las descargas: respetar los topes de iNaturalist y parar cuando rechaza."""
import os
import time

import pytest

import bajar_sonidos
from bajar_sonidos import Cuota, bajar


@pytest.fixture
def servidor(monkeypatch):
    """Cuenta los pedidos y contesta lo que se le diga."""
    class Servidor:
        pedidos, codigo, headers = 0, 200, {}

        def __call__(self, url, **_):
            self.pedidos += 1
            self.status_code = self.codigo
            return self

        __enter__ = lambda self: self
        __exit__ = lambda self, *_: None
        raise_for_status = lambda self: None
        iter_content = lambda self, _: [b"x" * 1000]
    s = Servidor()
    monkeypatch.setattr(bajar_sonidos.requests, "get", s)
    monkeypatch.setattr(bajar_sonidos.time, "sleep", lambda _: None)
    return s


def fila(n, fuente="inaturalist"):
    return {"id": f"IN{n}", "fuente": fuente, "url": f"https://ejemplo/{n}.mp3"}


def test_para_al_quinto_rechazo(tmp_path, servidor):
    servidor.codigo = 403
    c = Cuota(tmp_path)
    estados = [bajar(fila(n), tmp_path, c)[0] for n in range(20)]
    assert servidor.pedidos == 5 and estados[5:] == ["queda para otro dia"] * 15
    bajar(fila(99, "xeno-canto") | {"id": "XC99"}, tmp_path, c)
    assert servidor.pedidos == 6                                      # la otra fuente sigue


def test_cuenta_lo_de_las_ultimas_24_horas(tmp_path, servidor):
    for n, horas in ((1, 1), (2, 30)):
        (tmp_path / f"IN{n}.mp3").write_bytes(b"x" * 600)
        os.utime(tmp_path / f"IN{n}.mp3", (time.time() - horas * 3600,) * 2)
    c = Cuota(tmp_path, por_dia=1500)                                 # quedan 900: la de hace 30 horas ya no cuenta
    assert c.queda == 900 and bajar(fila(3), tmp_path, c) == ("ok", 1000)
    assert c.cerrada() and bajar(fila(4), tmp_path, c)[0] == "queda para otro dia" and servidor.pedidos == 1
