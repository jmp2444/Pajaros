"""Calibra y mide la respuesta de sonido, con la misma cuenta que usa la app (mundo/decidir.py).

  python mundo/medir_sonido.py                calibra con las personas que no entrenaron, y las mide
  python mundo/medir_sonido.py --final        el EXAMEN: una sola vez, con todo congelado

Son dos examenes, de personas que no entrenaron ni validaron:
  parejo      hasta 3 grabaciones por especie: dice cuantas especies reconoce
  comunes     lo que la gente sube a iNaturalist, casi todo de aves comunes, sin emparejar
Lo que no es un ave son ranas, insectos y mamiferos de iNaturalist, y ruidos de casa y de calle de ESC-50.
En una grabacion suelen cantar varias aves y la persona anoto una. Por eso se cuenta tambien si esa sale en la lista "Aves en la
grabacion" de la app, que dice todas las que oye tramo por tramo, y cuantas aves trae esa lista.
Con las mismas grabaciones cuenta tambien que contesta BirdNET sin lo nuestro: su cabeza original con las mismas ventanas, el
mismo lugar y sus propios ajustes. No es la app de BirdNET: es para saber cuanto aporta lo que entrenamos.

Escribe los bloques "sonido" y "birdnet" de mundo/calibracion.json. El examen guarda primero las respuestas una por una en
mundo/calculos/examen_sonido_*.npz y despues la cuenta en mundo/resultados/sonido.json: repetir --final solo repite la cuenta.
"""
import argparse
from collections import Counter
from functools import lru_cache

import numpy as np

from calibrar import MODOS, POR_VEZ, Respuestas, ajustar, ajustar_lugar, error, guardar, guardar_resultado, informe, leer_calibracion
from comun import CALCULOS, DATOS, leer
from decidir import REDES, S, VENTANAS, con_lugar, es_ave, juntar, oir_ventanas, otra_cosa, otras_cosas, seguridad, senales
from decidir import cabeza as la_nuestra
from entrenar_oido import ENTRENA, NUM, VALIDA, cabeza_birdnet, del_examen, fecha_util, ventanas_de
from limpieza import limpiar, otras_cuentas, para_validar
from listar_sonido import persona
from lugar import Lugar
from medidas import cinco_mejores, como_graba_la_gente, intervalo, linea, medidas

NOMBRES = ("parejo", "comunes")                      # en el orden de VALIDA
# (tabla, carpeta de calculos). Todo se oye con el mismo tope de tramos que las aves; los ruidos duran 5 s
NO_AVES = [("prueba_no_aves", "prueba_no_aves_12"), ("prueba_ruido", "prueba_ruido")]


@lru_cache(maxsize=1)
def solo_birdnet():
    """La cabeza original de BirdNET escrita como la nuestra: sin Perch y sin adaptador."""
    (w, b), perch = cabeza_birdnet(), 1536
    return {"w": np.pad(w, ((0, 0), (0, perch))), "b": b, "baja": np.zeros((1, w.shape[1] + perch), np.float32),
            "baja_b": np.zeros(1, np.float32), "v": np.zeros((S, 1), np.float32)}


class Oidas:
    """Las grabaciones de una tabla que ya se oyeron, con sus vectores. Una grabacion con varias especies anotadas no cuenta."""

    def __init__(self, tabla, carpeta, filas):
        veces = Counter(x["id"] for x in filas)
        f = [x for x in filas if veces[x["id"]] == 1]
        v = {m: ventanas_de(carpeta, m, [x["id"] for x in f], VENTANAS) for m in REDES}
        hay = [i for i in range(len(f)) if all(i in v[m] for m in REDES)]
        self.faltan = [f[i]["id"] for i in set(range(len(f))) - set(hay)]
        self.filas, self.v = [f[i] for i in hay], [{m: v[m][i][0] for m in REDES} for i in hay]
        self.fuerte = [v[REDES[0]][i][1] for i in hay]
        self.real = np.array([NUM.get(x["especie"], -1) for x in self.filas])

    def en_la_lista(self, i, g, c, juntas=40):
        """{modo: (n, 2)}: si la especie anotada sale en "Aves en la grabacion", y cuantas aves salen ahi. Sale la que algun tramo
        diga con seguridad de "ave" o de "quiza", igual que en motor.py."""
        v, real, sale = self.v[i], self.real[i], {modo: np.zeros((len(self.v[i]), 2), np.int16) for modo in MODOS}
        for k in range(0, len(v), juntas):
            tanda = v[k:k + juntas]
            t = {m: np.concatenate([x[m] for x in tanda]) for m in REDES}
            s, cual = oir_ventanas(t), k + np.repeat(np.arange(len(tanda)), [len(x[REDES[0]]) for x in tanda])
            hay = es_ave(senales(s, otras_cosas(t).max(1)), c) >= c["umbral_no_ave"]
            for modo in MODOS:
                p = seguridad(con_lugar(s, g[cual] if modo == "con_lugar" else None, c), c[modo]["temperatura"])
                e, dice = p.argmax(1), hay & (p.max(1) >= c[modo]["umbral_quiza"])
                for n in range(k, k + len(tanda)):
                    lista = set(e[dice & (cual == n)].tolist())
                    sale[modo][n] = real[n] in lista, len(lista)
        return sale

    def puntajes(self, i=slice(None), juntas=40, cabeza=None, filo=None, volumen=None):
        """(puntajes sin lugar (n, especies), senales de "aqui hay un ave"). Van varias grabaciones por cuenta: es mucho
        mas rapido que recorrer la cabeza completa en la memoria por cada una. cabeza: otra distinta de la nuestra."""
        v, e, filo = self.v[i], self.fuerte[i], filo or la_nuestra().get("filo", 1.0)
        volumen = la_nuestra().get("volumen", 0.0) if volumen is None else volumen
        s, otra = np.zeros((len(v), S), np.float32), np.zeros(len(v))
        for k in range(0, len(v), juntas):
            t = {m: np.concatenate([x[m] for x in v[k:k + juntas]]) for m in REDES}
            corte = np.cumsum([len(x[REDES[0]]) for x in v[k:k + juntas]])[:-1]
            for n, (p, o) in enumerate(zip(np.split(oir_ventanas(t, cabeza), corte), np.split(otras_cosas(t), corte)), k):
                s[n], otra[n] = juntar(p, filo, e[n], volumen), otra_cosa(o)
        return s, senales(s, otra)


def lugares(filas):
    g = np.full((len(filas), S), np.nan, np.float32)
    la, lo = coordenadas(filas)
    ok, red = np.flatnonzero(~np.isnan(la) & ~np.isnan(lo)), Lugar()
    for i in range(0, len(ok), 500):
        k = ok[i:i + 500]
        g[k] = red.probabilidad(la[k], lo[k], [fecha_util(filas[j]["fecha"]) for j in k])
    return g


def coordenadas(filas):
    return tuple(np.array([float(x[k] or "nan") for x in filas]) for k in ("lat", "lon"))


@lru_cache(maxsize=1)
def repetidas():
    """Las del examen que no cuentan: la segunda vez que alguien subio el mismo audio, y las dos si les puso especies distintas."""
    fuera = set()
    for x in leer(DATOS / "audios_repetidos.csv"):
        fuera |= {x["otro_id"]} if x["especie"] == x["otra_especie"] and x["otro_es"] == "examen" else {x["id"], x["otro_id"]}
    return fuera


def las_de(tabla, parte):
    f = [x for x in leer(DATOS / f"{tabla}.csv") if x["parte"] == parte]
    if parte == "examen":
        return [x for x in f if x["id"] not in repetidas()]
    return limpiar([x for x in f if para_validar(x["autor"])], del_examen())


def calibrar():
    """Con las personas de ajuste que no entrenaron: las especies pesan igual y ademas cuenta como graba la gente."""
    aves = [Oidas(t, c, las_de(t, p)) for t, p, c in VALIDA]
    ruido = [Oidas(t, c, [x for x in leer(DATOS / f"{t}.csv") if x["parte"] == "ajuste"]) for t, c in NO_AVES]
    s, si = zip(*[a.puntajes() for a in aves])
    no = [r.puntajes()[1] for r in ruido]
    real, n = np.concatenate([a.real for a in aves]), len(aves[0].filas)
    peso = np.r_[1 / np.bincount(real[:n])[real[:n]], np.ones(len(real) - n)]
    peso = np.r_[peso[:n] / peso[:n].sum(), peso[n:] / max(len(real) - n, 1)]
    todo = lambda q: {k: np.concatenate([x[k] for x in q]) for k in q[0]}
    print(f"calibra con {[len(a.filas) for a in aves]} grabaciones de aves y {[len(r.filas) for r in ruido]} de otras cosas")
    s, g = np.concatenate(s), lugares([x for a in aves for x in a.filas])
    c = {"ventanas": VENTANAS, "filo": la_nuestra().get("filo", 1.0), "volumen": la_nuestra().get("volumen", 0.0)} | ajustar(s, g, real, peso, todo(si), todo(no))
    guardar("sonido", c)
    print(c)
    mejor = None
    for filo, volumen in ((0.5, 0.0), (1.0, 0.0), (1.0, 0.35), (2.0, 0.0), (2.0, 0.35)):
        s = np.concatenate([a.puntajes(cabeza=solo_birdnet(), filo=filo, volumen=volumen)[0] for a in aves])
        c = {"filo": filo, "volumen": volumen} | ajustar_lugar(s, g, real, peso)
        e = min(error(con_lugar(s, g, c) / t, real, peso) for t in (0.7, 0.85, 1.0, 1.2))
        mejor = min(mejor or (e, c), (e, c), key=lambda t: t[0])
    guardar("birdnet", mejor[1])


def revisar(examen):
    """El examen no empieza si algo de lo que entreno es de una persona o de un pajaro que esta en el."""
    with np.load(CALCULOS / "oido.npz") as z:
        ids = set(z["entreno"].astype(str).tolist())
    filas = list({x["id"]: x for t, _, _ in ENTRENA for x in leer(DATOS / f"{t}.csv") if x["id"] in ids}.values())
    malas = len(ids) - len([x for x in limpiar(filas, examen) if persona(x["autor"]) not in otras_cuentas()])
    if malas:
        raise SystemExit(f"{malas} grabaciones con que se entreno se parecen a algo del examen: hay que entrenar otra vez")


def contestar(oidas, c, c_solo):
    """Las respuestas de una tabla: las nuestras y las de BirdNET sin lo nuestro."""
    r = Respuestas(c)
    for i in range(0, len(oidas.filas), POR_VEZ):
        j = slice(i, i + POR_VEZ)
        g = lugares(oidas.filas[j])
        r.sumar(*oidas.puntajes(j), g)
        r.partes[-1] |= {"lista_" + modo: x for modo, x in oidas.en_la_lista(j, g, c).items()}
        s = oidas.puntajes(j, cabeza=solo_birdnet(), filo=c_solo["filo"], volumen=c_solo["volumen"])[0]
        for modo in MODOS:
            r.partes[-1]["birdnet_" + modo] = cinco_mejores(con_lugar(s, g if modo == "con_lugar" else None, c_solo))
    return r


def contar(r, oidas, otros):
    f, gente = oidas.filas, como_graba_la_gente(oidas.filas)
    quien, real = [persona(x["autor"]) for x in f], oidas.real
    sale = informe(r, real, gente, quien, *coordenadas(f), otros)
    igual = 1 / np.bincount(real)[real]
    for modo in MODOS:
        esta, cuantas = r["lista_" + modo].T
        sale[modo]["en_la_lista"] = {"por_especie": np.average(esta, weights=igual), "gente": np.average(esta, weights=gente), "simple": esta.mean(),
                                     "ic95": intervalo(esta, quien), "aves_por_lista": cuantas.mean()}
        print("    la anotada sale entre las aves que oye en la grabacion, {}: por especie {por_especie:.1%}, gente {gente:.1%}, simple {simple:.1%}; "
              "la lista trae {aves_por_lista:.1f} aves en promedio".format(modo.replace("_", " "), **sale[modo]["en_la_lista"]))
        otro = r["birdnet_" + modo]
        m = sale["birdnet_" + modo] = medidas(otro, real, gente)
        mas = (r[modo][:, 0] == real) * 1.0 - (otro[:, 0] == real)
        m["le_ganamos_ic95"] = {k: intervalo(mas, quien, w) for k, w in (("por_especie", igual), ("gente", gente), ("simple", None))}
        print(linea(f"BirdNET sin lo nuestro, {modo.replace('_', ' ')}", m))
        print("    le ganamos (sin contar rechazos) entre " + "; ".join(f"{k.replace('_', ' ')} {a:+.1%} y {b:+.1%}" for k, (a, b) in m["le_ganamos_ic95"].items()))
    return sale


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--final", action="store_true")
    args = ap.parse_args()
    if args.final:
        revisar([x for x in del_examen() if x["parte"] == "examen"])
    else:
        calibrar()
    c, c_solo, todo, otros = leer_calibracion("sonido"), leer_calibracion("birdnet"), {}, {}
    for t, carpeta in NO_AVES:
        o = Oidas(t, carpeta, [x for x in leer(DATOS / f"{t}.csv") if x["parte"] == ("examen" if args.final else "ajuste")])
        otros[t] = Respuestas(c).sumar(*o.puntajes())
    for nombre, (t, parte, carpeta) in zip(NOMBRES, VALIDA):
        o = Oidas(t, f"{t}_12", las_de(t, "examen")) if args.final else Oidas(t, carpeta, las_de(t, parte))
        print(f"\n{nombre}: {len(o.filas)} grabaciones; {len(o.faltan)} no se pudieron abrir o no se han oido")
        ruta = CALCULOS / f"examen_sonido_{nombre}.npz"
        if args.final and len(o.faltan) > 0.01 * len(o.filas):
            raise SystemExit(f"Falta oir parte del examen: {o.faltan[:10]}")
        if args.final and ruta.exists():
            r = Respuestas.abrir(ruta, c, [x["id"] for x in o.filas])
        else:
            r = contestar(o, c, c_solo)
            if args.final:
                r.guardar(ruta, [x["id"] for x in o.filas])
        todo[nombre] = contar(r, o, otros if nombre == "parejo" else {}) | {"sin_abrir": len(o.faltan)}
    if args.final:
        guardar_resultado("sonido", todo)


if __name__ == "__main__":
    main()
