"""Calibra y mide la respuesta de sonido, con la misma cuenta que usa la app (mundo/decidir.py).

  python mundo/medir_sonido.py                calibra con las personas que no entrenaron, y las mide
  python mundo/medir_sonido.py --final        el EXAMEN: una sola vez, con todo congelado

Son dos examenes, de personas que no entrenaron ni validaron:
  parejo      hasta 3 grabaciones por especie: dice cuantas especies reconoce
  comunes     lo que la gente sube a iNaturalist, casi todo de aves comunes, sin emparejar
Lo que no es un ave son ranas, insectos y mamiferos de iNaturalist, y ruidos de casa y de calle de ESC-50.
En una grabacion suelen cantar varias aves y la persona anoto una. Por eso se cuenta tambien si esa sale en la lista "Aves en la
grabacion" de la app, que dice todas las que oye tramo por tramo, y cuantas aves trae esa lista.
Con las mismas grabaciones cuenta tambien que contesta BirdNET+ V3.0.1 completo sin lo nuestro: sus propias salidas, las mismas
ventanas, el mismo lugar y sus propios ajustes. No es la app de BirdNET: es para saber cuanto aporta lo que entrenamos. Lo que
dice cada tramo se saca antes con escuchar.py --modelo birdnet, sin --liviano (carpetas en BIRDNET).

Escribe los bloques "sonido" y "birdnet" de mundo/calibracion.json. El examen guarda primero las respuestas una por una en
mundo/calculos/examen_sonido_*.npz y despues la cuenta en mundo/resultados/sonido.json: repetir --final solo repite la cuenta.
"""
import argparse
from collections import Counter
from functools import lru_cache

import numpy as np

import atencion
from calibrar import MODOS, POR_VEZ, Respuestas, ajustar, ajustar_lugar, error, guardar, guardar_resultado, informe, leer_calibracion
from comun import CALCULOS, DATOS, leer
from decidir import CABEZA_SONIDO, REDES, S, VENTANAS, con_lugar, es_ave, huella, juntar, oir_ventanas, otra_cosa, otras_cosas, seguridad, senales
from decidir import cabeza as la_nuestra
from entrenar_oido import ENTRENA, NUM, VALIDA, del_examen, fecha_util, ventanas_de
from limpieza import limpiar, otras_cuentas, para_validar
from listar_sonido import persona
from lugar import Lugar
from medidas import cinco_mejores, como_graba_la_gente, intervalo, linea, medidas
from volumen import de as volumen_de

NOMBRES = ("parejo", "comunes")                      # en el orden de VALIDA
# (tabla, carpeta de calculos). Todo se oye con el mismo tope de tramos que las aves; los ruidos duran 5 s
NO_AVES = [("prueba_no_aves", "prueba_no_aves_12"), ("prueba_ruido", "prueba_ruido")]
BIRDNET = {"parejo": ("prueba_sonido_12", "prueba_sonido_completo"), "comunes": ("comunes_sonido_completo",)}   # lo que dijo BirdNET+ completo


def falta_por_birdnet(nombre, ids):
    """Las grabaciones que BirdNET+ completo no ha oido."""
    faltan = set(ids)
    for p in [p for c in BIRDNET[nombre] for p in sorted((CALCULOS / c / "birdnet").glob("0*.npz"))]:
        with np.load(p) as z:
            if "logits" in z:
                faltan -= set(z["id"].tolist())
    return faltan


def solo_birdnet(nombre, ids, ajustes):
    """{(filo, volumen): (n, especies)}: lo que dice BirdNET+ completo de cada grabacion, con esas maneras de juntar los tramos."""
    pos, sale, faltan = {r: i for i, r in enumerate(ids)}, {a: np.full((len(ids), S), -30, np.float16) for a in ajustes}, set(ids)
    for p in [p for c in BIRDNET[nombre] for p in sorted((CALCULOS / c / "birdnet").glob("0*.npz"))]:
        with np.load(p) as z:
            if "logits" not in z or not faltan & set(z["id"].tolist()):
                continue
            quien, s = z["id"], z["logits"]
        corte = np.flatnonzero(np.r_[True, quien[1:] != quien[:-1], True])
        for a, b in zip(corte[:-1], corte[1:]):
            if (r := str(quien[a])) in faltan:
                faltan.remove(r)
                fuerte, tramos = volumen_de(r, b - a)[:VENTANAS], s[a:b][:VENTANAS].astype(np.float32)
                for (filo, volumen), t in sale.items():
                    t[pos[r]] = juntar(tramos, filo, fuerte, volumen)
    if faltan:
        raise SystemExit(f"Falta oir con BirdNET+ completo {len(faltan)} grabaciones de {nombre}: {sorted(faltan)[:5]}")
    return sale


class Oidas:
    """Las grabaciones de una tabla que ya se oyeron, con sus vectores. Una grabacion con varias especies anotadas no cuenta."""

    def __init__(self, tabla, carpeta, filas):
        veces = Counter(x["id"] for x in filas)
        f = [x for x in filas if veces[x["id"]] == 1]
        v = {m: ventanas_de(carpeta, m, [x["id"] for x in f], VENTANAS) for m in REDES}
        self.atento = bool(la_nuestra().get("atencion"))
        hay = [i for i in range(len(f)) if all(i in v[m] for m in REDES) and (not self.atento or (atencion.CARPETA / f"{f[i]['id']}.npy").exists())]
        self.faltan = [f[i]["id"] for i in set(range(len(f))) - set(hay)]
        self.filas, self.v = [f[i] for i in hay], [{m: v[m][i][0] for m in REDES} for i in hay]
        self.fuerte = [v[REDES[0]][i][1] for i in hay]
        self.real = np.array([NUM.get(x["especie"], -1) for x in self.filas])

    def tanda(self, donde):
        """Lo que oyeron las redes en unas grabaciones, y cuantos tramos tiene cada una. Los bloques de atencion se leen del disco al
        usarlos: los de un examen completo no caben en la memoria."""
        cuantos = [len(self.v[k][REDES[0]]) for k in donde]
        t = {m: np.concatenate([self.v[k][m] for k in donde]) for m in REDES}
        if self.atento:
            t["atencion"] = np.concatenate([atencion.de(self.filas[k]["id"]) for k in donde])
            if len(t["atencion"]) != sum(cuantos):
                raise SystemExit(f"Los tramos de atencion no son los mismos en {[self.filas[k]['id'] for k in donde][:3]}...")
        return t, cuantos

    def en_la_lista(self, i, g, c, juntas=40):
        """{modo: (n, 2)}: si la especie anotada sale en "Aves en la grabacion", y cuantas aves salen ahi. Sale la que algun tramo
        diga con seguridad de "ave" o de "quiza", igual que en motor.py."""
        van, real, sale = range(len(self.v))[i], self.real[i], {modo: np.zeros((len(self.real[i]), 2), np.int16) for modo in MODOS}
        for k in range(0, len(van), juntas):
            t, cuantos = self.tanda(van[k:k + juntas])
            s, cual = oir_ventanas(t), k + np.repeat(np.arange(len(cuantos)), cuantos)
            hay = es_ave(senales(s, otras_cosas(t).max(1)), c) >= c["umbral_no_ave"]
            for modo in MODOS:
                p = seguridad(con_lugar(s, g[cual] if modo == "con_lugar" else None, c), c[modo]["temperatura"])
                e, dice = p.argmax(1), hay & (p.max(1) >= c[modo]["umbral_quiza"])
                for n in range(k, k + len(cuantos)):
                    lista = set(e[dice & (cual == n)].tolist())
                    sale[modo][n] = real[n] in lista, len(lista)
        return sale

    def puntajes(self, i=slice(None), juntas=40):
        """(puntajes sin lugar (n, especies), senales de "aqui hay un ave"). Van varias grabaciones por cuenta: es mucho
        mas rapido que recorrer la cabeza completa en la memoria por cada una."""
        van, e, filo, volumen = range(len(self.v))[i], self.fuerte[i], la_nuestra().get("filo", 1.0), la_nuestra().get("volumen", 0.0)
        s, otra = np.zeros((len(van), S), np.float32), np.zeros(len(van))
        for k in range(0, len(van), juntas):
            t, cuantos = self.tanda(van[k:k + juntas])
            corte = np.cumsum(cuantos)[:-1]
            for n, (p, o) in enumerate(zip(np.split(oir_ventanas(t), corte), np.split(otras_cosas(t), corte)), k):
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
    c = {"cabeza": huella(CABEZA_SONIDO), "ventanas": VENTANAS, "filo": la_nuestra().get("filo", 1.0), "volumen": la_nuestra().get("volumen", 0.0)}
    c |= ajustar(s, g, real, peso, todo(si), todo(no))
    guardar("sonido", c)
    print(c)
    del s
    mejor, maneras = None, ((0.5, 0.0), (1.0, 0.0), (1.0, 0.35), (2.0, 0.0), (2.0, 0.35))
    dice = [solo_birdnet(nombre, [x["id"] for x in a.filas], maneras) for nombre, a in zip(NOMBRES, aves)]
    for filo, volumen in maneras:
        s = np.concatenate([d.pop((filo, volumen)) for d in dice]).astype(np.float32)
        c = {"filo": filo, "volumen": volumen} | ajustar_lugar(s, g, real, peso)
        e = min(error(con_lugar(s, g, c) / t, real, peso) for t in (0.7, 0.85, 1.0, 1.2))
        mejor = min(mejor or (e, c), (e, c), key=lambda t: t[0])
    guardar("birdnet", mejor[1])


def las_que_chocan(ids, filas, examen):
    """De las grabaciones con que se entreno, las que son de una persona o de un pajaro que esta en el examen. La misma grabacion puede estar
    anotada con varias especies, cada una en su fila. Entrenar solo usa filas limpias: con que tenga una, esa fue."""
    return ids - {x["id"] for x in limpiar([x for x in filas if x["id"] in ids], examen) if persona(x["autor"]) not in otras_cuentas()}


def revisar(examen):
    """El examen no empieza si algo de lo que entreno se parece a lo que hay en el."""
    with np.load(CALCULOS / "oido.npz") as z:
        ids = set(z["entreno"].astype(str).tolist())
    if malas := las_que_chocan(ids, [x for t, _, _ in ENTRENA for x in leer(DATOS / f"{t}.csv")], examen):
        raise SystemExit(f"{len(malas)} grabaciones con que se entreno se parecen a algo del examen, hay que entrenar otra vez: {sorted(malas)[:5]}")


def contestar(oidas, c, c_solo, nombre):
    """Las respuestas de una tabla: las nuestras y las de BirdNET sin lo nuestro."""
    r, manera = Respuestas(c), (c_solo["filo"], c_solo["volumen"])
    solo = solo_birdnet(nombre, [x["id"] for x in oidas.filas], [manera])[manera]
    for i in range(0, len(oidas.filas), POR_VEZ):
        j = slice(i, i + POR_VEZ)
        g = lugares(oidas.filas[j])
        r.sumar(*oidas.puntajes(j), g)
        r.partes[-1] |= {"lista_" + modo: x for modo, x in oidas.en_la_lista(j, g, c).items()}
        for modo in MODOS:
            r.partes[-1]["birdnet_" + modo] = cinco_mejores(con_lugar(solo[j].astype(np.float32), g if modo == "con_lugar" else None, c_solo))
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
    c, c_solo, todo, otros = leer_calibracion("sonido", huella(CABEZA_SONIDO)), leer_calibracion("birdnet"), {}, {}
    ruidos = {t: Oidas(t, carpeta, [x for x in leer(DATOS / f"{t}.csv") if x["parte"] == ("examen" if args.final else "ajuste")]) for t, carpeta in NO_AVES}
    aves = {nombre: Oidas(t, f"{t}_12", las_de(t, "examen")) if args.final else Oidas(t, carpeta, las_de(t, parte))
            for nombre, (t, parte, carpeta) in zip(NOMBRES, VALIDA)}
    if args.final:                                   # antes de contestar la primera: el examen no puede quedar a medias
        for k, o in (ruidos | aves).items():
            if len(o.faltan) > 0.01 * len(o.filas):
                raise SystemExit(f"Falta oir parte de {k}: {len(o.faltan)} grabaciones, {o.faltan[:10]}")
        for nombre, o in aves.items():
            if faltan := falta_por_birdnet(nombre, [x["id"] for x in o.filas]):
                raise SystemExit(f"Falta oir con BirdNET+ completo {len(faltan)} grabaciones de {nombre}: {sorted(faltan)[:10]}")
    for t, o in ruidos.items():
        otros[t] = Respuestas(c).sumar(*o.puntajes())
    for nombre, o in aves.items():
        print(f"\n{nombre}: {len(o.filas)} grabaciones; {len(o.faltan)} no se pudieron abrir o no se han oido")
        ruta = CALCULOS / f"examen_sonido_{nombre}.npz"
        if args.final and ruta.exists():
            r = Respuestas.abrir(ruta, c, [x["id"] for x in o.filas])
        else:
            r = contestar(o, c, c_solo, nombre)
            if args.final:
                r.guardar(ruta, [x["id"] for x in o.filas])
        todo[nombre] = contar(r, o, otros if nombre == "parejo" else {}) | {"sin_abrir": len(o.faltan)}
    if args.final:
        guardar_resultado("sonido", todo)


if __name__ == "__main__":
    main()
