"""Pasa las fotos de una lista por el ojo y guarda sus vectores.

  .venv-gpu/Scripts/python mundo/ver_fotos.py --parte ajuste --recorte
  .venv-gpu/Scripts/python mundo/ver_fotos.py --lista mundo/datos/fotos_extra.csv.gz --al-vuelo

Con --recorte mira ademas el recorte del ave, como la app. Con --al-vuelo, la foto que no este en el disco se baja, se
mira y no se guarda. Trabaja por lotes: se puede cortar y volver a correr.
Deja mundo/calculos/<lista>/mediano/<parte>-<lote>.npz con: foto, revisadas, vector, caja (x0, y0, lado; en ceros si no
hace falta recortar), tamano de la foto y, con --recorte, el vector del recorte.
"""
import argparse
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from comun import CALCULOS, DATOS, ArchivoMalo
from fotos import en_orden, leer_lista, pedir_foto, ruta_foto
from ojo import NOMBRE, Ojo, a_entrada, abrir, caja_del_ave, encuadrar

LOTE = 2000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lista", type=Path, default=DATOS / "fotos_mundo.csv.gz")
    ap.add_argument("--parte", default="entrena")
    ap.add_argument("--recorte", action="store_true")
    ap.add_argument("--al-vuelo", action="store_true")
    ap.add_argument("--lectores", type=int, default=4)
    ap.add_argument("--desde", type=int, default=0, help="primera foto de la lista: varias corridas se la pueden repartir")
    ap.add_argument("--tope", type=int, default=0, help="cuantas fotos mirar en esta corrida")
    ap.add_argument("--letra", default="", help="va en el nombre de los lotes: dos corridas a la vez no se pisan")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--hilos", type=int, default=6)
    args = ap.parse_args()
    base = CALCULOS / args.lista.name.split(".")[0] / NOMBRE
    base.mkdir(parents=True, exist_ok=True)
    lista, hechas = leer_lista(args.lista, args.parte)[args.desde:], set()
    for p in base.glob(f"{args.parte}-*.npz"):
        with np.load(p) as z:
            hechas |= set(z["revisadas"].tolist())
    filas = [x for x in lista if int(x["foto"]) not in hechas][:args.tope or None]
    print(f"{args.parte}: {len(lista)} en la lista, {len(hechas)} ya vistas, faltan {len(filas)}", flush=True)
    ojo = Ojo(not args.cpu, args.hilos)

    def preparar(x):
        try:
            cosa = ruta_foto(x)
            if not cosa.exists():
                cosa = pedir_foto(x) if args.al_vuelo else None
            foto = None if cosa is None else abrir(cosa)
            return int(x["foto"]), foto, None if foto is None else a_entrada([encuadrar(foto)])
        except ArchivoMalo:
            return int(x["foto"]), None, None

    inicio, van, malas = time.time(), 0, 0
    n_lote = max([int(re.sub(r"\D", "", p.stem.split("-")[1])) for p in base.glob(f"{args.parte}-*.npz")] or [0])
    with ThreadPoolExecutor(args.lectores) as ex:
        for i in range(0, len(filas), LOTE):
            sale = {k: [] for k in ("foto", "revisadas", "vector", "recorte", "caja", "tamano")}
            for fid, foto, x in en_orden(ex, preparar, filas[i:i + LOTE], args.lectores * 4):
                sale["revisadas"].append(fid)
                if foto is None:
                    malas += 1
                    continue
                v, mapa = ojo.correr(x)
                caja = caja_del_ave(mapa[0], *foto.size)
                sale["foto"].append(fid)
                sale["vector"].append(v[0].astype(np.float16))
                if args.recorte:
                    sale["recorte"].append((v if caja is None else ojo.correr(a_entrada([encuadrar(foto, caja)]))[0])[0].astype(np.float16))
                sale["caja"].append(caja or (0, 0, 0))
                sale["tamano"].append(foto.size)
            n_lote += 1
            t = base / f"parcial-{args.parte}{args.letra}.tmp.npz"
            np.savez(t, **{k: np.array(q, np.int64 if k in ("foto", "revisadas") else np.float32 if k in ("caja", "tamano") else np.float16)
                           for k, q in sale.items() if q or k in ("foto", "revisadas")})
            t.replace(base / f"{args.parte}-{n_lote:05d}{args.letra}.npz")
            van += len(sale["revisadas"])
            s = time.time() - inicio
            print(f"{args.lista.name.split('.')[0]} {args.parte}: {van}/{len(filas)}, {van / s:.1f} fotos/s, faltan "
                  f"{(len(filas) - van) / (van / s) / 3600:.1f} h, {malas} sin abrir", flush=True)
    print(f"VISTAS {args.parte}", flush=True)


if __name__ == "__main__":
    main()
