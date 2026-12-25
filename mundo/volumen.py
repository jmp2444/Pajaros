"""Mide que tan fuerte suena cada tramo de 5 segundos de todas las grabaciones ya bajadas.

A las redes cada tramo les llega con el volumen emparejado: no saben si el ave estaba cerca o lejos. Y casi siempre la que la
persona quiso grabar es la que suena mas fuerte. Con este numero, al juntar los tramos, los fuertes pesan mas (decidir.juntar).

Uso: python mundo/volumen.py [--procesos 4]       se puede cortar y volver a correr
Deja mundo/calculos/volumen.npz: id, cuantos tramos tiene cada una y la energia de cada tramo entre 1 y 10 kHz.
"""
import argparse
import time
from functools import lru_cache
from multiprocessing import Pool

import numpy as np

from bajar_sonidos import ruta_de
from comun import CALCULOS, DATOS, RAIZ, ArchivoMalo, abrir_audio, energia, leer, partir

CARPETA, ARCHIVO = RAIZ / "data" / "mundo_sonido", CALCULOS / "volumen.npz"
LISTAS = ("prueba_sonido", "comunes_sonido", "nuevas_sonido", "prueba_no_aves", "prueba_ruido")


def medir(x):
    try:
        return x["id"], energia(partir(abrir_audio(ruta_de(x, CARPETA)))[0]).astype(np.float32)
    except (ArchivoMalo, OSError):
        return x["id"], None


@lru_cache(maxsize=1)
def volumenes():
    if not ARCHIVO.exists():
        return {}
    with np.load(ARCHIVO) as z:
        corte = np.cumsum(z["n"])[:-1]
        return dict(zip(z["id"].tolist(), np.split(z["energia"], corte)))


def de(quien, tramos):
    """El volumen, contra el del tramo mas fuerte, de los tramos que se oyeron: los de mas energia, en orden de tiempo."""
    e = volumenes().get(quien)
    if e is None or len(e) < tramos:
        return np.ones(tramos, np.float32)
    e = e[np.sort(np.argsort(e)[-tramos:])]
    return e / max(e.max(), 1e-12)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--procesos", type=int, default=4)
    args = ap.parse_args()
    van = dict(volumenes())
    filas = list({x["id"]: x for t in LISTAS for x in leer(DATOS / f"{t}.csv")}.values())
    faltan = [x for x in filas if x["id"] not in van and ruta_de(x, CARPETA).exists()]
    print(f"{len(filas)} en las listas, {len(van)} medidas, faltan {len(faltan)}", flush=True)
    inicio, malas = time.time(), 0

    def guardar():
        t = ARCHIVO.with_name("volumen.tmp.npz")
        np.savez(t, id=np.array(list(van)), n=np.array([len(e) for e in van.values()]), energia=np.concatenate(list(van.values())))
        t.replace(ARCHIVO)
    with Pool(args.procesos, maxtasksperchild=400) as grupo:
        for k, (i, e) in enumerate(grupo.imap(medir, faltan, chunksize=8), 1):
            if e is None:
                malas += 1
            else:
                van[i] = e
            if k % 2000 == 0 or k == len(faltan):
                guardar()
                print(f"{k}/{len(faltan)}, {k / (time.time() - inicio):.1f} por segundo, {malas} sin abrir", flush=True)


if __name__ == "__main__":
    main()
