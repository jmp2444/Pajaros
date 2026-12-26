"""Calibra y mide la respuesta de foto, con la misma cuenta que usa la app (mundo/decidir.py).

  python mundo/medir_foto.py                     calibra con las fotos de ajuste, y las mide
  python mundo/medir_foto.py --grande            lo mismo con los dos ojos juntos, como en el computador
  python mundo/medir_foto.py [--grande] --final  el EXAMEN: una sola vez, con todo congelado

Las fotos de ajuste y de examen son de personas distintas y se tomaron desde marzo de 2026. Las tomadas desde agosto se
cuentan ademas aparte: la red mediana se publico el 31 de julio y no las pudo ver. Las que no son aves salen de COCO y de
otros grupos de iNaturalist. Un segundo examen, "raras", tiene las especies que al primero no le tocaron: ahi quien aporta la
foto puede haber entrenado con otras especies, pero con ninguna foto de esa.
Con --grande cuenta tambien que contesta BioCLIP 2.5 sin lo nuestro: la especie cuyo nombre se parece mas a la foto, mirando la
foto entera y nuestro recorte. Es para saber cuanto aporta lo que entrenamos.
Escribe el bloque "foto" o "foto_grande" (y "bioclip") de mundo/calibracion.json. El examen guarda primero las respuestas en
mundo/calculos/examen_foto*.npz y despues la cuenta en mundo/resultados/: repetir --final solo repite la cuenta.
"""
import argparse
from collections import defaultdict

import numpy as np

from calibrar import MODOS, POR_VEZ, Respuestas, ajustar, ajustar_comun, ajustar_lugar, error, guardar, guardar_resultado, informe, leer_calibracion
from comun import CALCULOS, DATOS, aves
from decidir import CABEZAS_FOTO, RECORTE, con_el_grande, con_lugar, huella, puntaje_foto, senales_foto
from entrenar_ojo import LISTAS, nombres
from fotos import leer_lista
from limpieza import fotos_limpias
from lugar import Lugar
from medidas import cinco_mejores, como_fotografia_la_gente, intervalo, linea, medidas
from ojo import NOMBRE, normalizar

CALIBRAN = 5000              # fotos de ajuste para calibrar: alcanzan, y sus puntajes caben en la memoria


def una_por_observacion(filas):
    """La primera foto de cada ave que alguien vio: dos del mismo rato son casi la misma prueba."""
    ya, sale = set(), []
    for x in filas:
        cual = tuple(x[k] for k in ("especie", "persona", "fecha", "lat", "lon"))
        if cual not in ya:
            ya.add(cual)
            sale.append(x)
    return sale


class Vistas:
    """Las fotos de una lista que ya miraron todos esos ojos, con recorte: sus filas y los vectores de cada ojo."""

    def __init__(self, lista, parte, redes):
        f = leer_lista(DATOS / f"{lista}.csv.gz", parte)
        if lista == "fotos_mundo" and parte != "examen":
            f = fotos_limpias(f, parte)
        if parte == "examen" and lista != "fotos_no_aves":
            f = una_por_observacion(f)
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

    def solo_nombres(self, j):
        """BioCLIP sin lo nuestro: que tanto se parece la foto al nombre de cada especie, en la escala con que el aprendio (100)."""
        t = nombres().numpy()
        return 100 * sum(peso * (normalizar(q[j], "grande") @ t.T) for peso, q in zip((1 - RECORTE, RECORTE), self.v["grande"]))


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


def contar(v, c, otros, ruta=None, c_solo=None):
    """Contesta las fotos de v y cuenta. ruta: donde quedan las respuestas, si es un examen; si ya existe, no contesta otra vez.
    c_solo: los ajustes de BioCLIP sin lo nuestro, si esta el ojo grande."""
    filas, numero = v.filas, {x["nombre_cientifico"]: i for i, x in enumerate(aves())}
    print(f"\n{len(filas)} fotos; {v.faltan} no se pudieron abrir o no se han mirado")
    ids, real, gente = [x["foto"] for x in filas], np.array([numero[x["especie"]] for x in filas]), como_fotografia_la_gente(filas)
    if ruta and ruta.exists():
        r = Respuestas.abrir(ruta, c, ids)
    else:
        r = Respuestas(c)
        for i in range(0, len(filas), POR_VEZ):
            j = np.arange(i, min(i + POR_VEZ, len(filas)))
            g = lugares([filas[t] for t in j])
            r.sumar(*v.puntajes(j, c), g)
            if c_solo:
                s = v.solo_nombres(j)
                r.partes[-1] |= {"bioclip_" + modo: cinco_mejores(con_lugar(s, g if modo == "con_lugar" else None, c_solo)) for modo in MODOS}
        if ruta:
            r.guardar(ruta, ids)
    la, lo, quien = *(np.array([float(x[k]) for x in filas]) for k in ("lat", "lon")), np.array([x["persona"] for x in filas])
    sale = informe(r, real, gente, quien, la, lo, otros) | {"sin_abrir": v.faltan}
    nadie, igual = np.array([x["fecha"] >= "2026-08" for x in filas]), 1 / np.bincount(real)[real]
    gente_nadie = como_fotografia_la_gente([x for x, si in zip(filas, nadie) if si])      # los pesos son de las que hay, no de todas
    for modo in MODOS:
        cinco = r.contestadas(modo)[nadie]
        m = sale[modo]["desde_agosto"] = medidas(cinco, real[nadie], gente_nadie)
        m["ic95"] = {k: intervalo(cinco[:, 0] == real[nadie], quien[nadie], w) for k, w in (
            ("por_especie", 1 / np.bincount(real[nadie])[real[nadie]]), ("gente", gente_nadie))}
        print("    " + linea(f"solo desde agosto, {modo.replace('_', ' ')} (n {nadie.sum()})", m))
        if c_solo:
            otro = r["bioclip_" + modo]
            m = sale["bioclip_" + modo] = medidas(otro, real, gente)
            mas = (r[modo][:, 0] == real) * 1.0 - (otro[:, 0] == real)
            m["le_ganamos_ic95"] = {k: intervalo(mas, quien, w) for k, w in (("por_especie", igual), ("gente", gente))}
            print("    " + linea(f"BioCLIP sin lo nuestro, {modo.replace('_', ' ')}", m))
            print("    le ganamos (sin contar rechazos) entre " + "; ".join(f"{k.replace('_', ' ')} {a:+.1%} y {b:+.1%}" for k, (a, b) in m["le_ganamos_ic95"].items()))
    return sale


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--grande", action="store_true", help="los dos ojos juntos")
    ap.add_argument("--final", action="store_true")
    args = ap.parse_args()
    redes, bloque, parte = (NOMBRE, "grande") if args.grande else (NOMBRE,), "foto_grande" if args.grande else "foto", "examen" if args.final else "ajuste"
    cabeza = huella(*(CABEZAS_FOTO[red] for red in redes))
    if args.final:
        for red in redes:
            revisar(red)
    v, no = Vistas("fotos_mundo", parte, redes), Vistas("fotos_no_aves", parte, (NOMBRE,))
    if args.final:                                   # antes de contestar la primera: el examen no puede quedar a medias
        raras = Vistas("fotos_raras", parte, redes)
        for nombre, x in (("fotos_mundo", v), ("fotos_raras", raras), ("fotos_no_aves", no)):
            if x.faltan > 0.01 * len(x.filas):
                raise SystemExit(f"Falta mirar parte de {nombre}: {x.faltan} fotos")
    else:
        filas, numero = v.filas, {x["nombre_cientifico"]: i for i, x in enumerate(aves())}
        real, gente = np.array([numero[x["especie"]] for x in filas]), como_fotografia_la_gente(filas)
        k = np.random.default_rng(0).permutation(len(filas))[:CALIBRAN]
        igual = 1 / np.bincount(real[k])[real[k]]
        peso = igual / igual.sum() + gente[k] / gente[k].sum()
        c = {"peso_grande": escoger_mezcla(v, k, real[k], peso)} if args.grande else {}
        (s, si), g = v.puntajes(k, c), lugares([filas[i] for i in k])
        guardar(bloque, {"cabeza": cabeza} | c | ajustar(s, g, real[k], peso, si, no.puntajes(slice(None))[1], comun=True))
        if args.grande:
            s = v.solo_nombres(k)
            guardar("bioclip", ajustar_lugar(s, g, real[k], peso) | {"comun_peso": ajustar_comun(s, real[k], peso)})
        del s, g
    c, c_solo = leer_calibracion(bloque, cabeza), leer_calibracion("bioclip") if args.grande else None
    print(c)
    # si hay un ave o no lo decide siempre el ojo mediano: con el grande lo que no es ave da lo mismo
    por, otros = defaultdict(list), {}
    for i, x in enumerate(() if args.grande else no.filas):
        por[x["grupo"]].append(i)
    for grupo, i in por.items():
        otros[grupo] = Respuestas(c).sumar(*no.puntajes(np.array(i)))
    if not args.final:
        contar(v, c, otros, c_solo=c_solo)
        return
    sale = contar(v, c, otros, CALCULOS / f"examen_{bloque}.npz", c_solo)
    sale["raras"] = contar(raras, c, {}, CALCULOS / f"examen_{bloque}_raras.npz", c_solo)
    guardar_resultado(bloque, sale)


if __name__ == "__main__":
    main()
