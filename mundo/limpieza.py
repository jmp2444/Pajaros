"""Cuida que nada del examen se cuele en el entrenamiento por la puerta de atras.

Repartir por persona no basta: la misma persona puede tener un nombre en Xeno-canto y otro en iNaturalist, y dos
amigos pueden grabar el mismo pajaro. Por eso, para entrenar se quita todo lo que sea de la misma especie, el mismo
dia y a menos de unos 5 km de algo del examen.
"""
import hashlib
from collections import defaultdict

from listar_sonido import persona

GRADOS = 0.05


def _sitio(x):
    try:
        return float(x["lat"]), float(x["lon"])
    except (TypeError, ValueError):
        return None


def choca(filas, examen, grados=GRADOS):
    """Para cada fila, si coincide con alguna del examen en especie, dia y sitio (sin sitio: basta especie y dia)."""
    por = defaultdict(list)
    for x in examen:
        por[x["especie"], x["fecha"][:10]].append(_sitio(x))
    sale = []
    for x in filas:
        s, otros = _sitio(x), por.get((x["especie"], x["fecha"][:10]), ())
        sale.append(any(s is None or o is None or (abs(s[0] - o[0]) < grados and abs(s[1] - o[1]) < grados) for o in otros))
    return sale


def limpiar(filas, examen):
    return [x for x, c in zip(filas, choca(filas, examen)) if not c]


def para_validar(autor):
    """Una de cada cuatro personas de ajuste no entrena: con ellas se escoge y se calibra la cabeza de sonido."""
    return hashlib.sha256(f"valida-{persona(autor)}".encode()).digest()[0] % 4 == 0
