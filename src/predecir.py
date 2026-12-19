"""Usa el modelo ya entrenado. Es lo unico que necesita importar la app.

  from predecir import predecir
  predecir("canto.wav")  ->  [("Turdus fuscater", 0.83), ("Icterus chrysater", 0.06), ...]

Corre en CPU y sin internet.

Uso: python src/predecir.py canto.wav [--pesos pesos/modelo.pt]
"""
import argparse
from functools import lru_cache
from pathlib import Path

import torch

from audio import Mel, cargar, cortar
from entrenar import crear_red

PESOS = Path(__file__).resolve().parent.parent / "pesos" / "modelo.pt"


@lru_cache(maxsize=4)
def abrir(pesos=PESOS):
    d = torch.load(pesos, map_location="cpu", weights_only=True)
    red = crear_red(d["red"], len(d["especies"]), desde_cero=True)
    red.load_state_dict(d["pesos"])
    return red.eval(), d["especies"], Mel()


@torch.no_grad()
def predecir(ruta, pesos=PESOS, maximo=6):
    """Lista de (nombre cientifico, probabilidad) de mayor a menor. Promedia los trozos de 5 s."""
    red, especies, mel = abrir(pesos)
    x = torch.from_numpy(cortar(cargar(ruta), maximo))
    x = x / x.abs().amax(1, keepdim=True).clamp_min(1e-6) * 0.9
    p = red(mel(x)).softmax(1).mean(0)
    orden = p.argsort(descending=True)
    return [(especies[i], float(p[i])) for i in orden.tolist()]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("audio")
    ap.add_argument("--pesos", type=Path, default=PESOS)
    args = ap.parse_args()
    for nombre, prob in predecir(args.audio, args.pesos)[:3]:
        print(f"{prob:6.1%}  {nombre}")
