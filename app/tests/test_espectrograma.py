import numpy as np
import pytest
import soundfile as sf

from espectrograma import espectrograma


def test_imagen_rgb(wav):
    img = espectrograma(str(wav))
    assert img.dtype == np.uint8 and img.ndim == 3 and img.shape[2] == 3 and img.shape[1] > img.shape[0]


def test_audio_corto_no_falla(tmp_path):
    sf.write(tmp_path / "c.wav", np.zeros(16000, dtype="float32"), 32000)
    assert espectrograma(str(tmp_path / "c.wav")).ndim == 3


def test_archivo_que_no_es_audio(tmp_path):
    (tmp_path / "x.wav").write_text("hola")
    with pytest.raises(Exception):
        espectrograma(str(tmp_path / "x.wav"))
