"""Rutas y archivos de prueba compartidos."""
import sys
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from PIL import Image

APP = Path(__file__).resolve().parent.parent
RAIZ = APP.parent
for p in (str(APP), str(RAIZ / "src")):
    if p not in sys.path:
        sys.path.insert(0, p)


@pytest.fixture
def wav(tmp_path):
    """12 s de un trino sintético a 32 kHz."""
    sr = 32000
    t = np.arange(sr * 12) / sr
    y = 0.3 * np.sin(2 * np.pi * (2500 + 800 * np.sin(2 * np.pi * 6 * t)) * t)
    ruta = tmp_path / "trino.wav"
    sf.write(ruta, y.astype("float32"), sr)
    return ruta


@pytest.fixture
def jpg(tmp_path):
    ruta = tmp_path / "foto.jpg"
    Image.fromarray(np.random.default_rng(0).integers(0, 255, (64, 64, 3), dtype=np.uint8)).save(ruta)
    return ruta


@pytest.fixture(scope="session")
def estado():
    from acciones import Estado
    return Estado()
