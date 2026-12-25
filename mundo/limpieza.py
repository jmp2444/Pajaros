"""Cuida que nada del examen se cuele en el entrenamiento por la puerta de atras.

Repartir por persona no basta:
  - la misma persona puede tener una cuenta en Xeno-canto y otra en iNaturalist, y subir el mismo audio a las dos. Las que
    se encontraron comparando nombres y archivos estan en mundo/datos/otras_cuentas.csv: no entrenan ni validan
  - dos amigos pueden grabar el mismo pajaro, y uno puede volver al dia siguiente. Por eso se quita todo lo de la misma
    especie que sea del mismo dia a menos de unos 20 km (iNaturalist corre hasta 0,2 grados el sitio de las amenazadas),
    o de cualquier dia a menos de 1 km
"""
import hashlib
from collections import defaultdict
from functools import lru_cache

from comun import DATOS, leer
from fotos import leer_lista
from listar_sonido import persona

MISMO_DIA, MISMO_SITIO = 0.2, 0.01      # grados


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


def limpiar(filas, examen):
    """Sin nadie que se llame como alguien del examen y sin nada que pueda ser el mismo pajaro."""
    gente = {quien(x) for x in examen}
    filas = [x for x in filas if quien(x) not in gente]
    return [x for x, c in zip(filas, choca(filas, examen)) if not c]


def sin_repetir(filas, examen):
    """Para el examen de fotos de especies raras: quien aporto la foto puede entrenar con otras especies, pero con nada de esa."""
    pares = {(x["especie"], quien(x)) for x in examen}
    filas = [x for x in filas if (x["especie"], quien(x)) not in pares]
    return [x for x, c in zip(filas, choca(filas, examen)) if not c]


def fotos_limpias(filas, parte="entrena"):
    """Fotos de entrenar o de ajuste, sin nada que se parezca a los dos examenes ni, si son de entrenar, a las de ajuste."""
    aparte = [x for p in {"entrena": ("examen", "ajuste"), "ajuste": ("examen",)}[parte] for x in leer_lista(parte=p)]
    return sin_repetir(limpiar(filas, aparte), leer_lista(DATOS / "fotos_raras.csv.gz"))


@lru_cache(maxsize=1)
def otras_cuentas():
    """Cuentas de gente que tambien esta en el examen, con otro nombre."""
    return {persona(x["autor"]) for x in leer(DATOS / "otras_cuentas.csv")}


def para_validar(autor):
    """Una de cada cuatro personas de ajuste no entrena: con ellas se escoge y se calibra la cabeza de sonido."""
    quien = persona(autor)
    return hashlib.sha256(f"valida-{quien}".encode()).digest()[0] % 4 == 0 and quien not in otras_cuentas()
