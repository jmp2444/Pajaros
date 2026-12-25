"""La cuenta que convierte lo que dicen los modelos en una respuesta. La usan la medicion y el servidor.

puntaje de una especie = suma de (peso del modelo x lo que dice el modelo) + peso del lugar x ln(probabilidad de
estar ahi). Con softmax sale la seguridad. Los numeros viven en mundo/calibracion.json: se ajustaron con la parte
"ajuste" y nunca con el examen. La pagina hace la misma cuenta con web/publico/mundo/calibracion.json.
"""
import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from comun import aves, mapa

RUTA = Path(__file__).resolve().parent / "calibracion.json"
TABLA = {"birdnet": "birdnet_fuente", "perch": "perch"}


@lru_cache(maxsize=1)
def calibracion():
    return json.loads(RUTA.read_text(encoding="utf-8"))


@lru_cache(maxsize=4)
def conoce(modelo):
    """Vector de si o no: que especies tienen salida propia en ese modelo de sonido."""
    k = np.zeros(len(aves()), bool)
    k[mapa(TABLA[modelo])[1]] = True
    return k


def log_softmax(x):
    m = x.max(-1, keepdims=True)
    return x - m - np.log(np.exp(x - m).sum(-1, keepdims=True))


def resumir(modelo, logits):
    """(ventanas, especies) de una grabacion -> (especies,). BirdNET da logits sueltos; Perch, una torta."""
    return (log_softmax(logits.astype(np.float32)) if modelo == "perch" else logits.astype(np.float32)).mean(0)


def mezclar(partes, g, c):
    """partes: {modelo: (n, especies)}; g: probabilidad de lugar (n, especies), nan donde no se sabe, o None.

    A la especie que un modelo no conoce se le pone un valor neutro en ese modelo, para que el otro decida.
    """
    s = 0
    for m, v in partes.items():
        if m in TABLA:
            v = np.where(conoce(m), v, c["neutro"][m])
        s = s + c["pesos"][m] * v
    if g is not None:
        s = s + c["lugar_peso"] * np.log(np.maximum(np.where(np.isnan(g), c["lugar_desconocida"], g), c["lugar_piso"]))
    return s


def seguridad(puntajes):
    return np.exp(log_softmax(puntajes))


def decidir(p, c, no_ave=False):
    """p: (especies,). Devuelve (estado, mejores cinco)."""
    k = np.argsort(-p)[:5]
    if no_ave:
        return "no_es_ave", k
    if p[k[0]] >= c["umbral_ave"]:
        return "ave", k
    return ("quiza" if p[k[0]] >= c["umbral_quiza"] else "no_la_conozco"), k
