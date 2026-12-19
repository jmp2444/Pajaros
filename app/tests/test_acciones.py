import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest
import soundfile as sf

from acciones import analizar_foto, analizar_sonido, etiqueta, leer_ejemplos


def test_sin_archivo(estado):
    html, img = analizar_sonido(estado, None)
    assert "Sube un audio o elige un ejemplo." in html and img is None


def test_sonido_real(estado, wav):
    html, img = analizar_sonido(estado, str(wav))
    assert "No pude leer" not in html and img.ndim == 3


def test_no_es_audio(estado, tmp_path):
    (tmp_path / "x.wav").write_text("hola")
    html, img = analizar_sonido(estado, str(tmp_path / "x.wav"))
    assert "No pude leer este archivo. Prueba con un .wav, .mp3 o .m4a." in html


def test_mudo_y_corto(estado, tmp_path):
    sf.write(tmp_path / "m.wav", np.zeros(16000, dtype="float32"), 32000)
    assert "No pude leer" not in analizar_sonido(estado, str(tmp_path / "m.wav"))[0]


def test_grabacion_larga(estado, tmp_path):
    t = np.arange(32000 * 180) / 32000
    sf.write(tmp_path / "l.wav", (0.1 * np.sin(2 * np.pi * 3000 * t)).astype("float32"), 32000)
    inicio = time.time()
    analizar_sonido(estado, str(tmp_path / "l.wav"))
    assert time.time() - inicio < 15


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="sin ffmpeg")
def test_m4a(estado, wav, tmp_path):
    m4a = tmp_path / "nota.m4a"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(wav), str(m4a)], check=True)
    assert "No pude leer" not in analizar_sonido(estado, str(m4a))[0]


def test_foto_no_imagen(estado, tmp_path):
    (tmp_path / "x.jpg").write_text("hola")
    assert "No pude leer este archivo. Prueba con una foto .jpg o .png." in analizar_foto(estado, str(tmp_path / "x.jpg"))


def test_dos_a_la_vez(estado, wav):
    with ThreadPoolExecutor(2) as ex:
        res = list(ex.map(lambda _: analizar_sonido(estado, str(wav))[0], range(2)))
    assert all("No pude leer" not in h for h in res)


def test_foto_de_prueba_se_avisa(estado, jpg):
    assert "MODELO DE PRUEBA" in analizar_foto(estado, str(jpg))      # aún no hay imagen/predecir.py


def test_ejemplos(tmp_path):
    (tmp_path / "a.wav").write_bytes(b"x")
    (tmp_path / "ejemplos.csv").write_text("archivo,especie,autor,licencia,url,origen,caso\n"
        "a.wav,Turdus fuscater,Ana,cc-by,u,validación,ave\nb.wav,Mimus gilvus,Bo,cc0,u,calle,ave\n")
    ej = leer_ejemplos(tmp_path)
    assert len(ej) == 1 and etiqueta(ej[0]) == "Mirla patinaranja · validación"
