"""Baja las fotos de mundo/datos/fotos_mundo.csv.gz desde el cubo abierto de iNaturalist en Amazon.

El cubo es publico y esta hecho para esto (https://github.com/inaturalist/inaturalist-open-data). Se baja el
tamano "medium" (500 px), unos 110 KB por foto. Se puede cortar y volver a correr.

Uso: python mundo/fotos.py [--parte ajuste] [--hilos 32]
"""
import argparse
import csv
import gzip
import sys
import threading
import time
from collections import Counter, deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

from comun import CABECERA, DATOS, RAIZ

CARPETA = RAIZ / "data" / "mundo_fotos"
URL = "https://inaturalist-open-data.s3.amazonaws.com/photos/{}/medium.{}"
_local = threading.local()


def leer_lista(ruta=DATOS / "fotos_mundo.csv.gz", parte=None):
    """Las listas tienen medio millon de fotos: lo que se repite (la especie, el autor, el dia) queda una sola vez en la memoria."""
    with gzip.open(ruta, "rt", encoding="utf-8", newline="") as f:
        return [{k: v if k in ("foto", "lat", "lon") else sys.intern(v) for k, v in x.items()} for x in csv.DictReader(f) if not parte or x["parte"] == parte]


def ruta_foto(x, carpeta=CARPETA):
    n = str(x["foto"])
    return carpeta / n[-2:] / f"{n}.{x['ext']}"


def pedir_foto(x, intentos=5):
    """Los bytes de una foto, o None si ya no existe."""
    s = getattr(_local, "s", None)
    if s is None:
        s = _local.s = requests.Session()
        s.headers.update(CABECERA)
    for k in range(intentos):
        try:
            r = s.get(URL.format(x["foto"], x["ext"]), timeout=40)
            if r.status_code in (403, 404):
                return None
            r.raise_for_status()
            return r.content
        except requests.RequestException:
            if k == intentos - 1:
                return None
            time.sleep(2 * (k + 1))


def bajar(x):
    p = ruta_foto(x)
    if p.exists():
        return "ya estaba", 0
    b = pedir_foto(x)
    if not b:
        return "no esta", 0
    t = p.with_suffix(p.suffix + ".parcial")
    t.write_bytes(b)
    t.replace(p)
    return "ok", len(b)


def en_orden(ex, funcion, cosas, adelante):
    """Como ex.map, pero con un numero limitado de tareas en espera: la memoria no crece con la lista."""
    cola = deque()
    for c in cosas:
        cola.append(ex.submit(funcion, c))
        if len(cola) >= adelante:
            yield cola.popleft().result()
    while cola:
        yield cola.popleft().result()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lista", type=Path, default=DATOS / "fotos_mundo.csv.gz")
    ap.add_argument("--parte")
    ap.add_argument("--hilos", type=int, default=32)
    args = ap.parse_args()
    filas = leer_lista(args.lista, args.parte)
    for i in range(100):
        (CARPETA / f"{i:02d}").mkdir(parents=True, exist_ok=True)
    estados, bytes_, inicio = Counter(), 0, time.time()
    with ThreadPoolExecutor(args.hilos) as ex:
        for i, (e, n) in enumerate(en_orden(ex, bajar, filas, args.hilos * 8), 1):
            estados[e] += 1
            bytes_ += n
            if i % 5000 == 0 or i == len(filas):
                t = time.time() - inicio
                print(f"{i}/{len(filas)} en {t / 60:.1f} min, {bytes_ / 1e9:.1f} GB, {estados['ok'] / t:.0f} fotos/s {dict(estados)}", flush=True)
    print("FOTOS LISTAS", flush=True)


if __name__ == "__main__":
    main()
