"""Parametros de audio del proyecto. Es la unica fuente: todos importan de aqui.

Audio mono a 32.000 Hz, trozos de 5 s, mel de 128 bandas entre 150 y 15.000 Hz,
en dB (tope 80) y normalizado por trozo. Un trozo queda de 1 x 128 x 313.
"""
import librosa
import numpy as np
import torch
import torchaudio

SR = 32000
SEGUNDOS = 5
N = SR * SEGUNDOS


def cargar(ruta, max_s=60):
    """Audio mono a 32 kHz, con un maximo de segundos."""
    y, _ = librosa.load(ruta, sr=SR, mono=True, duration=max_s)
    return np.nan_to_num(y).astype(np.float32)


def cortar(y, maximo=None):
    """Trozos de 5 s en orden. Si hay tope, deja los de mas energia entre 1 y 10 kHz."""
    if len(y) < N:
        y = np.pad(y, (0, N - len(y)))
    partes = [y[i:i + N] for i in range(0, len(y) - N + 1, N)]
    resto = len(y) % N
    if resto >= 2 * SR:
        partes.append(y[-N:])
    if maximo and len(partes) > maximo:
        frec = np.fft.rfftfreq(N, 1 / SR)
        banda = (frec > 1000) & (frec < 10000)
        energia = [np.sum(np.abs(np.fft.rfft(p))[banda] ** 2) for p in partes]
        partes = [partes[i] for i in sorted(np.argsort(energia)[-maximo:])]
    return np.stack(partes)


class Mel(torch.nn.Module):
    """(lote, muestras) -> (lote, 1, 128, 313). Corre en CPU o en GPU."""

    def __init__(self):
        super().__init__()
        self.mel = torchaudio.transforms.MelSpectrogram(
            SR, n_fft=2048, hop_length=512, n_mels=128, f_min=150, f_max=15000)
        self.db = torchaudio.transforms.AmplitudeToDB("power", top_db=None)

    def forward(self, x):
        m = self.db(self.mel(x))
        m = torch.maximum(m, m.amax((1, 2), keepdim=True) - 80)
        m = (m - m.mean((1, 2), keepdim=True)) / (m.std((1, 2), keepdim=True) + 1e-4)
        return m.unsqueeze(1)
