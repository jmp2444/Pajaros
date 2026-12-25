"""La cuenta que convierte lo que dicen los modelos en una respuesta. La usan la medicion, el servidor y la pagina.

Canto
  1. cada ventana de 5 s:  dos redes la vuelven un vector de 2.816 numeros, y nuestra cabeza (entrenar_oido.py) da
                           s = w x (x + sube x silu(baja x x + baja_b)) + b
                           mas lo que dicen los bloques de atencion de BirdNET+ (atencion.py)
  2. la grabacion:         ln(promedio de exp(filo x s) entre ventanas) / filo; manda el mejor momento, y mas con mas filo.
                           En el promedio cada ventana pesa segun lo fuerte que suena: energia ^ volumen
  3. el lugar:             + peso x ln(probabilidad de estar ahi). En fotos sin lugar cuenta un poco que tan comun es cada ave en el mundo
  4. seguridad = softmax(puntaje / temperatura)
Foto
  la red vuelve la foto un vector x de 1.024 numeros y nuestra cabeza (entrenar_ojo.py) hace la misma cuenta de 1. Si el ave
  sale pequena se mira ademas su recorte, que pesa el doble que la foto entera. En el computador hay ademas un ojo grande, con
  su propia cabeza, y se juntan los dos puntajes. Siguen 3 y 4.
Antes de contestar: es_ave(). Si no hay un ave, no se dice una especie.

Los numeros viven en mundo/calibracion.json. Se ajustaron con la parte "ajuste", nunca con el examen.
"""
import hashlib
import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from comun import CALCULOS, DATOS, aves, leer, mapa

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


CABEZA_SONIDO, CABEZAS_FOTO = CALCULOS / "oido.npz", {"mediano": CALCULOS / "ojo.npz", "grande": CALCULOS / "ojo_grande.npz"}


def huella(*rutas):
    """Con que cabezas se hizo algo. La llevan la calibracion y los archivos de la pagina: si una cabeza cambia y lo demas no, se nota."""
    return "-".join(hashlib.sha256(r.read_bytes()).hexdigest()[:12] for r in rutas)


@lru_cache(maxsize=1)
def cabeza():
    """La cabeza de sonido ya entrenada, la misma en este computador y en la pagina."""
    with np.load(CABEZA_SONIDO) as z:
        c = {k: z[k] for k in z if k not in ("numeros", "entreno")} | json.loads(str(z["numeros"]))
    with np.load(CALCULOS / "cabeza_original.npz") as o:
        c["w_otras"], c["b_otras"], c["otras"] = o["w_otras"].astype(np.float32), o["b_otras"], o["otras"]
    return c


def silu(x):
    return x / (1 + np.exp(-np.clip(x, -60, 60)))


def puntuar(x, c):
    """Vectores (n, largo) -> puntaje de cada especie, con una de nuestras cabezas, de sonido o de foto."""
    return (x + silu(x @ c["baja"].T + c["baja_b"]) @ c["sube"].T) @ c["w"].T + c["b"]


def oir_ventanas(vectores, c=None):
    """{red: (ventanas, largo), "atencion": (ventanas, las aves de BirdNET)} -> puntaje de cada especie en cada ventana."""
    c = c or cabeza()
    s = puntuar(np.concatenate([vectores[m].astype(np.float32) for m in REDES], 1), c)
    if c.get("atencion"):
        s[:, conoce("birdnet")] += c["atencion"] * vectores["atencion"]
    return s


def juntar(s, filo=1.0, energia=None, volumen=0.0):
    """Varias ventanas -> una grabacion. energia: que tan fuerte suena cada una; volumen 0: todas pesan igual."""
    peso, m = np.ones(len(s)), s.max(0)
    if energia is not None:
        peso = np.maximum(energia / max(energia.max(), 1e-12), 1e-6) ** volumen
    return m + np.log((peso[:, None] * np.exp(filo * (s - m))).sum(0) / peso.sum()) / filo


@lru_cache(maxsize=2)
def cabeza_foto(red="mediano"):
    with np.load(CABEZAS_FOTO[red]) as z:
        return {k: z[k] for k in ("baja", "baja_b", "sube", "w", "b", "especies", "fotos", "w_ave", "b_ave") if k in z}


RECORTE = 2 / 3             # cuanto pesa el recorte del ave; el resto es de la foto entera


def puntaje_foto(centro, recorte, red="mediano"):
    """Vectores de las dos vistas de cada foto -> puntaje de cada especie (n, especies). Donde no hizo falta recortar, las
    dos vistas son iguales. Las especies que la cabeza no conoce quedan muy abajo."""
    from ojo import normalizar
    c, q = cabeza_foto(red), 0
    for peso, v in ((1 - RECORTE, centro), (RECORTE, recorte)):
        q = q + peso * puntuar(normalizar(v, red), c)
    s = np.repeat(q.min(1, keepdims=True) - 5, S, 1)
    s[:, c["especies"]] = q
    return s


def con_el_grande(s, grande, c):
    """Junta los puntajes de los dos ojos. Los dos ya vienen en la misma escala: la de un logaritmo de probabilidad."""
    return (1 - c["peso_grande"]) * s + c["peso_grande"] * grande


def senales_foto(centro, recorte, s):
    """Las dos senales de "aqui hay un ave". Siempre salen del ojo mediano. s: su puntaje sin lugar."""
    from ojo import normalizar
    c = cabeza_foto()
    return {"ave": sum(peso * (normalizar(v) @ c["w_ave"] + c["b_ave"]) for peso, v in ((1 - RECORTE, centro), (RECORTE, recorte))),
            "claro": log_softmax(s).max(-1)}


@lru_cache(maxsize=1)
def que_tan_comun():
    """Que tan comun es cada especie en el mundo: el logaritmo de cuantas veces la han visto en iNaturalist (mas 30), contra el promedio."""
    vistas, n = {x["inat_id"]: int(x["observaciones"]) for x in leer(DATOS / "inat_taxones.csv")}, np.full(S, 30.0)
    for x in leer(DATOS / "etiquetas_inat.csv"):
        if x["especie"]:
            n[int(x["avilist"])] += vistas[x["salida"]]
    l = np.log(n)
    return (l - l.mean()).astype(np.float32)


def con_lugar(s, g, c, comun=None):
    """g: probabilidad de encontrar cada especie en ese sitio y semana; nan donde no se sabe; None si no hay lugar. Sin lugar cuenta un
    poco que tan comun es cada una, si la calibracion trae "comun_peso": la de fotos lo trae y la de canto no, porque ahi no ayuda.
    comun: lo de que_tan_comun(), si s no trae todas las especies."""
    if g is None:
        return s + c["comun_peso"] * (que_tan_comun() if comun is None else comun) if c.get("comun_peso") else s
    return s + c["lugar_peso"] * np.log(np.maximum(np.where(np.isnan(g), c["lugar_desconocida"], g), c["lugar_piso"]))


def seguridad(puntajes, temperatura=1.0):
    return np.exp(log_softmax(puntajes / temperatura))


def otras_cosas(vectores):
    """Que tanto suena cada ventana a cada cosa que no es un ave: ranas, insectos, mamiferos, voces, motores."""
    c = cabeza()
    return vectores["birdnet"].astype(np.float32) @ c["w_otras"].T + c["b_otras"]


def otra_cosa(suena):
    """El promedio entre ventanas del mayor puntaje de lo que no es un ave. suena: lo que da otras_cosas."""
    return float(suena.max(1).mean())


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
