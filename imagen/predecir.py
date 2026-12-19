"""Modelo de fotos: predecir(ruta) -> [(nombre_cientifico, probabilidad), ...] de mayor a menor.

Corre en CPU y sin internet. Solo necesita pesos/imagen.pt. La app lo carga sola.
"""
from functools import lru_cache
from pathlib import Path

import timm
import torch
from PIL import Image, ImageOps
from torchvision import transforms as T

PESOS = Path(__file__).resolve().parent.parent / "pesos" / "imagen.pt"
VER = T.Compose([T.Resize(256), T.CenterCrop(224), T.ToTensor(),
                 T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])])


@lru_cache(maxsize=1)
def abrir():
    d = torch.load(PESOS, map_location="cpu", weights_only=True)
    red = timm.create_model(d["red"], pretrained=False, num_classes=len(d["especies"]))
    red.load_state_dict(d["pesos"])
    return red.eval(), d["especies"]


@torch.no_grad()
def predecir(ruta):
    red, especies = abrir()
    im = ImageOps.exif_transpose(Image.open(ruta)).convert("RGB")     # fotos de celular giradas
    im.thumbnail((360, 360))
    x = VER(im)[None]
    p = ((red(x) + red(x.flip(3))) / 2).softmax(1)[0]
    return [(especies[i], float(p[i])) for i in p.argsort(descending=True).tolist()]


abrir()     # si falta el modelo, la app se entera al cargar y no en plena demo
