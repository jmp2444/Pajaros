"""Calibra y mide la respuesta de sonido, con la misma cuenta que usa la app (mundo/decidir.py).

  python mundo/medir_sonido.py                calibra con las personas que no entrenaron
  python mundo/medir_sonido.py --final        el EXAMEN: una sola vez, con todo congelado

Lo que no es un ave son ranas, insectos y mamiferos de iNaturalist, y ruidos de casa y de calle de ESC-50.
Con las mismas grabaciones cuenta tambien que haria BirdNET solo, tal como lo publicaron, con el mismo lugar.
Escribe los bloques "sonido" y "birdnet_solo" de mundo/calibracion.json. El examen deja mundo/resultados/sonido.json.
"""
import argparse
from functools import lru_cache

import numpy as np

from calibrar import POR_VEZ, Respuestas, ajustar, ajustar_lugar, guardar, guardar_resultado, informe, leer_calibracion
from comun import DATOS, leer
from decidir import REDES, S, VENTANAS, con_lugar, juntar, oir_ventanas, otra_cosa, otras_cosas, senales
from decidir import cabeza as la_nuestra
from entrenar_oido import NUM, VALIDA, cabeza_birdnet, fecha_util, ventanas_de
from limpieza import para_validar
from lugar import Lugar
from medidas import cinco_mejores, como_graba_la_gente, linea, medidas

NO_AVES = ("prueba_no_aves", "prueba_ruido")


@lru_cache(maxsize=1)
def birdnet_solo():
    """La cabeza original de BirdNET escrita como la nuestra: sin Perch y sin adaptador."""
    (w, b), perch = cabeza_birdnet(), 1536
    return {"w": np.pad(w, ((0, 0), (0, perch))), "b": b, "baja": np.zeros((1, w.shape[1] + perch), np.float32),
            "baja_b": np.zeros(1, np.float32), "v": np.zeros((S, 1), np.float32)}


class Oidas:
    """Las grabaciones de una tabla que ya se oyeron, con sus vectores."""

    def __init__(self, tabla, carpeta, sirve):
        f = [x for x in leer(DATOS / f"{tabla}.csv") if sirve(x)]
        v = {m: ventanas_de(carpeta, m, [x["id"] for x in f], VENTANAS) for m in REDES}
        hay = [i for i in range(len(f)) if all(i in v[m] for m in REDES)]
        self.filas, self.v = [f[i] for i in hay], [{m: v[m][i] for m in REDES} for i in hay]

    def puntajes(self, i=slice(None), juntas=40, cabeza=None):
        """(puntajes sin lugar (n, especies), senales de "aqui hay un ave"). Van varias grabaciones por cuenta: es mucho
        mas rapido que recorrer la cabeza completa en la memoria por cada una. cabeza: otra distinta de la nuestra."""
        v, filo = self.v[i], (cabeza or la_nuestra()).get("filo", 1.0)
        s, otra = np.zeros((len(v), S), np.float32), np.zeros(len(v))
        for k in range(0, len(v), juntas):
            t = {m: np.concatenate([x[m] for x in v[k:k + juntas]]) for m in REDES}
            corte = np.cumsum([len(x[REDES[0]]) for x in v[k:k + juntas]])[:-1]
            for n, (p, o) in enumerate(zip(np.split(oir_ventanas(t, cabeza), corte), np.split(otras_cosas(t), corte)), k):
                s[n], otra[n] = juntar(p, filo), otra_cosa(o)
        return s, senales(s, otra)


def lugares(filas):
    g = np.full((len(filas), S), np.nan, np.float32)
    la, lo = (np.array([float(x[k] or "nan") for x in filas]) for k in ("lat", "lon"))
    ok, red = np.flatnonzero(~np.isnan(la) & ~np.isnan(lo)), Lugar()
    for i in range(0, len(ok), 500):
        k = ok[i:i + 500]
        g[k] = red.probabilidad(la[k], lo[k], [fecha_util(filas[j]["fecha"]) for j in k])
    return g


def calibrar():
    """Con las personas de ajuste que no entrenaron: las especies pesan igual y ademas cuenta como graba la gente."""
    aves = [Oidas(t, c, lambda x: x["parte"] == p and para_validar(x["autor"])) for t, p, c in VALIDA]
    ruido = [Oidas(t, t, lambda x: x["parte"] == "ajuste") for t in NO_AVES]
    s, si = zip(*[a.puntajes() for a in aves])
    no = [r.puntajes()[1] for r in ruido]
    filas = [x for a in aves for x in a.filas]
    real = np.array([NUM[x["especie"]] for x in filas])
    n = len(aves[0].filas)
    peso = np.r_[1 / np.bincount(real[:n])[real[:n]], np.ones(len(filas) - n)]
    peso = np.r_[peso[:n] / peso[:n].sum(), peso[n:] / max(len(filas) - n, 1)]
    todo = lambda q: {k: np.concatenate([x[k] for x in q]) for k in q[0]}
    print(f"calibra con {[len(a.filas) for a in aves]} grabaciones de aves y {[len(r.filas) for r in ruido]} de otras cosas")
    s, g = np.concatenate(s), lugares(filas)
    c = {"ventanas": VENTANAS, "filo": la_nuestra().get("filo", 1.0)} | ajustar(s, g, real, peso, todo(si), todo(no))
    guardar("sonido", c)
    print(c)
    s = np.concatenate([a.puntajes(cabeza=birdnet_solo())[0] for a in aves])
    guardar("birdnet_solo", ajustar_lugar(s, g, real, peso))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--final", action="store_true")
    args = ap.parse_args()
    if not args.final:
        calibrar()
    c, parte = leer_calibracion("sonido"), "examen" if args.final else "ajuste"
    aves = Oidas("prueba_sonido", "prueba_sonido_12", lambda x: x["parte"] == parte and (args.final or para_validar(x["autor"])))
    r, otros, solo, c_solo = Respuestas(c), {}, {"sin_lugar": [], "con_lugar": []}, leer_calibracion("birdnet_solo")
    for i in range(0, len(aves.filas), POR_VEZ):
        j = slice(i, i + POR_VEZ)
        g = lugares(aves.filas[j])
        r.sumar(*aves.puntajes(j), g)
        s = aves.puntajes(j, cabeza=birdnet_solo())[0]
        for modo in solo:
            solo[modo].append(cinco_mejores(con_lugar(s, g if modo == "con_lugar" else None, c_solo)))
    for t in NO_AVES:
        otros[t] = Respuestas(c).sumar(*Oidas(t, t, lambda x: x["parte"] == parte).puntajes())
    f = aves.filas
    la, lo = (np.array([float(x[k] or "nan") for x in f]) for k in ("lat", "lon"))
    real, gente = np.array([NUM[x["especie"]] for x in f]), como_graba_la_gente(f)
    sale = informe(r, real, gente, [x["autor"] for x in f], la, lo, otros)
    sale["birdnet_solo"] = {modo: medidas(np.concatenate(q), real, gente) for modo, q in solo.items()}
    for modo, m in sale["birdnet_solo"].items():
        print(linea(f"BirdNET solo, {modo.replace('_', ' ')}", m))
    if args.final:
        guardar_resultado("sonido", sale)


if __name__ == "__main__":
    main()
