"""Pasa las fotos de una lista por los ojos y guarda sus vectores.

  .venv-gpu/Scripts/python mundo/ver_fotos.py --ojos chico,mediano --parte ajuste
  .venv-gpu/Scripts/python mundo/ver_fotos.py --ojos mediano --lista mundo/datos/fotos_extra.csv.gz --al-vuelo

Con --al-vuelo, la foto que no este en el disco se baja, se mira y no se guarda. Trabaja por lotes: se puede cortar y
volver a correr. Deja mundo/calculos/<lista>/<ojo>/<parte>-<lote>.npz con: foto, vector.
"""
import argparse
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from bajar_fotos import en_orden, leer_lista, pedir_foto, ruta_foto
from comun import CALCULOS, DATOS
from ojo import Ojo, a_entrada, abrir, encuadrar

LOTE = 2000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ojos", default="chico,mediano")
    ap.add_argument("--lista", type=Path, default=DATOS / "fotos_mundo.csv.gz")
    ap.add_argument("--parte", default="entrena")
    ap.add_argument("--al-vuelo", action="store_true")
    ap.add_argument("--lectores", type=int, default=6)
    ap.add_argument("--tope", type=int, default=0, help="cuantas fotos mirar en esta corrida")
    args = ap.parse_args()
    ojos = args.ojos.split(",")
    base = CALCULOS / args.lista.name.split(".")[0]
    listas = leer_lista(args.lista, args.parte)
    hechas = None
    for o in ojos:
        (base / o).mkdir(parents=True, exist_ok=True)
        h = set()
        for p in (base / o).glob(f"{args.parte}-*.npz"):
            with np.load(p) as z:
                h |= set(z["revisadas"].tolist())
        hechas = h if hechas is None else hechas & h
    filas = [x for x in listas if int(x["foto"]) not in hechas]
    print(f"{args.parte}: {len(listas)} en la lista, {len(hechas)} ya vistas", flush=True)
    if args.tope:
        filas = filas[:args.tope]
    redes = {o: Ojo(o) for o in ojos}

    def preparar(x):
        try:
            cosa = ruta_foto(x)
            if not cosa.exists():
                cosa = pedir_foto(x) if args.al_vuelo else None
            if cosa is None:
                return int(x["foto"]), None
            f = abrir(cosa)
            return int(x["foto"]), {o: a_entrada([encuadrar(f, redes[o].lado)], o) for o in ojos}
        except (OSError, ValueError, SyntaxError):
            return int(x["foto"]), None

    inicio, van, malas = time.time(), 0, 0
    n_lote = max([int(p.stem.split("-")[1]) for o in ojos for p in (base / o).glob(f"{args.parte}-*.npz")] or [0])
    with ThreadPoolExecutor(args.lectores) as ex:
        for i in range(0, len(filas), LOTE):
            ids, revisadas, sale = [], [], {o: [] for o in ojos}
            for fid, x in en_orden(ex, preparar, filas[i:i + LOTE], args.lectores * 4):
                revisadas.append(fid)
                if x is None:
                    malas += 1
                    continue
                ids.append(fid)
                for o in ojos:
                    sale[o].append(redes[o].correr(x[o]))
            n_lote += 1
            for o in ojos:
                t = base / o / "parcial.tmp.npz"
                np.savez(t, foto=np.array(ids, np.int64), revisadas=np.array(revisadas, np.int64),
                         vector=(np.concatenate(sale[o]) if ids else np.zeros((0, 1))).astype(np.float16))
                t.replace(base / o / f"{args.parte}-{n_lote:05d}.npz")
            van += len(revisadas)
            s = time.time() - inicio
            print(f"{args.parte} {'+'.join(ojos)}: {len(hechas) + van}/{len(listas)}, {van / s:.1f} fotos/s, faltan "
                  f"{(len(filas) - van) / (van / s) / 3600:.1f} h, {malas} sin abrir", flush=True)
    print(f"VISTAS {args.parte}", flush=True)


if __name__ == "__main__":
    main()
