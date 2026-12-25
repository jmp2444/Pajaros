"""Calibra y mide la respuesta de foto, con la misma cuenta que usa la app (mundo/decidir.py).

  python mundo/medir_foto.py                calibra con las fotos de ajuste
  python mundo/medir_foto.py --final        el EXAMEN: una sola vez, con todo congelado

Las fotos de ajuste y de examen son de personas distintas y se tomaron desde marzo de 2026. Las tomadas desde agosto se
cuentan ademas aparte: la red base se publico el 31 de julio y no las pudo ver. Las que no son aves salen de COCO y de
otros grupos de iNaturalist. Escribe el bloque "foto" de mundo/calibracion.json. El examen guarda primero las respuestas en
mundo/calculos/examen_foto.npz y despues la cuenta en mundo/resultados/foto.json: repetir --final solo repite la cuenta.
"""
import argparse
from collections import defaultdict

import numpy as np

from calibrar import MODOS, POR_VEZ, Respuestas, ajustar, guardar, guardar_resultado, informe, leer_calibracion
from comun import CALCULOS, DATOS, aves
from decidir import puntaje_foto, senales_foto
from entrenar_ojo import LISTAS
from fotos import leer_lista
from limpieza import limpiar
from lugar import Lugar
from medidas import como_fotografia_la_gente, linea, medidas
from ojo import NOMBRE


def vistas(lista, parte):
    """(vectores del centro, vectores del recorte, filas) de las fotos que ya se miraron con recorte."""
    f = leer_lista(DATOS / f"{lista}.csv.gz", parte)
    if lista == "fotos_mundo" and parte != "examen":
        f = limpiar(f, leer_lista(parte="examen"))
    fila, centro, recorte, filas = {int(x["foto"]): x for x in f}, [], [], []
    for p in sorted((CALCULOS / lista / NOMBRE).glob(f"{parte}-*.npz")):
        with np.load(p) as z:
            if "recorte" in z:
                k = [i for i, f in enumerate(z["foto"]) if int(f) in fila]
                filas += [fila.pop(int(f)) for f in z["foto"][k]]
                centro.append(z["vector"][k])
                recorte.append(z["recorte"][k])
    return np.concatenate(centro), np.concatenate(recorte), filas


def lugares(filas):
    red = Lugar()
    return np.concatenate([red.probabilidad([float(x["lat"]) for x in t], [float(x["lon"]) for x in t], [x["fecha"] for x in t]).astype(np.float32)
                           for t in (filas[i:i + 500] for i in range(0, len(filas), 500))])


def revisar(examen):
    """El examen no empieza si algo de lo que entreno es de una persona o de un pajaro que esta en el."""
    with np.load(CALCULOS / "ojo.npz") as z:
        ids = set(z["entreno"].tolist())
    filas = [x for lista in LISTAS for x in leer_lista(DATOS / f"{lista}.csv.gz", "entrena") if int(x["foto"]) in ids]
    malas = len(ids) - len({x["foto"] for x in limpiar(filas, examen)})
    if malas:
        raise SystemExit(f"{malas} fotos con que se entreno se parecen a algo del examen: hay que entrenar otra vez")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--final", action="store_true")
    args = ap.parse_args()
    parte = "examen" if args.final else "ajuste"
    if args.final:
        revisar(leer_lista(parte="examen"))
    numero = {x["nombre_cientifico"]: i for i, x in enumerate(aves())}
    a, b, filas = vistas("fotos_mundo", parte)
    real, gente = np.array([numero[x["especie"]] for x in filas]), como_fotografia_la_gente(filas)
    na, nb, otras = vistas("fotos_no_aves", parte)
    if not args.final:
        # con una parte alcanza para calibrar, y cabe en la memoria
        k = np.random.default_rng(0).permutation(len(filas))[:6000]
        igual = 1 / np.bincount(real[k])[real[k]]
        s, ave = puntaje_foto(a[k], b[k])
        guardar("foto", ajustar(s, lugares([filas[i] for i in k]), real[k], igual / igual.sum() + gente[k] / gente[k].sum(),
                                senales_foto(s, ave), senales_foto(*puntaje_foto(na, nb))))
    c = leer_calibracion("foto")
    print(c)
    ids, ruta, por, otros = [x["foto"] for x in filas], CALCULOS / "examen_foto.npz", defaultdict(list), {}
    if args.final and ruta.exists():
        r = Respuestas.abrir(ruta, c, ids)
    else:
        r = Respuestas(c)
        for i in range(0, len(filas), POR_VEZ):
            j = slice(i, i + POR_VEZ)
            s, ave = puntaje_foto(a[j], b[j])
            r.sumar(s, senales_foto(s, ave), lugares(filas[j]))
        if args.final:
            r.guardar(ruta, ids)
    for i, x in enumerate(otras):
        por[x["grupo"]].append(i)
    for grupo, i in por.items():
        s, ave = puntaje_foto(na[i], nb[i])
        otros[grupo] = Respuestas(c).sumar(s, senales_foto(s, ave))
    la, lo = (np.array([float(x[k]) for x in filas]) for k in ("lat", "lon"))
    sale = informe(r, real, gente, [x["persona"] for x in filas], la, lo, otros)
    nadie = np.array([x["fecha"] >= "2026-08" for x in filas])
    for modo in MODOS:
        sale[modo]["desde_agosto"] = medidas(r[modo][nadie], real[nadie], gente[nadie]) | {"muestras": int(nadie.sum())}
        print("    " + linea(f"solo desde agosto, {modo.replace('_', ' ')} (n {nadie.sum()})", sale[modo]["desde_agosto"]))
    if args.final:
        guardar_resultado("foto", sale)


if __name__ == "__main__":
    main()
