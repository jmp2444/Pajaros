"""La imagen del sonido que ve el modelo: los mismos trozos de 5 s y el mismo mel que predecir()."""
import numpy as np
import torch
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

import config

config.preparar_rutas()
from audio import Mel, cargar, cortar  # noqa: E402

NOCHE = "#14110F"
_mel = None


def espectrograma(ruta: str, maximo: int = 6) -> np.ndarray:
    """Imagen RGB uint8 (alto, ancho, 3) con los trozos uno tras otro en el tiempo."""
    global _mel
    _mel = _mel or Mel()
    x = torch.from_numpy(cortar(cargar(ruta), maximo))
    x = x / x.abs().amax(1, keepdim=True).clamp_min(1e-6) * 0.9     # igual que predecir()
    with torch.no_grad():
        m = _mel(x)[:, 0]                                            # (trozos, 128, 313)
    imagen = torch.cat(list(m), dim=1).numpy()                       # (128, trozos * 313)
    ancho = m.shape[2]

    fig = Figure(figsize=(10, 2.6), dpi=100, facecolor=NOCHE)
    FigureCanvasAgg(fig)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.imshow(imagen, origin="lower", aspect="auto", cmap="magma", interpolation="nearest")
    for i in range(1, m.shape[0]):
        ax.axvline(i * ancho - 0.5, color="#F6F1E7", alpha=0.35, lw=0.8)
    for i in range(m.shape[0]):
        ax.text(i * ancho + ancho / 2, 4, f"trozo {i + 1}", color="#F6F1E7", alpha=0.7,
                ha="center", va="bottom", fontsize=8)
    ax.text(6, imagen.shape[0] - 5, "agudos", color="#F6F1E7", alpha=0.7, va="top", fontsize=8)
    ax.text(6, 14, "graves", color="#F6F1E7", alpha=0.7, va="bottom", fontsize=8)
    ax.axis("off")
    fig.canvas.draw()
    lienzo = np.asarray(fig.canvas.buffer_rgba())[..., :3].copy()
    return lienzo
