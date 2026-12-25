"""Los archivos que manda la gente: danados, vacios, cortados o de otro tipo. Un archivo malo no es una falla nuestra."""
import io
import wave

import numpy as np
import pytest
from PIL import Image

from comun import SR, ArchivoMalo, abrir_audio
from ojo import abrir


def canto(ruta, segundos=3, sr=44100, canales=2):
    t = np.arange(int(segundos * sr)) / sr
    y = (np.sin(2 * np.pi * 3000 * t) * 12000).astype("<i2")
    with wave.open(str(ruta), "wb") as f:
        f.setnchannels(canales)
        f.setsampwidth(2)
        f.setframerate(sr)
        f.writeframes(np.repeat(y, canales).tobytes())
    return ruta


def imagen(modo="RGB", lado=(60, 40), formato="PNG", **mas):
    b = io.BytesIO()
    Image.new(modo, lado, 200 if modo in ("L", "I;16") else None).save(b, formato, **mas)
    return b.getvalue()


def test_audio_de_celular_queda_mono_a_32_khz(tmp_path):
    y = abrir_audio(canto(tmp_path / "a.wav"))
    assert y.dtype == np.float32 and abs(len(y) - 3 * SR) < 200
    assert abs(np.abs(np.fft.rfft(y[:SR])).argmax() - 3000) <= 1                  # el tono sigue en 3 kHz


def test_audio_cortado_a_la_mitad_sirve_hasta_donde_llega(tmp_path):
    a = canto(tmp_path / "a.wav").read_bytes()
    (tmp_path / "b.wav").write_bytes(a[:len(a) // 2])
    assert SR < len(abrir_audio(tmp_path / "b.wav")) < 2 * SR


@pytest.mark.parametrize("cosa", [b"", b"esto no es un audio" * 100, b"RIFF\x00\x00\x00\x00WAVEfmt ", imagen()], ids=["vacio", "texto", "solo cabecera", "foto"])
def test_audio_malo_avisa(tmp_path, cosa):
    (tmp_path / "x").write_bytes(cosa)
    with pytest.raises(ArchivoMalo):
        abrir_audio(tmp_path / "x")


def test_audio_de_un_instante_avisa(tmp_path):
    with pytest.raises(ArchivoMalo):
        abrir_audio(canto(tmp_path / "a.wav", 0.2))


@pytest.mark.parametrize("cosa", [b"", b"%PDF-1.7 hola", imagen(formato="JPEG", lado=(800, 600))[:900]], ids=["vacia", "pdf", "cortada"])
def test_foto_mala_avisa(cosa):
    with pytest.raises(ArchivoMalo):
        abrir(cosa)


@pytest.mark.parametrize("modo", ["RGB", "RGBA", "L", "P", "LA", "1", "I;16"])
def test_foto_de_cualquier_modo_queda_en_color(modo):
    assert abrir(imagen(modo)).mode == "RGB"


def test_foto_girada_queda_derecha():
    e = Image.Exif()
    e[0x0112] = 6                                                               # el celular la guardo acostada
    assert abrir(imagen(formato="JPEG", exif=e)).size == (40, 60)
