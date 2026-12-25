"""Cuida que nada del examen se cuele en el entrenamiento por la puerta de atras.

Repartir por persona no basta:
  - la misma persona puede tener una cuenta en Xeno-canto y otra en iNaturalist, y subir el mismo audio a las dos. Las que
    se encontraron comparando nombres y archivos estan en mundo/datos/otras_cuentas.csv: no entrenan ni validan
  - dos amigos pueden grabar el mismo pajaro, y uno puede volver al dia siguiente. Por eso se quita todo lo de la misma
    especie que sea del mismo dia a menos de unos 20 km (iNaturalist corre hasta 0,2 grados el sitio de las amenazadas),
    o de cualquier dia a menos de 1 km
"""
import hashlib
import re
import subprocess
import sys
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

import numpy as np

from comun import CALCULOS, DATOS, aves, leer
from fotos import leer_lista
from listar_sonido import persona

MISMO_DIA, MISMO_SITIO = 0.2, 0.01      # grados


def sin_derivadas(licencia):
    """Si la licencia prohibe hacer obras derivadas (ND). Con eso no se entrena."""
    return bool(re.search(r"\bnd\b|noderiv", licencia.lower()))


def _sitio(x):
    try:
        return float(x["lat"]), float(x["lon"])
    except (TypeError, ValueError):
        return None


def choca(filas, examen):
    """Para cada fila, si puede ser el mismo pajaro que algo del examen. Sin sitio, basta la especie y el dia."""
    por = defaultdict(list)
    for x in examen:
        por[x["especie"]].append((x["fecha"][:10], _sitio(x)))

    def igual(dia, s, otro, o):
        if s is None or o is None:
            return dia == otro
        cerca = MISMO_DIA if dia == otro else MISMO_SITIO
        return abs(s[0] - o[0]) < cerca and abs(s[1] - o[1]) < cerca
    return [any(igual(x["fecha"][:10], _sitio(x), *q) for q in por.get(x["especie"], ())) for x in filas]


def quien(x):
    """Quien la hizo, por su nombre. Las fotos traen ademas el numero de la cuenta: un "Alex" a secas, o un nombre en otro
    alfabeto (que persona() deja en blanco), no dice que dos cuentas sean de la misma persona."""
    n = persona(x["autor"])
    return n if n and ("persona" not in x or " " in x["autor"].strip() or len(n) > 8) else x.get("persona", x["autor"])


def senas(x):
    """Por donde se reconoce a la persona: su nombre y, en las fotos, tambien su cuenta. En Commons puede salir con otro nombre."""
    return {quien(x), x.get("persona") or quien(x)}


def limpiar(filas, examen):
    """Sin nadie que este en el examen, por su nombre o por su cuenta, y sin nada que pueda ser el mismo pajaro."""
    gente = {q for x in examen for q in senas(x)}
    filas = [x for x in filas if not senas(x) & gente]
    return [x for x, c in zip(filas, choca(filas, examen)) if not c]


def sin_repetir(filas, examen):
    """Para el examen de fotos de especies raras: quien aporto la foto puede entrenar con otras especies, pero con nada de esa."""
    pares = {(x["especie"], q) for x in examen for q in senas(x)}
    filas = [x for x in filas if not any((x["especie"], q) in pares for q in senas(x))]
    return [x for x, c in zip(filas, choca(filas, examen)) if not c]


def fotos_limpias(filas, parte="entrena"):
    """Fotos de entrenar o de ajuste, sin nada que se parezca a los dos examenes ni, si son de entrenar, a las de ajuste."""
    aparte = [x for p in {"entrena": ("examen", "ajuste"), "ajuste": ("examen",)}[parte] for x in leer_lista(parte=p)]
    return sin_repetir(limpiar(filas, aparte), leer_lista(DATOS / "fotos_raras.csv.gz"))


def cuales_limpias(lista, parte="entrena"):
    """(numeros de las fotos limpias, en orden; la especie de cada una) de mundo/datos/<lista>.csv.gz. Leer la lista grande pide un giga de
    memoria: lo hace otro proceso, que al terminar la devuelve, y queda guardado hasta que cambie algo de lo que depende."""
    de = [DATOS / f"{x}.csv.gz" for x in dict.fromkeys((lista, "fotos_mundo", "fotos_raras"))] + [DATOS / "especies_mundo.csv", Path(__file__)]
    ruta, van = CALCULOS / f"limpias_{lista}_{parte}.npz", str([(p.name, p.stat().st_size, p.stat().st_mtime_ns) for p in de])
    for hecho in (False, True):
        if ruta.exists():
            with np.load(ruta) as z:
                if str(z["van"]) == van:
                    return z["foto"], z["especie"]
        assert not hecho, f"no quedo lista {ruta.name}"
        subprocess.run([sys.executable, __file__, lista, parte, van], check=True)


@lru_cache(maxsize=1)
def otras_cuentas():
    """Cuentas de gente que tambien esta en el examen, con otro nombre."""
    return {persona(x["autor"]) for x in leer(DATOS / "otras_cuentas.csv")}


def para_validar(autor):
    """Una de cada cuatro personas de ajuste no entrena: con ellas se escoge y se calibra la cabeza de sonido."""
    quien = persona(autor)
    return hashlib.sha256(f"valida-{quien}".encode()).digest()[0] % 4 == 0 and quien not in otras_cuentas()


if __name__ == "__main__":                # de cuales_limpias()
    lista, parte, van = sys.argv[1:]
    numero = {x["nombre_cientifico"]: i for i, x in enumerate(aves())}
    f = sorted((int(x["foto"]), numero[x["especie"]]) for x in fotos_limpias(leer_lista(DATOS / f"{lista}.csv.gz", parte), parte))
    np.savez(CALCULOS / f"limpias_{lista}_{parte}.npz", foto=np.array([x[0] for x in f], np.int64), especie=np.array([x[1] for x in f], np.int32), van=van)
