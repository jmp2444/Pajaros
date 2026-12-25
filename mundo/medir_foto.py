"""Calibra y mide la respuesta de foto, con la misma cuenta que usa la app (mundo/decidir.py).

  python mundo/medir_foto.py completo               los dos ojos (BioCLIP 2.5 y Bio-DINO), en este computador
  python mundo/medir_foto.py navegador              solo el ojo liviano
  python mundo/medir_foto.py completo --final       el EXAMEN: una sola vez, con todo congelado

Las fotos de ajuste y de examen son de personas distintas y se tomaron desde marzo de 2026. Las que no son aves salen
de COCO y de otros grupos de iNaturalist. Escribe el bloque foto_<nombre> de mundo/calibracion.json; el examen deja
mundo/resultados/foto_<nombre>.json.
"""
import argparse
from collections import defaultdict

import numpy as np

from fotos import leer_lista
from calibrar import POR_VEZ, Respuestas, ajustar, error, guardar, guardar_resultado, informe, leer_calibracion
from comun import CALCULOS, DATOS, aves
from decidir import puntaje_foto, puntaje_ojo, senales_foto
from lugar import Lugar
from medidas import como_fotografia_la_gente

OJOS = {"completo": ("grande", "mediano"), "navegador": ("mediano",)}


def vistas(lista, ojos, parte):
    """({ojo: vectores}, filas) de las fotos que ya vieron todos los ojos pedidos."""
    fila = {int(x["foto"]): x for x in leer_lista(DATOS / f"{lista}.csv.gz", parte)}
    por = {o: {} for o in ojos}
    for o in ojos:
        for p in sorted((CALCULOS / lista / o).glob(f"{parte}-*.npz")):
            with np.load(p) as z:
                por[o] |= {int(f): v for f, v in zip(z["foto"], z["vector"]) if int(f) in fila}
    ids = [f for f in fila if all(f in por[o] for o in ojos)]
    return {o: np.stack([por[o][f] for f in ids]) for o in ojos}, [fila[f] for f in ids]


def lugares(filas):
    red = Lugar()
    return np.concatenate([red.probabilidad([float(x["lat"]) for x in t], [float(x["lon"]) for x in t], [x["fecha"] for x in t]).astype(np.float32)
                           for t in (filas[i:i + 500] for i in range(0, len(filas), 500))])


def pesos(v, real, peso):
    """Cuanto pesa cada ojo: lo que hace mas creible la respuesta correcta."""
    if len(v) == 1:
        return {o: 1.0 for o in v}
    a, b = v
    pa, pb = puntaje_ojo(v[a], a), puntaje_ojo(v[b], b)
    x = min((min(error((x * pa + (1 - x) * pb) / t, real, peso) for t in (0.6, 1.0, 1.7)), float(x)) for x in np.linspace(0, 1, 11))[1]
    return {a: round(x, 2), b: round(1 - x, 2)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("nombre", choices=list(OJOS))
    ap.add_argument("--final", action="store_true")
    args = ap.parse_args()
    parte, bloque = "examen" if args.final else "ajuste", f"foto_{args.nombre}"
    numero = {x["nombre_cientifico"]: i for i, x in enumerate(aves())}
    v, filas = vistas("fotos_mundo", OJOS[args.nombre], parte)
    real, gente = np.array([numero[x["especie"]] for x in filas]), como_fotografia_la_gente(filas)
    nv, otras = vistas("fotos_no_aves", OJOS[args.nombre], parte)
    if not args.final:
        # con una parte alcanza para calibrar, y cabe en la memoria
        k = np.random.default_rng(0).permutation(len(filas))[:6000]
        igual = 1 / np.bincount(real[k])[real[k]]
        peso, vk = igual / igual.sum() + gente[k] / gente[k].sum(), {o: x[k] for o, x in v.items()}
        c = {"peso": pesos(vk, real[k], peso)}
        s = puntaje_foto(vk, c)
        c |= ajustar(s, lugares([filas[i] for i in k]), real[k], peso, senales_foto(s, vk), senales_foto(puntaje_foto(nv, c), nv))
        guardar(bloque, c)
        print(c)
    c = leer_calibracion(bloque)
    r, por, otros = Respuestas(c), defaultdict(list), {}
    for i in range(0, len(filas), POR_VEZ):
        t = {o: x[i:i + POR_VEZ] for o, x in v.items()}
        s = puntaje_foto(t, c)
        r.sumar(s, senales_foto(s, t), lugares(filas[i:i + POR_VEZ]))
    for i, x in enumerate(otras):
        por[x["grupo"]].append(i)
    for grupo, i in por.items():
        t = {o: x[i] for o, x in nv.items()}
        s = puntaje_foto(t, c)
        otros[grupo] = Respuestas(c).sumar(s, senales_foto(s, t))
    la, lo = (np.array([float(x[k]) for x in filas]) for k in ("lat", "lon"))
    sale = informe(r, real, gente, [x["persona"] for x in filas], la, lo, otros)
    if args.final:
        guardar_resultado(bloque, sale)


if __name__ == "__main__":
    main()
