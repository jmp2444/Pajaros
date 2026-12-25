"""Calibra y mide la respuesta de foto, con la misma cuenta que usa la app (mundo/decidir.py).

  python mundo/medir_foto.py                     calibra con las fotos de ajuste, y las mide
  python mundo/medir_foto.py --grande            lo mismo con los dos ojos juntos, como en el computador
  python mundo/medir_foto.py [--grande] --final  el EXAMEN: una sola vez, con todo congelado

Las fotos de ajuste y de examen son de personas distintas y se tomaron desde marzo de 2026. Las tomadas desde agosto se
cuentan ademas aparte: la red mediana se publico el 31 de julio y no las pudo ver. Las que no son aves salen de COCO y de
otros grupos de iNaturalist. Un segundo examen, "raras", tiene las especies que al primero no le tocaron: ahi quien aporta la
foto puede haber entrenado con otras especies, pero con ninguna foto de esa.
Escribe el bloque "foto" o "foto_grande" de mundo/calibracion.json. El examen guarda primero las respuestas en
mundo/calculos/examen_foto*.npz y despues la cuenta en mundo/resultados/: repetir --final solo repite la cuenta.
"""
import argparse
from collections import defaultdict

import numpy as np

from calibrar import MODOS, POR_VEZ, Respuestas, ajustar, error, guardar, guardar_resultado, informe, leer_calibracion
from comun import CALCULOS, DATOS, aves
from decidir import CABEZAS_FOTO, con_el_grande, con_lugar, puntaje_foto, senales_foto
from entrenar_ojo import LISTAS
from fotos import leer_lista
from limpieza import fotos_limpias
from lugar import Lugar
from medidas import como_fotografia_la_gente, linea, medidas
from ojo import NOMBRE

CALIBRAN = 5000              # fotos de ajuste para calibrar: alcanzan, y sus puntajes caben en la memoria


class Vistas:
    """Las fotos de una lista que ya miraron todos esos ojos, con recorte: sus filas y los vectores de cada ojo."""

    def __init__(self, lista, parte, redes):
        f = leer_lista(DATOS / f"{lista}.csv.gz", parte)
        if lista == "fotos_mundo" and parte != "examen":
            f = fotos_limpias(f, parte)
        v = {}
        for red in redes:
            ids, partes = [], ([], [])
            for p in sorted((CALCULOS / lista / red).glob(f"{parte}-*.npz")):
                with np.load(p) as z:
                    if "recorte" in z:
                        ids += z["foto"].tolist()
                        partes[0].append(z["vector"])
                        partes[1].append(z["recorte"])
            v[red] = dict(zip(ids, range(len(ids)))), [np.concatenate(q) for q in partes]
        self.filas = [x for x in f if all(int(x["foto"]) in v[r][0] for r in redes)]
        self.faltan = len(f) - len(self.filas)
        self.v = {r: [q[[donde[int(x["foto"])] for x in self.filas]] for q in vec] for r, (donde, vec) in v.items()}

    def puntajes(self, j, c=None):
        """(puntaje sin lugar, senales de "aqui hay un ave") de las fotos j. c: la calibracion, si van los dos ojos."""
        a, b = (q[j] for q in self.v[NOMBRE])
        s = puntaje_foto(a, b)
        senal = senales_foto(a, b, s)
        return s if c is None or "grande" not in self.v else con_el_grande(s, self.grande(j), c), senal

    def grande(self, j):
        return puntaje_foto(*(q[j] for q in self.v["grande"]), "grande")


def lugares(filas):
    red = Lugar()
    return np.concatenate([red.probabilidad([float(x["lat"]) for x in t], [float(x["lon"]) for x in t], [x["fecha"] for x in t]).astype(np.float32)
                           for t in (filas[i:i + 500] for i in range(0, len(filas), 500))])


def escoger_mezcla(v, k, real, peso):
    """Cuanto pesa el ojo grande: lo que deja menos error, sumando sin lugar y con lugar. Se mira solo entre las 500
    especies que pelean cada respuesta, y la correcta."""
    partes = []
    for i in range(0, len(k), POR_VEZ):
        j, y = k[i:i + POR_VEZ], real[i:i + POR_VEZ]
        a, b, g = v.puntajes(j)[0], v.grande(j), lugares([v.filas[t] for t in j])
        q = np.argpartition(-(a + b), 500, 1)[:, :500]
        falta = ~(q == y[:, None]).any(1)
        q[falta, -1] = y[falta]
        partes.append([np.take_along_axis(x, q, 1) for x in (a, b, g)] + [(q == y[:, None]).argmax(1)])
    a, b, g, y = (np.concatenate(x) for x in zip(*partes))
    lugar = [{"lugar_peso": w, "lugar_piso": 1e-4, "lugar_desconocida": 0.02} for w in (0.5, 0.8, 1.1)]

    def vale(p):
        s = con_el_grande(a, b, {"peso_grande": p})
        return sum(min(error(con_lugar(s, q, c) / t, y, peso) for c in lugar for t in (0.7, 1.0, 1.4)) for q in (None, g))
    notas = {p: round(vale(p), 4) for p in (0.0, 0.2, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0)}
    print("error segun lo que pese el ojo grande:", notas)
    return min(notas, key=notas.get)


def revisar(red):
    """El examen no empieza si algo de lo que entreno se parece a lo que hay en los examenes."""
    with np.load(CABEZAS_FOTO[red]) as z:
        ids = set(z["entreno"].tolist())
    filas = [x for lista in LISTAS for x in leer_lista(DATOS / f"{lista}.csv.gz", "entrena") if int(x["foto"]) in ids]
    malas = len(ids) - len({x["foto"] for x in fotos_limpias(filas)})
    if malas:
        raise SystemExit(f"{malas} fotos con que se entreno se parecen a algo del examen: hay que entrenar otra vez")


def contar(v, c, otros, ruta=None):
    """Contesta las fotos de v y cuenta. ruta: donde quedan las respuestas, si es un examen; si ya existe, no contesta otra vez."""
    filas, numero = v.filas, {x["nombre_cientifico"]: i for i, x in enumerate(aves())}
    print(f"\n{len(filas)} fotos; {v.faltan} no se pudieron abrir o no se han mirado")
    if ruta and v.faltan > 0.01 * len(filas):
        raise SystemExit("Falta mirar parte del examen")
    ids, real, gente = [x["foto"] for x in filas], np.array([numero[x["especie"]] for x in filas]), como_fotografia_la_gente(filas)
    if ruta and ruta.exists():
        r = Respuestas.abrir(ruta, c, ids)
    else:
        r = Respuestas(c)
        for i in range(0, len(filas), POR_VEZ):
            j = np.arange(i, min(i + POR_VEZ, len(filas)))
            r.sumar(*v.puntajes(j, c), lugares([filas[t] for t in j]))
        if ruta:
            r.guardar(ruta, ids)
    la, lo = (np.array([float(x[k]) for x in filas]) for k in ("lat", "lon"))
    sale = informe(r, real, gente, [x["persona"] for x in filas], la, lo, otros) | {"sin_abrir": v.faltan}
    nadie = np.array([x["fecha"] >= "2026-08" for x in filas])
    for modo in MODOS:
        sale[modo]["desde_agosto"] = medidas(r[modo][nadie], real[nadie], gente[nadie])
        print("    " + linea(f"solo desde agosto, {modo.replace('_', ' ')} (n {nadie.sum()})", sale[modo]["desde_agosto"]))
    return sale


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--grande", action="store_true", help="los dos ojos juntos")
    ap.add_argument("--final", action="store_true")
    args = ap.parse_args()
    redes, bloque, parte = (NOMBRE, "grande") if args.grande else (NOMBRE,), "foto_grande" if args.grande else "foto", "examen" if args.final else "ajuste"
    if args.final:
        for red in redes:
            revisar(red)
    v, no = Vistas("fotos_mundo", parte, redes), Vistas("fotos_no_aves", parte, (NOMBRE,))
    if not args.final:
        filas, numero = v.filas, {x["nombre_cientifico"]: i for i, x in enumerate(aves())}
        real, gente = np.array([numero[x["especie"]] for x in filas]), como_fotografia_la_gente(filas)
        k = np.random.default_rng(0).permutation(len(filas))[:CALIBRAN]
        igual = 1 / np.bincount(real[k])[real[k]]
        peso = igual / igual.sum() + gente[k] / gente[k].sum()
        c = {"peso_grande": escoger_mezcla(v, k, real[k], peso)} if args.grande else {}
        s, si = v.puntajes(k, c)
        guardar(bloque, c | ajustar(s, lugares([filas[i] for i in k]), real[k], peso, si, no.puntajes(slice(None))[1]))
        del s
    c = leer_calibracion(bloque)
    print(c)
    # si hay un ave o no lo decide siempre el ojo mediano: con el grande lo que no es ave da lo mismo
    por, otros = defaultdict(list), {}
    for i, x in enumerate(() if args.grande else no.filas):
        por[x["grupo"]].append(i)
    for grupo, i in por.items():
        otros[grupo] = Respuestas(c).sumar(*no.puntajes(np.array(i)))
    if not args.final:
        contar(v, c, otros)
        return
    sale = contar(v, c, otros, CALCULOS / f"examen_{bloque}.npz")
    sale["raras"] = contar(Vistas("fotos_raras", parte, redes), c, {}, CALCULOS / f"examen_{bloque}_raras.npz")
    guardar_resultado(bloque, sale)


if __name__ == "__main__":
    main()
