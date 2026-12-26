"""Pasa una lista de cantos por un modelo y guarda todo lo que hace falta para medir y entrenar.

Por cada ventana de 5 s guarda los logits de las 11.131 especies, el vector de la red y cuanto suena a algo
que no es un ave. Trabaja por lotes de grabaciones: se puede cortar y volver a correr.

  .venv-gpu/Scripts/python mundo/escuchar.py --modelo birdnet             en la GPU
  .venv/Scripts/python     mundo/escuchar.py --modelo birdnet,perch --liviano --cpu --al-reves --hilos 5
                           solo los vectores, en la CPU: ayuda empezando por el final de la misma lista
  .venv/Scripts/python     mundo/escuchar.py --modelo birdnet --cpu --hilos 6 --maximo 12 --parte examen --destino prueba_sonido_completo
                           BirdNET+ completo sobre el examen, para comparar (medir_sonido.py)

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
from limpieza import para_validar
from oido import Oido, OidoLiviano

LOTE = 100
MAYORES = 256


def preparar(t):
    x, carpeta, maximo, *salto = t
    try:
        v, ini = ventanas(abrir_audio(ruta_de(x, carpeta)), maximo, *salto)
        return x["id"], v, ini
    except (ValueError, OSError) as e:
        return x["id"], None, str(e)[:80]


def guardar(destino, tanda, r, compacto, numero, marca=""):
    """Un lote de un modelo. r: [(id, inicios, especie anotada, lo que devolvio el oido)]"""
    sale = {k: [] for k in ("id", "ini", "k", "v", "real", "logits", "vector", "no_ave")}
    for rid, ini, especie, o in r:
        sale["id"] += [rid] * len(ini)
        sale["ini"].append(ini.astype(np.float32))
        sale["vector"].append(o["vector"].astype(np.float16))
        if "logits" not in o:
            continue
        sale["no_ave"].append(o["no_ave"].astype(np.float16))
        if compacto:
            k = np.argpartition(-o["logits"], MAYORES, 1)[:, :MAYORES]
            sale["k"].append(k.astype(np.uint16))
            sale["v"].append(np.take_along_axis(o["logits"], k, 1).astype(np.float16))
            sale["real"].append(o["logits"][:, numero[especie]].astype(np.float16))
        else:
            sale["logits"].append(o["logits"].astype(np.float16))
    n = max([int(p.stem[:5]) for p in destino.glob("0*.npz") if p.stem[5:] == marca] or [0]) + 1
    parcial = destino / f"parcial{marca}.tmp.npz"
    np.savez(parcial, id=np.array(sale["id"]), revisadas=np.array([x["id"] for x in tanda]),
             **{k: np.concatenate(v) for k, v in sale.items() if k != "id" and v})
    parcial.replace(destino / f"{n:05d}{marca}.npz")


class Hechas:
    """Lo que ya esta oido, tambien por otro proceso que trabaje la misma lista al mismo tiempo."""

    def __init__(self, destino):
        self.destino, self.leidos, self.ids = destino, set(), {m: set() for m in destino}

    def al_dia(self):
        for m, d in self.destino.items():
            for p in d.glob("0*.npz"):
                if p not in self.leidos:
                    with np.load(p) as z:
                        self.ids[m] |= set(z["revisadas"].tolist())
                    self.leidos.add(p)
        return set.intersection(*self.ids.values())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modelo", required=True, help="birdnet, perch o birdnet,perch (en un solo proceso gasta la mitad de memoria)")
    ap.add_argument("--lista", type=Path, default=DATOS / "prueba_sonido.csv")
    ap.add_argument("--carpeta", type=Path, default=RAIZ / "data" / "mundo_sonido")
    ap.add_argument("--parte")
    ap.add_argument("--maximo", type=int, default=6, help="ventanas por grabacion")
    ap.add_argument("--salto", type=float, default=5.0, help="segundos entre una ventana y la siguiente")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--hilos", type=int, default=8, help="en la CPU, cuantas grabaciones a la vez")
    ap.add_argument("--lectores", type=int, default=3)
    ap.add_argument("--esperar", action="store_true", help="sigue hasta que la descarga termine")
    ap.add_argument("--compacto", action="store_true")
    ap.add_argument("--valida", action="store_true", help="solo las personas de ajuste que no entrenan")
    ap.add_argument("--destino", default="", help="carpeta dentro de calculos; si no, la de la lista")
    ap.add_argument("--liviano", action="store_true", help="solo los vectores: gasta mucha menos memoria")
    ap.add_argument("--al-reves", action="store_true", help="empieza por el final: para ayudarle a otro proceso")
    args = ap.parse_args()
    # cada proceso numera sus lotes por aparte: asi varios pueden repartirse la misma lista
    modelos, marca = args.modelo.split(","), ("c" if args.cpu else "g") if args.liviano else ""
    numero = {x["nombre_cientifico"]: i for i, x in enumerate(aves())}
    filas = [x for x in leer(args.lista) if (not args.parte or x["parte"] == args.parte) and (not args.valida or para_validar(x["autor"]))]
    if args.al_reves:
        filas.reverse()
    destino = {m: CALCULOS / (args.destino or args.lista.stem) / m for m in modelos}
    for d in destino.values():
        d.mkdir(parents=True, exist_ok=True)
    hechas = Hechas(destino)
    print(f"{args.modelo}: {len(filas)} en la lista, ya estaban {len(hechas.al_dia())}", flush=True)
    oido = OidoLiviano(modelos, gpu=not args.cpu) if args.liviano else Oido(tuple(modelos), gpu=not args.cpu, hilos=1)
    a_la_vez = args.liviano or args.cpu                    # en la CPU rinde mas un hilo por grabacion que varios en la misma

    def leer_y_oir(x):
        rid, v, ini = preparar((x, args.carpeta, args.maximo, args.salto))
        if a_la_vez and v is not None:
            v = {m: oido.escuchar(m, v) for m in modelos}
        return rid, v, ini

    inicio, total = time.time(), 0
    with ThreadPoolExecutor(args.hilos if a_la_vez else args.lectores) as ex:
        while True:
            ya = hechas.al_dia()
            faltan = [x for x in filas if x["id"] not in ya]
            listas = [x for x in faltan if ruta_de(x, args.carpeta).exists()]
            if not listas or (args.esperar and len(listas) < LOTE and len(listas) < len(faltan)):
                fin = marca_fin(args.carpeta, args.lista, args.parte).exists()
                if not args.esperar or not faltan or fin and not listas:
                    break
                if not fin:
                    time.sleep(20)
                    continue
            for i in range(0, len(listas), LOTE):
                ya = hechas.al_dia()
                tanda = [x for x in listas[i:i + LOTE] if x["id"] not in ya]
                toca = {m: [x for x in tanda if x["id"] not in hechas.ids[m]] for m in modelos}
                van = {m: {x["id"] for x in t} for m, t in toca.items()}
                r = {m: [] for m in modelos}
                for x, (rid, v, ini) in zip(tanda, ex.map(leer_y_oir, tanda)):
                    if v is None:
                        print(f"  fuera {rid}: {ini}", flush=True)
                        continue
                    for m in modelos:
                        if rid in van[m]:
                            r[m].append((rid, ini, x["especie"], v[m] if a_la_vez else oido.escuchar(m, v)))
                            total += len(ini)
                for m in modelos:
                    if toca[m]:
                        guardar(destino[m], toca[m], r[m], args.compacto, numero, marca)
                print(f"{args.modelo}{marca}: {len(hechas.al_dia())}/{len(filas)} en {(time.time() - inicio) / 60:.1f} min, "
                      f"{total / (time.time() - inicio):.1f} ventanas/s", flush=True)
    print(f"{args.modelo.upper()} LISTO: {len(hechas.al_dia())} grabaciones", flush=True)


if __name__ == "__main__":
    main()
