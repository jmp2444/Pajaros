"""El servidor local: que entiende bien el lugar, que responde a archivos raros y que no se cae."""
import json
from datetime import date

import numpy as np
import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient

import servidor
from comun import BASE, ArchivoMalo
from motor import Motor

BOGOTA, MADRID = (4.71, -74.07), (40.4, -3.7)


class Falso:
    """Un motor de mentira: devuelve lo que recibio."""

    def responder(self, cosa, lugar=None, *mas):
        dato = cosa if isinstance(cosa, bytes) else cosa.read_bytes()
        if dato == b"malo":
            raise ArchivoMalo("no abre")
        if dato == b"falla":
            raise RuntimeError("se dano algo")
        return {"estado": "ave", "lugar": lugar, "mas": mas, "pesa": len(dato)}


@pytest.fixture
def pagina(monkeypatch):
    monkeypatch.setattr(servidor, "motor", lambda cual: Falso())
    return TestClient(servidor.app)


def pedir(pagina, dato=b"algo", cual="sonido", **datos):
    return pagina.post(f"/mundo/api/{cual}", files={"archivo": ("a.bin", dato)}, data=datos)


def test_sitio():
    assert servidor.sitio("4.71", "-74.07", "2026-05-01") == ([BOGOTA], "2026-05-01")
    assert servidor.sitio("4.71", "-74.07", "ayer") == ([BOGOTA], date.today().isoformat())
    assert servidor.sitio("4.71", "-74.07", "", json.dumps([BOGOTA, MADRID]))[0] == [BOGOTA, MADRID]
    for mal in (("", ""), ("nan", "3"), ("inf", "3"), ("91", "3"), ("3", "181"), (None, None)):
        assert servidor.sitio(*mal, "2026-05-01") is None
    for mal in ("no es json", "[]", "7", "[[1]]", "[[1, 2, 3]]", '[["a", 2]]', "[[4, 500]]", json.dumps([BOGOTA] * 51)):
        assert servidor.sitio("4.71", "-74.07", "2026-05-01", mal) is None


def test_responde(pagina):
    r = pedir(pagina, lat="4.71", lon="-74.07", fecha="2026-05-01", puntos=json.dumps([BOGOTA, MADRID]))
    assert r.status_code == 200 and r.json() == {"estado": "ave", "lugar": [[list(BOGOTA), list(MADRID)], "2026-05-01"], "mas": [], "pesa": 4}
    assert pedir(pagina).json()["lugar"] is None
    assert pedir(pagina, cual="foto", caja="0.1,0.2,0.5").json()["mas"] == [[0.1, 0.2, 0.5]]
    assert pedir(pagina, cual="foto", caja="cualquier cosa").json()["mas"] == [None]


def test_archivos_raros(pagina, monkeypatch):
    assert pedir(pagina, b"").status_code == 413
    assert pedir(pagina, b"malo").status_code == 415
    r = pedir(pagina, b"falla")
    assert r.status_code == 500 and "se dano algo" not in r.text      # la causa no sale a la pagina
    monkeypatch.setattr(servidor, "TOPE_BYTES", 10)
    assert pedir(pagina, b"x" * 11).status_code == 413 and pedir(pagina, b"x" * 10).status_code == 200


def test_la_pagina_puede_usar_varios_nucleos(pagina):
    r = pagina.get("/mundo/api/estado")
    assert r.headers["cross-origin-opener-policy"] == "same-origin" and r.headers["cross-origin-embedder-policy"] == "credentialless"


@pytest.mark.skipif(not (BASE / "geo" / "geomodel.onnx").exists(), reason="falta el modelo geografico")
def test_un_lugar_con_varios_puntos_vale_donde_sea_mas_probable():
    uno, otro, dos = (Motor().lugar((p, "2026-05-01")) for p in ([BOGOTA], [MADRID], [BOGOTA, MADRID]))
    assert np.array_equal(dos, np.fmax(uno, otro), equal_nan=True) and not np.array_equal(uno, dos) and not np.array_equal(otro, dos)
    assert Motor().lugar(None) is None
