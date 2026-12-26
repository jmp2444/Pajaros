"""Como se cuenta un acierto. Una respuesta por grabacion o por foto; la correcta es la especie que anoto la persona.

  por especie           cada especie pesa igual, tenga una o tres muestras. Castiga fallar en las raras.
  como lo hace la gente cada especie pesa lo que pesa entre lo que se sube: en cantos, lo subido desde abril de 2026; en
                        fotos, todas las observaciones de iNaturalist.

Los intervalos son de 95 % y remuestrean PERSONAS: varias muestras de la misma persona no son independientes.
"""
from collections import Counter

import numpy as np

from comun import DATOS, leer

# El borde de Colombia continental, "lon,lat" (Natural Earth 1:110 millones, dominio publico)
BORDE = """
-66.88,1.25 -67.06,1.13 -67.26,1.72 -67.54,2.04 -67.87,1.69 -69.82,1.72 -69.81,1.09 -69.22,0.99 -69.25,0.60 -69.45,0.71
-70.02,0.54 -70.02,-0.18 -69.58,-0.55 -69.42,-1.12 -69.44,-1.56 -69.89,-4.30 -70.39,-3.77 -70.69,-3.74 -70.05,-2.73
-70.81,-2.26 -71.41,-2.34 -71.78,-2.17 -72.33,-2.43 -73.07,-2.31 -73.66,-1.26 -74.12,-1.00 -74.44,-0.53 -75.11,-0.06
-75.37,-0.15 -75.80,0.09 -76.29,0.42 -76.58,0.26 -77.42,0.40 -77.67,0.83 -77.86,0.81 -78.86,1.38 -78.99,1.69 -78.62,1.77
-78.66,2.27 -78.43,2.63 -77.93,2.70 -77.51,3.33 -77.13,3.85 -77.50,4.09 -77.31,4.67 -77.53,5.58 -77.32,5.84 -77.48,6.69
-77.88,7.22 -77.75,7.71 -77.43,7.64 -77.24,7.93 -77.47,8.52 -77.35,8.67 -76.84,8.64 -76.09,9.34 -75.67,9.44 -75.67,9.77
-75.48,10.62 -74.91,11.08 -74.28,11.10 -74.20,11.31 -73.42,11.23 -72.63,11.73 -72.24,11.96 -71.75,12.44 -71.40,12.38
-71.14,12.11 -71.33,11.78 -71.97,11.61 -72.23,11.11 -72.61,10.82 -72.91,10.45 -73.03,9.74 -73.31,9.15 -72.79,9.09 -72.66,8.62
-72.44,8.40 -72.36,8.00 -72.48,7.63 -72.44,7.42 -72.20,7.34 -71.96,6.99 -70.67,7.09 -70.09,6.96 -69.39,6.10 -68.98,6.21
-68.27,6.15 -67.69,6.27 -67.34,6.09 -67.52,5.56 -67.75,5.22 -67.82,4.50 -67.62,3.84 -67.34,3.54 -67.30,3.32 -67.81,2.82
-67.45,2.60 -67.18,2.25
"""


def en_colombia(la, lo):
    """Cuenta cuantas veces cruza el borde una linea hacia el oriente: si es impar, el punto esta adentro."""
    x, y = np.array([[float(v) for v in p.split(",")] for p in BORDE.split()]).T
    la, lo, x2, y2 = np.asarray(la)[:, None], np.asarray(lo)[:, None], np.roll(x, -1), np.roll(y, -1)
    cruza = (y > la) != (y2 > la)
    with np.errstate(divide="ignore", invalid="ignore"):
        return (cruza & (lo < (x2 - x) * (la - y) / (y2 - y) + x)).sum(1) % 2 == 1


def continente(la, lo):
    """El continente de cada punto, a grandes rasgos. Norteamerica llega hasta Panama. Turquia y Arabia cuentan en Asia, y Nueva Guinea y las
    islas del Pacifico, en Oceania. Lo que queda al sur de 60 grados, o no trae el sitio, no es de ninguno."""
    la, lo = np.asarray(la, float), np.asarray(lo, float)
    america = lo < np.where(la >= 0, -32, -28)
    # la costa norte de Africa sube y baja; el mar Rojo va de Suez a Yemen
    norte_de_africa = np.select([lo < -1, lo < 11.6, lo < 25.5], [35.95, 37.5, 33.5], 31.9)
    mar_rojo = np.maximum(34.2, 32.5 + (30 - la) * 0.617)
    return np.select(
        [(la < -60) | np.isnan(la) | np.isnan(lo),
         ((lo < -130) & (la < 30)) | ((lo > 130.5) & (la < 21)) | ((lo > 112) & (la < -11)),
         america & ((la >= 12.6) | ((la >= 7.2) & (lo < -77.2) & ~en_colombia(la, lo))),
         america,
         ((la < norte_de_africa) & (lo < 51.5) & ((la < 12.5) | (lo < mar_rojo))) | ((la < 5) & (lo < 64)),
         ((la > 41.2) & (lo < 40)) | (lo < 26.2) | ((la > 43.5) & (lo < 48)) | ((la > 50) & (lo < 60))],
        ["", "Oceania", "Norteamerica", "Suramerica", "Africa", "Europa"], "Asia")


REGIONES = ("Suramerica", "Norteamerica", "Europa", "Africa", "Asia", "Oceania")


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


def intervalo(aciertos, personas, peso=None, veces=1000, semilla=0):
    """[desde, hasta]: intervalo de 95 % del promedio con ese peso, remuestreando personas."""
    aciertos, azar = np.asarray(aciertos, float), np.random.default_rng(semilla)
    peso = np.ones(len(aciertos)) if peso is None else peso
    _, inv = np.unique(personas, return_inverse=True)
    n, s = np.bincount(inv, peso), np.bincount(inv, aciertos * peso)
    k = azar.integers(0, len(n), (veces, len(n)))
    r = s[k].sum(1) / n[k].sum(1)
    return [float(np.quantile(r, 0.025)), float(np.quantile(r, 0.975))]


def por_especie(cinco, real):
    """{numero de especie: [muestras, aciertos, veces entre las cinco primeras]}: con esto se cuentan las especies probadas."""
    sale = {}
    for c, e in zip(cinco.tolist(), real.tolist()):
        x = sale.setdefault(e, [0, 0, 0])
        x[0] += 1
        x[1] += int(c[0] == e)
        x[2] += int(e in c)
    return sale
