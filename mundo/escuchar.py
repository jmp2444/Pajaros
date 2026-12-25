"""Pasa una lista de cantos por un modelo y guarda todo lo que hace falta para medir y entrenar.

Por cada ventana de 5 s guarda los logits de las 11.131 especies, el vector de la red y cuanto suena a algo
que no es un ave. Trabaja por lotes de grabaciones: se puede cortar y volver a correr.

  .venv-gpu/Scripts/python mundo/escuchar.py --modelo birdnet             en la GPU
  .venv/Scripts/python     mundo/escuchar.py --modelo perch --cpu         en la CPU, a la vez

Deja mundo/calculos/<nombre de la lista>/<modelo>/<lote>.npz con: id, ini, logits, vector, no_ave.
Con --compacto no guarda las 11.131 cifras de cada ventana sino las 256 mayores (k, v) y la de la especie
anotada (real): para entrenar alcanza y pesa 15 veces menos.
"""
import argparse
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from bajar_sonidos import marca_fin, ruta_de
from comun import CALCULOS, DATOS, RAIZ, abrir_audio, aves, leer, ventanas
from oido import Oido

LOTE = 100
MAYORES = 256


def preparar(t):
    x, carpeta, maximo = t
    try:
        v, ini = ventanas(abrir_audio(ruta_de(x, carpeta)), maximo)
        return x["id"], v, ini
    except (ValueError, OSError) as e:
        return x["id"], None, str(e)[:80]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modelo", required=True, choices=["birdnet", "perch"])
    ap.add_argument("--lista", type=Path, default=DATOS / "prueba_sonido.csv")
    ap.add_argument("--carpeta", type=Path, default=RAIZ / "data" / "mundo_sonido")
    ap.add_argument("--parte")
    ap.add_argument("--maximo", type=int, default=6, help="ventanas por grabacion")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--hilos", type=int, default=8)
    ap.add_argument("--lectores", type=int, default=3)
    ap.add_argument("--esperar", action="store_true", help="sigue hasta que la descarga termine")
    ap.add_argument("--compacto", action="store_true")
    args = ap.parse_args()
    numero = {x["nombre_cientifico"]: i for i, x in enumerate(aves())}

    filas = [x for x in leer(args.lista) if not args.parte or x["parte"] == args.parte]
    destino = CALCULOS / args.lista.stem / args.modelo
    destino.mkdir(parents=True, exist_ok=True)
    oido = Oido((args.modelo,), gpu=not args.cpu, hilos=args.hilos)
    hechas = set()
    for p in destino.glob("*.npz"):
        with np.load(p) as z:
            hechas |= set(z["revisadas"].tolist())
    n_lote, inicio, van, total_v = len(list(destino.glob("*.npz"))), time.time(), 0, 0
    print(f"{args.modelo}: {len(filas)} en la lista, {len(hechas)} ya estaban", flush=True)
    with ThreadPoolExecutor(args.lectores) as ex:
        while True:
            faltan = [x for x in filas if x["id"] not in hechas]
            listas = [x for x in faltan if ruta_de(x, args.carpeta).exists()]
            if not listas or (args.esperar and len(listas) < LOTE and len(listas) < len(faltan)):
                fin = marca_fin(args.carpeta, args.lista, args.parte).exists()
                if not args.esperar or not faltan or fin and not listas:
                    break
                if not fin:
                    time.sleep(20)
                    continue
            for i in range(0, len(listas), LOTE):
                tanda = listas[i:i + LOTE]
                cifras = ("k", "v", "real") if args.compacto else ("logits",)
                sale = {k: [] for k in ("id", "ini", *cifras, "vector", "no_ave")}
                for x, (rid, v, ini) in zip(tanda, ex.map(preparar, [(x, args.carpeta, args.maximo) for x in tanda])):
                    if v is None:
                        print(f"  fuera {rid}: {ini}", flush=True)
                        continue
                    r = oido.oir(v)[args.modelo]
                    sale["id"] += [rid] * len(v)
                    sale["ini"].append(ini.astype(np.float32))
                    if args.compacto:
                        k = np.argpartition(-r["logits"], MAYORES, 1)[:, :MAYORES]
                        sale["k"].append(k.astype(np.uint16))
                        sale["v"].append(np.take_along_axis(r["logits"], k, 1).astype(np.float16))
                        sale["real"].append(r["logits"][:, numero[x["especie"]]].astype(np.float16))
                    else:
                        sale["logits"].append(r["logits"].astype(np.float16))
                    sale["vector"].append(r["vector"].astype(np.float16))
                    sale["no_ave"].append(r["no_ave"].astype(np.float16))
                    total_v += len(v)
                parcial = destino / "parcial.tmp.npz"
                np.savez(parcial, id=np.array(sale["id"]), revisadas=np.array([x["id"] for x in tanda]),
                         **{k: np.concatenate(sale[k]) for k in sale if k != "id" and sale[k]})
                n_lote += 1
                parcial.replace(destino / f"{n_lote:05d}.npz")
                hechas |= {x["id"] for x in tanda}
                van += len(tanda)
                m = (time.time() - inicio) / 60
                print(f"{args.modelo}: {len(hechas)}/{len(filas)} en {m:.1f} min, {total_v / m / 60:.1f} ventanas/s", flush=True)
    print(f"{args.modelo.upper()} LISTO: {len(hechas)} grabaciones", flush=True)


if __name__ == "__main__":
    main()
