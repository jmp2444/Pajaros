"""La pagina mundial, sin navegador: que no se publique con las huellas viejas ni con un modelo a medias, y que el servidor local la
siga entregando mientras el motor completo piensa."""
import json
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from comun import RAIZ

pytest.importorskip("onnx")
sys.path.insert(0, str(RAIZ / "web"))
import construir_mundo as armar  # noqa: E402

PUB = armar.PUB
if not (PUB / "especies.json").exists():
    pytest.skip("la pagina no esta armada: falta correr web/construir_mundo.py", allow_module_level=True)


def leer(nombre):
    return json.loads((PUB / nombre).read_text(encoding="utf-8"))


def test_las_huellas_estan_al_dia():
    """Si esto se descuida, quien ya tenia la pagina guardada sigue viendo la vieja para siempre."""
    viejos = [n for n, b in armar.sellos().items() if (PUB / n).read_bytes() != b]
    assert not viejos, f"cambio algo de la pagina y estos quedaron con la huella vieja: {viejos}. Corre: python web/construir_mundo.py --huella"


def test_la_pagina_guarda_todo_lo_que_usa():
    """Lo que falte en PAGINA, de servicio.js, no abre sin senal. Y si ahi hay algo que no existe, no se guarda nada."""
    pagina, quiza = armar.de_la_pagina()
    assert not [n for n in pagina if not (PUB / n).exists()]
    aparte = {"index.html", "servicio.js", "otras_completo.json"}       # el ultimo solo lo usa el motor completo
    hay = {str(p.relative_to(PUB)).replace("\\", "/") for x in ("*.js", "*.css", "*.json", "ort/*.mjs", "ort/*.json") for p in PUB.glob(x)}
    assert not hay - aparte - {*pagina, *quiza}


def test_publicar_no_dana_la_de_bogota():
    """Las dos paginas se publican juntas y Cloudflare deja de servir lo que falte en web/publico. Los modelos de la de Bogota no van
    en git: un computador puede tener los del mundo y no esos."""
    bogota = [PUB.parent / n for n in ("_redirects", "hackathon/index.html", "modelo.onnx", "fotos.onnx", "ort/ort.wasm.min.js", "ort/ort-wasm-simd-threaded.mjs", "ort/ort-wasm-simd-threaded.wasm")]
    faltan = [p.relative_to(PUB.parent).as_posix() for p in bogota if not p.exists()]
    assert not faltan, f"no publiques todavia, a la pagina de Bogota le falta {faltan}. Los arma web/construir.py: los pasos estan en README.md"
    pesados = [p.name for p in PUB.parent.rglob("*") if p.is_file() and p.stat().st_size > 25 * 2**20]
    assert not pesados, f"Cloudflare no recibe archivos de mas de 25 MB: {pesados}"


@pytest.mark.parametrize("cual, bloque", [("oido", "sonido"), ("ojo", "foto")])
def test_cada_modelo_lleva_sus_propios_numeros(cual, bloque):
    """La pagina usa el modelo que la persona ya tenia hasta que baje el nuevo: por eso cada uno lleva adentro su calibracion."""
    if not (PUB / f"{cual}.json").exists():
        pytest.skip(f"{cual}.json todavia no esta")
    d, remedio = leer(f"{cual}.json"), "Corre completo: python web/construir_mundo.py"
    assert "cuenta" in d and "control" in d, f"{cual}.json es nuevo y le falta lo suyo. {remedio}"
    assert d["cuenta"] == leer("calibracion.json")[bloque] and d["cuenta"].get("cabeza") == d.get("cabeza"), f"la calibracion es de otro modelo. {remedio}"
    assert len(d["control"]["salidas"]) == len(d["control"]["logits"]) > 0


def test_mientras_el_motor_piensa_la_pagina_sigue_abriendo(monkeypatch):
    pytest.importorskip("fastapi"), pytest.importorskip("httpx")
    from fastapi.testclient import TestClient

    import servidor
    pensando, siga = threading.Event(), threading.Event()

    class Lento:
        def responder(self, *_):
            pensando.set()
            assert siga.wait(10), "el servidor se quedo quieto hasta que el motor termino"
            return {"estado": "vacio"}

    monkeypatch.setattr(servidor, "motor", lambda cual: Lento())
    with TestClient(servidor.app) as pagina, ThreadPoolExecutor(1) as aparte:
        r = aparte.submit(pagina.post, "/mundo/api/sonido", files={"archivo": ("a.bin", b"algo")})
        assert pensando.wait(10)
        assert pagina.get("/mundo/servicio.js").status_code == 200
        siga.set()
        assert r.result(10).json() == {"estado": "vacio"}
