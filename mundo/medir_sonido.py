"""Mide el oido mundial sobre lo que dejo mundo/escuchar.py y escoge como juntar los dos modelos.

  python mundo/medir_sonido.py                      ajuste: prueba combinaciones y guarda la mejor
  python mundo/medir_sonido.py --parte examen --final     UNA sola vez, con todo congelado

Una respuesta por grabacion. La respuesta correcta es la especie que anoto quien grabo; si el modelo dice otra
que tambien esta en la lista de fondo de Xeno-canto, se cuenta aparte (columna "acierto con fondo").
"""
import argparse
import json
from functools import lru_cache

import numpy as np

from comun import CALCULOS, DATOS, a_especies, aves, leer, mapa
from lugar import Lugar


def cargar(lista, modelo, ids):
    """Promedio, maximo y promedio de exponenciales de los logits por grabacion, en el orden de ids."""
    pos = {r: i for i, r in enumerate(ids)}
    S = len(aves())
    sale = {k: np.full((len(ids), S), np.nan, np.float32) for k in ("media", "maximo", "suave")}
    no_ave = np.full(len(ids), np.nan, np.float32)
    vectores = [None] * len(ids)
    for p in sorted((CALCULOS / lista / modelo).glob("0*.npz")):
        with np.load(p) as z:
            quien, x, v, na = z["id"], z["logits"].astype(np.float32), z["vector"], z["no_ave"].astype(np.float32)
        corte = np.flatnonzero(np.r_[True, quien[1:] != quien[:-1], True])
        for a, b in zip(corte[:-1], corte[1:]):
            i = pos.get(quien[a])
            if i is None:
                continue
            y = x[a:b]
            if modelo == "perch":            # softmax: se compara dentro de cada ventana
                m = y.max(1, keepdims=True)
                y = y - (m + np.log(np.exp(y - m).sum(1, keepdims=True)))
            sale["media"][i] = y.mean(0)
            sale["maximo"][i] = y.max(0)
            m = y.max(0)
            sale["suave"][i] = m + np.log(np.exp(y - m).mean(0))
            no_ave[i] = na[a:b].max()
            vectores[i] = v[a:b]
    return sale, no_ave, vectores


def medidas(puntaje, real, conocidas=None):
    """top-1, top-5 y promedio por especie (cada especie pesa lo mismo)."""
    orden = np.argpartition(-puntaje, 5, 1)[:, :5]
    orden = np.take_along_axis(orden, np.argsort(-np.take_along_axis(puntaje, orden, 1), 1), 1)
    a1, a5 = orden[:, 0] == real, (orden == real[:, None]).any(1)
    especies = np.unique(real)
    por = np.array([a1[real == e].mean() for e in especies])
    return {"n": len(real), "especies": len(especies), "top1": a1.mean(), "top5": a5.mean(), "por_especie": por.mean(),
            "alguna": (por > 0).mean(), "mayoria": (por > 0.5).mean()}


def linea(nombre, m):
    return (f"{nombre:<34} n {m['n']:>5}  especies {m['especies']:>5}  top-1 {m['top1']:.1%}  top-5 {m['top5']:.1%}  "
            f"por especie {m['por_especie']:.1%}  especies con acierto {m['alguna']:.1%}")


@lru_cache(maxsize=1)
def especies_de():
    return {x["nombre_cientifico"]: i for i, x in enumerate(aves())}


def preparar(lista, parte):
    filas = [x for x in leer(DATOS / f"{lista}.csv") if x["parte"] == parte]
    ids = [x["id"] for x in filas]
    datos = {}
    for m in ("birdnet", "perch"):
        if (CALCULOS / lista / m).exists():
            datos[m] = cargar(lista, m, ids)
    listo = np.ones(len(ids), bool)
    for d, _, _ in datos.values():
        listo &= ~np.isnan(d["media"][:, 0])
    filas = [x for x, l in zip(filas, listo) if l]
    datos = {m: ({k: v[listo] for k, v in d.items()}, na[listo], [v for v, l in zip(ve, listo) if l])
             for m, (d, na, ve) in datos.items()}
    real = np.array([especies_de()[x["especie"]] for x in filas])
    lat = np.array([float(x["lat"] or "nan") for x in filas])
    lon = np.array([float(x["lon"] or "nan") for x in filas])
    ok = ~np.isnan(lat) & ~np.isnan(lon)
    g = np.full((len(filas), len(aves())), np.nan, np.float32)
    if ok.any():
        g[ok] = Lugar().probabilidad(lat[ok], lon[ok], [x["fecha"] for x, o in zip(filas, ok) if o])
    return filas, real, datos, g


def con_lugar(puntaje, g, peso, piso, sin_dato):
    """Suma el logaritmo de la probabilidad de lugar. Especies o sitios sin dato: un valor fijo."""
    return puntaje + peso * np.log(np.maximum(np.where(np.isnan(g), sin_dato, g), piso))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lista", default="prueba_sonido")
    ap.add_argument("--parte", default="ajuste", choices=["ajuste", "examen"])
    ap.add_argument("--final", action="store_true")
    args = ap.parse_args()
    if args.parte == "examen" and not args.final:
        raise SystemExit("El examen se mira UNA sola vez, con todo congelado. Si ya es la hora, agrega --final.")
    filas, real, datos, g = preparar(args.lista, args.parte)
    print(f"{args.parte}: {len(filas)} grabaciones, {len(set(real))} especies, "
          f"{len({x['autor'] for x in filas})} autores, con lugar {np.mean(~np.isnan(g[:, 0]) | ~np.isnan(g).all(1)):.0%}")
    conoce = {m: np.isin(real, mapa(t)[1]) for m, t in (("birdnet", "birdnet_fuente"), ("perch", "perch"))}
    print("la especie esta en el modelo: " + ", ".join(f"{m} {c.mean():.1%}" for m, c in conoce.items()))
    for m, (d, _, _) in datos.items():
        for k, v in d.items():
            print(linea(f"{m} {k}", medidas(v, real)))
    if len(datos) == 2:
        b, p = datos["birdnet"][0], datos["perch"][0]
        for k in ("media", "suave"):
            for w in (0.3, 0.5, 0.8):
                print(linea(f"juntos {k} perch x {w}", medidas(b[k] + w * p[k], real)))
        for peso in (0.5, 1.0, 1.5):
            for piso in (1e-3, 1e-4):
                s = con_lugar(b["media"] + 0.5 * p["media"], g, peso, piso, piso * 3)
                print(linea(f"juntos + lugar x {peso} piso {piso}", medidas(s, real)))


if __name__ == "__main__":
    main()
