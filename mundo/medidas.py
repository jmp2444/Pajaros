"""Como se cuenta un acierto. Una respuesta por grabacion o por foto; la correcta es la especie que anoto la persona.

  por especie           cada especie pesa igual, tenga una o tres muestras. Castiga fallar en las raras.
  como lo hace la gente cada especie pesa lo que pesa entre todo lo que se subio en esas fechas.
"""
from collections import Counter

import numpy as np

from comun import DATOS, leer

REGIONES = {"Colombia": lambda la, lo: (la > -4.3) & (la < 12.6) & (lo > -79.1) & (lo < -66.8),
            "Suramerica": lambda la, lo: (la < 12.6) & (lo > -82) & (lo < -34),
            "Norteamerica": lambda la, lo: (la >= 12.6) & (lo < -50),
            "Europa": lambda la, lo: (la > 35) & (lo > -25) & (lo < 45),
            "Africa": lambda la, lo: (la <= 35) & (lo > -20) & (lo < 52),
            "Asia": lambda la, lo: (la > -11) & (lo >= 60) & (lo < 150),
            "Oceania": lambda la, lo: (la <= -11) & (lo > 110)}


def como_graba_la_gente(filas):
    """Peso de cada grabacion para que la muestra se parezca a las 182.600 subidas desde abril de 2026."""
    pareja = {x["especie_fuente"]: x["especie"] for x in leer(DATOS / "prueba_sonido.csv")}
    todas = Counter({x["especie"]: int(x["grabaciones"]) for x in leer(DATOS / "frecuencia_sonido.csv")}) \
        if (DATOS / "frecuencia_sonido.csv").exists() else _contar(pareja)
    return _peso(filas, todas)


def como_fotografia_la_gente(filas):
    """Peso de cada foto segun cuantas observaciones de esa especie hay en iNaturalist."""
    veces = Counter()
    obs = {x["inat_id"]: int(x["observaciones"]) for x in leer(DATOS / "inat_taxones.csv")}
    for x in leer(DATOS / "etiquetas_inat.csv"):
        if x["especie"]:
            veces[x["especie"]] += obs[x["salida"]]
    return _peso(filas, veces)


def _contar(pareja):
    todas = Counter()
    for f in ("xeno", "inat"):
        for x in leer(DATOS / "crudo" / f"{f}.csv"):
            if x["especie_fuente"] in pareja:
                todas[pareja[x["especie_fuente"]]] += 1
    return todas


def _peso(filas, todas):
    aqui = Counter(x["especie"] for x in filas)
    w = np.array([max(todas[x["especie"]], 1) / aqui[x["especie"]] for x in filas], float)
    return w / w.sum()


def cinco_mejores(puntaje):
    """(n, 5): las especies con mas puntaje, en orden."""
    k = np.argpartition(-puntaje, 5, 1)[:, :5]
    return np.take_along_axis(k, np.argsort(-np.take_along_axis(puntaje, k, 1), 1), 1)


def medidas(cinco, real, gente=None):
    """cinco: lo que da cinco_mejores. real: el numero de la especie correcta."""
    a1, a5 = cinco[:, 0] == real, (cinco == real[:, None]).any(1)
    e, inv = np.unique(real, return_inverse=True)
    n = np.bincount(inv)
    por, por5 = np.bincount(inv, a1) / n, np.bincount(inv, a5) / n
    gente = np.ones(len(real)) if gente is None else gente
    return {"n": len(real), "especies": len(e), "top1": a1.mean(), "top5": a5.mean(), "por_especie": por.mean(),
            "por_especie5": por5.mean(), "gente": np.average(a1, weights=gente), "gente5": np.average(a5, weights=gente),
            "con_acierto": int((por > 0).sum()), "con_mayoria": int((por > 0.5).sum())}


def linea(nombre, m):
    return (f"{nombre:<30} por especie {m['por_especie']:6.1%} (top-5 {m['por_especie5']:.1%})   como lo hace la gente "
            f"{m['gente']:6.1%} (top-5 {m['gente5']:.1%})   acierta alguna vez {m['con_acierto']} de {m['especies']} especies")


def intervalo(aciertos, personas, veces=1000, semilla=0):
    """Intervalo de 95 % remuestreando PERSONAS: varias muestras de la misma persona no son independientes."""
    aciertos, azar = np.asarray(aciertos, float), np.random.default_rng(semilla)
    _, inv = np.unique(personas, return_inverse=True)
    n, s = np.bincount(inv), np.bincount(inv, aciertos)
    k = azar.integers(0, len(n), (veces, len(n)))
    r = s[k].sum(1) / n[k].sum(1)
    return float(np.quantile(r, 0.025)), float(np.quantile(r, 0.975))


def por_especie(cinco, real):
    """{numero de especie: [muestras, aciertos, veces entre las cinco primeras]}: con esto se cuentan las especies probadas."""
    sale = {}
    for c, e in zip(cinco.tolist(), real.tolist()):
        x = sale.setdefault(e, [0, 0, 0])
        x[0] += 1
        x[1] += int(c[0] == e)
        x[2] += int(e in c)
    return sale
