"""Calibrar y medir una respuesta: lo que comparten el canto y la foto.

Calibrar es fijar, con personas que no entrenaron, cuanto pesa el lugar, la temperatura (que "80 %" signifique acertar
8 de cada 10), los cortes de "ave", "quiza" y "no la conozco", y la senal de "eso no es un ave".
Medir es contestar con todo eso congelado y contar. El examen se mide una sola vez.
"""
import json
import re

import numpy as np

from comun import RAIZ
from decidir import RUTA, con_lugar, es_ave, log_softmax, seguridad
from medidas import REGIONES, cinco_mejores, continente, en_colombia, intervalo, linea, medidas, por_especie

RESULTADOS = RAIZ / "mundo" / "resultados"
MODOS = ("sin_lugar", "con_lugar")
POR_VEZ = 500                # respuestas a la vez: los puntajes de todo el examen no caben en la memoria


def error(q, real, peso):
    return float(-np.average(log_softmax(q)[np.arange(len(q)), real], weights=peso))


def temperatura(q, real, peso):
    """La que hace mas creible la respuesta correcta."""
    from scipy.optimize import minimize_scalar
    return round(float(np.exp(minimize_scalar(lambda t: error(q / np.exp(t), real, peso), bounds=np.log((0.3, 4)), method="bounded", options={"xatol": 0.01}).x)), 3)


def las_que_compiten(s, g, real, cuantas=1500):
    """Lo mismo solo con las especies que pelean la respuesta y la correcta: (s, g, posicion de la correcta). Diez veces mas rapido."""
    if s.shape[1] <= cuantas:
        return s, g, real
    k = np.argpartition(-(s + 0.5 * np.log(np.maximum(np.nan_to_num(g, nan=0.02), 1e-4))), cuantas, 1)[:, :cuantas]
    falta = ~(k == real[:, None]).any(1)
    k[falta, -1] = real[falta]
    return np.take_along_axis(s, k, 1), np.take_along_axis(g, k, 1), (k == real[:, None]).argmax(1)


def ajustar_lugar(s, g, real, peso):
    """Peso y piso del lugar, y que se supone donde no hay dato. Se mueve un numero a la vez, dos rondas."""
    s, g, real = las_que_compiten(s, g, real)
    c = {"lugar_peso": 0.7, "lugar_piso": 1e-4, "lugar_desconocida": 0.02}
    opciones = {"lugar_peso": (0.3, 0.5, 0.7, 0.9, 1.1, 1.3, 1.6, 2.0), "lugar_piso": (1e-7, 1e-6, 1e-5, 1e-4, 1e-3), "lugar_desconocida": (3e-3, 0.02, 0.1)}
    vale = lambda c: min(error(con_lugar(s, g, c) / t, real, peso) for t in (0.8, 1.2))
    for _ in range(2):
        for k, valores in opciones.items():
            c[k] = min((vale(c | {k: x}), x) for x in valores)[1]
    return c


def ajustar_comun(s, real, peso, opciones=(0.0, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3)):
    """Cuando no se sabe el lugar, cuanto cuenta que una especie sea comun en el mundo: lo que deja menos error. Con mas de 0,3 las raras
    empiezan a perder de verdad."""
    return min((min(error(con_lugar(s, None, {"comun_peso": w}) / t, real, peso) for t in (0.8, 1.2)), w) for w in opciones)[1]


def umbrales(seguro, bien, peso):
    """"ave": el corte mas bajo que deja 90 % de aciertos, pero nunca menos de 0,5. Si casi todo se acierta, el corte se iria a cero y
    diria "ave" hasta donde ni el modelo lo cree. "quiza": desde donde acierta al menos 1 de cada 4. Entre 11.131 especies eso ya
    dice mucho, y la app avisa que no esta segura. Ese punto se busca en la curva de aciertos segun la seguridad, obligada a subir
    (regresion isotonica): con tramos sueltos, donde hay pocas dudosas el corte se iba demasiado arriba."""
    from sklearn.isotonic import IsotonicRegression
    k = np.argsort(-seguro)
    acum = np.cumsum((bien * peso)[k]) / np.cumsum(peso[k])
    sirve = np.flatnonzero(acum >= 0.90)
    ave = max(float(seguro[k][sirve[-1]]), 0.5) if len(sirve) else 0.9
    curva = IsotonicRegression(out_of_bounds="clip").fit(seguro, bien.astype(float), sample_weight=peso).predict(seguro[k])
    sirve = np.flatnonzero(curva >= 0.25)
    quiza = float(seguro[k][sirve[-1]]) if len(sirve) else ave
    return {"umbral_ave": round(ave, 3), "umbral_quiza": round(min(quiza, ave), 3)}


def ajustar_es_ave(si, no, perder=0.02):
    """Regresion logistica de unas pocas senales. El corte deja pasar el 98 % de las aves con que se calibra."""
    from sklearn.linear_model import LogisticRegression
    x = np.concatenate([np.stack(list(q.values()), 1) for q in (si, no)])
    y = np.r_[np.ones(len(x) - len(next(iter(no.values())))), np.zeros(len(next(iter(no.values()))))]
    m = LogisticRegression(class_weight="balanced", C=1.0, max_iter=1000).fit(x, y)
    c = {"ave_base": round(float(m.intercept_[0]), 4), "ave_pesos": {k: round(float(w), 4) for k, w in zip(si, m.coef_[0])}}
    return c | {"umbral_no_ave": round(float(np.quantile(es_ave(si, c), perder)), 4)}


def ajustar(s, g, real, peso, si, no, comun=False):
    """Todos los numeros de una vez. s: puntajes sin lugar; si, no: las senales de "aqui hay un ave" en aves y en lo demas; comun: si
    cuenta que tan comun es cada especie cuando no hay lugar."""
    c = ajustar_lugar(s, g, real, peso) | ajustar_es_ave(si, no) | ({"comun_peso": ajustar_comun(s, real, peso)} if comun else {})
    for modo in MODOS:
        q = con_lugar(s, g if modo == "con_lugar" else None, c)
        t = temperatura(q, real, peso)
        p = seguridad(q, t)
        c[modo] = {"temperatura": t} | umbrales(p.max(1), p.argmax(1) == real, peso)
    return c


def guardar(bloque, c):
    todo = json.loads(RUTA.read_text(encoding="utf-8")) if RUTA.exists() else {}
    RUTA.write_text(json.dumps(todo | {bloque: c}, indent=1, ensure_ascii=False), encoding="utf-8")


def leer_calibracion(bloque, cabeza=None):
    """cabeza: la huella de lo que se va a usar. Tiene que ser lo mismo que se calibro."""
    c = json.loads(RUTA.read_text(encoding="utf-8"))[bloque]
    if cabeza and c.get("cabeza") != cabeza:
        raise SystemExit(f"La calibracion de {bloque} es de otra cabeza ({c.get('cabeza')}, y la de ahora es {cabeza}): hay que calibrar otra vez")
    return c


class Respuestas:
    """Contesta por partes y guarda solo lo necesario para contar: las cinco mejores y que tan seguro esta."""

    def __init__(self, c):
        self.c, self.partes = c, []

    def sumar(self, s, senales, g=None):
        fila = {"ave": es_ave(senales, self.c)}
        for modo in MODOS if g is not None else MODOS[:1]:
            q = con_lugar(s, g if modo == "con_lugar" else None, self.c)
            fila[modo] = cinco_mejores(q)
            fila[modo + "_seguro"] = seguridad(q, self.c[modo]["temperatura"]).max(1)
        self.partes.append(fila)
        return self

    def __getitem__(self, k):
        return np.concatenate([p[k] for p in self.partes])

    def guardar(self, ruta, ids):
        """Las respuestas una por una, con los ajustes con que se dieron: asi la cuenta se puede repetir sin volver a contestar."""
        parcial = ruta.with_suffix(".tmp")
        with open(parcial, "wb") as f:                          # de una vez: si se corta, no queda un examen a medias
            np.savez(f, id=np.array(ids), ajustes=json.dumps(self.c), **{k: self[k] for k in self.partes[0]})
        parcial.replace(ruta)

    @classmethod
    def abrir(cls, ruta, c, ids):
        with np.load(ruta) as z:
            if json.loads(str(z["ajustes"])) != c or z["id"].tolist() != list(ids):
                raise SystemExit(f"El examen ya se contesto con otros ajustes o con otra lista: {ruta}")
            r = cls(c)
            r.partes = [{k: z[k] for k in z if k not in ("id", "ajustes")}]
            return r

    def contestadas(self, modo):
        """Las cinco mejores, y -1 donde la app no se compromete: "no es un ave" o "no la conozco"."""
        dice = (self["ave"] >= self.c["umbral_no_ave"]) & (self[modo + "_seguro"] >= self.c[modo]["umbral_quiza"])
        return np.where(dice[:, None], self[modo], -1)

    def estados(self, modo):
        """Lo que diria la app: cuantas veces cada cosa."""
        c, p = self.c[modo], self[modo + "_seguro"]
        e = np.where(self["ave"] < self.c["umbral_no_ave"], "no es un ave", np.where(
            p >= c["umbral_ave"], "ave", np.where(p >= c["umbral_quiza"], "quiza", "no la conozco")))
        return {str(k): int(n) for k, n in zip(*np.unique(e, return_counts=True))}


def descalibrado(seguro, bien, peso):
    """Distancia media entre lo que dice y lo que acierta, en 10 grupos."""
    k = np.minimum((seguro * 10).astype(int), 9)
    return sum(peso[k == j].sum() * abs(np.average(bien[k == j], weights=peso[k == j]) - np.average(seguro[k == j], weights=peso[k == j]))
               for j in range(10) if (k == j).any()) / peso.sum()


def informe(r, real, gente, personas, la, lo, otros):
    """Cuenta e imprime. r: Respuestas de las aves; otros: {nombre: Respuestas} de lo que no es un ave.
    Un ave que la app rechaza ("no es un ave" o "no la conozco") cuenta como error, aunque la especie fuera la correcta."""
    igual = 1 / np.bincount(real)[real]
    igual, pesos = igual / igual.sum(), {"por_especie": igual / igual.sum(), "gente": gente, "simple": np.full(len(real), 1 / len(real))}
    es = r["ave"] >= r.c["umbral_no_ave"]
    sale = {"muestras": len(real), "especies": len(set(real.tolist())), "personas": len(set(personas))}
    print(f"{sale['muestras']} muestras de {sale['especies']} especies y {sale['personas']} personas")
    for modo in MODOS:
        seguro = r[modo + "_seguro"]
        cinco = r.contestadas(modo)
        bien, pasa = cinco[:, 0] == real, es & (seguro >= r.c[modo]["umbral_ave"])
        m = medidas(cinco, real, gente) | {"descalibrado": descalibrado(seguro[es], (r[modo][:, 0] == real)[es], (igual + gente)[es]),
                                           "estados": r.estados(modo), "sin_rechazar": medidas(r[modo], real, gente)}
        m["ic95"] = {k: intervalo(bien, personas, w) for k, w in pesos.items()}
        for k, w in (("gente", gente), ("especie", igual)):
            m[f"dice_ave_{k}"] = np.average(pasa, weights=w)
            m[f"acierta_si_dice_ave_{k}"] = np.average(bien[pasa], weights=w[pasa])
        print(linea(modo.replace("_", " "), m))
        print("    entre " + "; ".join(f"{k.replace('_', ' ')} {a:.1%} y {b:.1%}" for k, (a, b) in m["ic95"].items())
              + f"\n    acierto simple {m['top1']:.1%}; lo que dice contra lo que acierta: {m['descalibrado']:.3f} de diferencia\n"
              f"    dice \"ave\" en {m['dice_ave_gente']:.0%} de lo que hace la gente y acierta {m['acierta_si_dice_ave_gente']:.1%}; "
              f"por especie, en {m['dice_ave_especie']:.0%} y acierta {m['acierta_si_dice_ave_especie']:.1%}")
        sale[modo] = m
    sale["por_especie"], sale["por_especie_sin_lugar"], sale["regiones"] = por_especie(cinco, real), por_especie(r.contestadas("sin_lugar"), real), {}
    cual = continente(la, lo)
    for k in ("Colombia", *REGIONES):
        t = en_colombia(la, lo) if k == "Colombia" else cual == k
        if t.any():
            sale["regiones"][k] = region(cinco[t], real[t], np.array(personas)[t])
        if t.sum() >= 30:
            print("    {}: por especie {por_especie:.1%}, acierto simple {top1:.1%} (entre {ic95[0]:.1%} y {ic95[1]:.1%}); {n} de {especies} especies "
                  "y {personas} personas".format(k, **sale["regiones"][k]))
    sale["no_ave"] = {"aves_rechazadas": float((~es).mean())}
    print(f"  aves que rechaza por error: {sale['no_ave']['aves_rechazadas']:.1%}")
    for k, q in otros.items():
        sale["no_ave"][k] = q.estados("sin_lugar")
        print(f"  {k}: {sale['no_ave'][k]}")
    return sale


def region(cinco, real, personas):
    """Por region no se pesa como graba la gente: esos pesos son del mundo entero."""
    m = medidas(cinco, real)
    return {k: m[k] for k in ("n", "especies", "top1", "top5", "por_especie")} | {
        "personas": len(set(personas.tolist())), "ic95": intervalo(cinco[:, 0] == real, personas)}


def guardar_resultado(nombre, sale):
    """Cada lista de numeros en una sola linea: son miles de especies y asi se pueden leer y comparar en git."""
    RESULTADOS.mkdir(exist_ok=True)
    t = json.dumps(sale, indent=1, ensure_ascii=False, default=float)
    (RESULTADOS / f"{nombre}.json").write_text(re.sub(r"\[\s+([^\[\]{}]*?)\s+\]", lambda m: "[" + re.sub(r"\s+", " ", m[1]) + "]", t), encoding="utf-8")
