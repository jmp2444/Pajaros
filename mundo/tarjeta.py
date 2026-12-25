"""Entrenar en la tarjeta grafica integrada, con PyTorch sobre DirectML (entorno .venv-dml). Con .venv usa la CPU.

DirectML no tiene todas las operaciones y manda las que faltan a la CPU, que es lentisimo. Por eso los pasos de
entrenamiento estan escritos aqui con sumas y productos sencillos.
"""
import ctypes
import sys
import time

import torch


class _Memoria(ctypes.Structure):
    _fields_ = [("largo", ctypes.c_ulong), ("uso", ctypes.c_ulong)] + [(k, ctypes.c_ulonglong) for k in (
        "total", "libre", "total_pagina", "libre_pagina", "total_virtual", "libre_virtual", "extra")]


def memoria_libre():
    """MB de memoria sin usar en el computador."""
    if sys.platform != "win32":
        return 1e9
    m = _Memoria()
    m.largo = ctypes.sizeof(m)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.libre / 2**20


def esperar(perdida, minimo=2000, paciencia=120):
    """Espera a que la tarjeta termine el paso y devuelve la perdida. Sin esta espera la tarjeta va acumulando trabajo y
    memoria: un entrenamiento de 1,7 GB llego a pedir 7. Si aun asi el computador se queda corto por mas de dos minutos,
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


class PasoPorEspecie:
    """Como Adam, pero con una sola escala por especie: gasta la mitad de memoria, y lo que casi no se vio casi no se
    mueve. vistas: columna de unos y ceros; las especies en cero no se tocan."""

    def __init__(self, partes, vistas=None):
        self.partes, self.vistas = [(p, torch.zeros_like(p), torch.zeros_like(p[:, :1])) for p in partes], vistas
        self.n = 0

    @torch.no_grad()
    def dar(self, paso, freno=0.0):
        self.n += 1
        for p, media, escala in self.partes:
            g = p.grad if self.vistas is None else p.grad * self.vistas
            media.mul_(0.9).add_(g, alpha=0.1)
            escala.mul_(0.99).add_(g.square().mean(1, keepdim=True), alpha=0.01)
            p.mul_(1 - freno).addcdiv_(media, (escala / (1 - 0.99 ** self.n)).sqrt() + 1e-8, value=-paso / (1 - 0.9 ** self.n))
            p.grad = None
