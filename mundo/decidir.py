"""La cuenta que convierte lo que dicen los modelos en una respuesta. La usan la medicion, el servidor y la pagina.

Canto
  1. cada ventana de 5 s:  dos redes la vuelven un vector de 2.816 numeros, y nuestra cabeza (entrenar_oido.py) da
                           s = W x vector + V x silu(A x vector + a0) + b
  2. la grabacion:         logaritmo del promedio de exp(s) entre ventanas; manda el mejor momento
  3. el lugar:             + peso x ln(probabilidad de estar ahi)
  4. seguridad = softmax(puntaje / temperatura)
Foto
  cada ojo tiene su cabeza (entrenar_ojo.py); se suman con pesos, se promedian la foto y su espejo, y siguen 3 y 4.
Antes de contestar: es_ave(). Si no hay un ave, no se dice una especie.

Los numeros viven en mundo/calibracion.json. Se ajustaron con la parte "ajuste", nunca con el examen.
"""
import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from comun import CALCULOS, aves, mapa

RUTA = Path(__file__).resolve().parent / "calibracion.json"
TABLA = {"birdnet": "birdnet_fuente", "perch": "perch"}
REDES = ("birdnet", "perch")
S = 11131
VENTANAS = 12               # cuantos tramos de 5 s deciden la respuesta: los de mas energia (un minuto)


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


SIN_SALIDA = -12.0          # punto de partida de una especie que BirdNET no conoce: la decide nuestra cabeza


@lru_cache(maxsize=1)
def cabeza():
    """La cabeza de sonido ya entrenada, la misma en este computador y en la pagina."""
    with np.load(CALCULOS / "oido.npz") as z:
        c = {k: z[k] for k in z if k != "numeros"} | json.loads(str(z["numeros"]))
    with np.load(CALCULOS / "cabeza_original.npz") as o:
        c["w_otras"], c["b_otras"], c["otras"] = o["w_otras"].astype(np.float32), o["b_otras"], o["otras"]
    return c


def silu(x):
    return x / (1 + np.exp(-np.clip(x, -60, 60)))


def oir_ventanas(vectores, c=None):
    """{red: (ventanas, largo)} -> puntaje de cada especie en cada ventana: (ventanas, especies)."""
    c = c or cabeza()
    x = np.concatenate([vectores[m].astype(np.float32) for m in REDES], 1)
    return x @ c["w"].T + c["b"] + silu(x @ c["baja"].T + c["baja_b"]) @ c["v"].T


def juntar(s):
    """Varias ventanas -> una grabacion."""
    m = s.max(0)
    return m + np.log(np.exp(s - m).mean(0))


@lru_cache(maxsize=4)
def cabeza_foto(ojo):
    with np.load(CALCULOS / f"cabeza_{ojo}.npz") as z:
        return {k: z[k] for k in ("w", "b", "especies", "w_ave", "b_ave") if k in z}


def puntaje_ojo(v, ojo):
    """Vectores de un ojo -> puntaje de cada especie (n, especies). Las que esa cabeza no conoce quedan muy abajo."""
    from ojo import normalizar
    c = cabeza_foto(ojo)
    q = normalizar(v, ojo) @ c["w"].T + c["b"]
    sale = np.repeat(q.min(1, keepdims=True) - 5, S, 1)
    sale[:, c["especies"]] = q
    return sale


def puntaje_foto(vectores, c):
    """vectores: {ojo: (n, largo)}. Suma con los pesos de la calibracion."""
    return sum(a * puntaje_ojo(vectores[o], o) for o, a in c["peso"].items())


def senales_foto(s, vectores):
    """s: puntaje sin lugar. "ave" es lo que dice la cabeza de ave o no ave de cada ojo, en promedio."""
    from ojo import normalizar
    ave = [normalizar(v, o) @ cabeza_foto(o)["w_ave"] + cabeza_foto(o)["b_ave"] for o, v in vectores.items()]
    ave = np.mean(ave, 0)
    return {"ave": ave.mean() if s.ndim == 1 else ave, "claro": log_softmax(s).max(-1)}


def con_lugar(s, g, c):
    """g: probabilidad de encontrar cada especie en ese sitio y semana; nan donde no se sabe; None si no hay lugar."""
    if g is None:
        return s
    return s + c["lugar_peso"] * np.log(np.maximum(np.where(np.isnan(g), c["lugar_desconocida"], g), c["lugar_piso"]))


def seguridad(puntajes, temperatura=1.0):
    return np.exp(log_softmax(puntajes / temperatura))


def otras_cosas(vectores):
    """Que tanto suena cada ventana a cada cosa que no es un ave: ranas, insectos, mamiferos, voces, motores."""
    c = cabeza()
    return vectores["birdnet"].astype(np.float32) @ c["w_otras"].T + c["b_otras"]


def otra_cosa(vectores):
    """El promedio entre ventanas del mayor puntaje de lo que no es un ave."""
    return float(otras_cosas(vectores).max(1).mean())


def senales(s, otra):
    """Las tres senales de "aqui hay un ave". s: puntaje sin lugar (n, especies)."""
    return {"mejor": s.max(-1), "otra": otra, "claro": log_softmax(s).max(-1)}


def es_ave(senales, c):
    """Que tan seguro es que haya un ave, con una suma sencilla de senales y una curva logistica."""
    z = c["ave_base"] + sum(c["ave_pesos"][k] * v for k, v in senales.items())
    return 1 / (1 + np.exp(-z))


def decidir(p, c, ave=1.0):
    """p: seguridad por especie. Devuelve (estado, mejores cinco)."""
    k = np.argsort(-p)[:5]
    if ave < c.get("umbral_no_ave", 0):
        return "no_es_ave", k
    if p[k[0]] >= c["umbral_ave"]:
        return "ave", k
    return ("quiza" if p[k[0]] >= c["umbral_quiza"] else "no_la_conozco"), k
