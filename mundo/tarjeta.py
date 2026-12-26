"""Entrenar en la tarjeta grafica integrada, con PyTorch sobre DirectML (entorno .venv-dml). Con .venv usa la CPU.

DirectML no tiene todas las operaciones y manda las que faltan a la CPU, que es lentisimo. Por eso los pasos de
entrenamiento estan escritos aqui con sumas y productos sencillos.
"""
import time

import torch

from comun import memoria_libre

# La tarjeta aparta la memoria en potencias de dos y no devuelve nada hasta terminar cada cuenta. Por eso un paso se hace de a
# pocas filas y se suman: 188 filas de 11.131 puntajes caben justas en 8 MB. Con el paso entero se iban 4 GB; asi, la mitad.
FILAS = 188


def esperar(perdida, minimo=1300, paciencia=180):
    """Espera a que la tarjeta termine el paso y devuelve la perdida. Sin esta espera la tarjeta va acumulando trabajo y
    memoria: un entrenamiento de 1,7 GB llego a pedir 7. Si aun asi el computador se queda corto por mas de tres minutos,
    se detiene: el equipo es compartido."""
    e = perdida.item()
    limite = time.time() + paciencia
    while memoria_libre() < minimo:
        if time.time() > limite:
            raise SystemExit(f"Quedan {memoria_libre():.0f} MB libres: me detengo para no trabar el computador.")
        time.sleep(5)
    return e


def tarjeta(cpu=False):
    if not cpu:
        try:
            import torch_directml
            return torch_directml.device()
        except ImportError:
            pass
    return torch.device("cpu")


class Adam:
    """AdamW. grupos: [{"params": [...], "paso": 0.001, "freno": 0.01}]"""

    def __init__(self, grupos):
        self.grupos, self.n = [(g["paso"], g.get("freno", 0.0), [(p, torch.zeros_like(p), torch.zeros_like(p)) for p in g["params"]]) for g in grupos], 0

    @torch.no_grad()
    def dar(self, ritmo=1.0):
        self.n += 1
        for paso, freno, partes in self.grupos:
            paso = paso * ritmo
            for p, media, fuerza in partes:
                if p.grad is None:
                    continue
                media.mul_(0.9).add_(p.grad, alpha=0.1)
                fuerza.mul_(0.999).addcmul_(p.grad, p.grad, value=0.001)
                p.mul_(1 - paso * freno).addcdiv_(media, (fuerza / (1 - 0.999 ** self.n)).sqrt() + 1e-8, value=-paso / (1 - 0.9 ** self.n))
                p.grad = None
