"""Encuentra el mismo audio subido dos veces, aunque cada sitio le haya pegado su propia etiqueta al archivo.

De cada archivo del examen, y de los que entrenan o validan, lee un pedazo de 64 KB y saca unas 30 marcas que solo dependen del
contenido. Dos archivos con 10 marcas iguales o mas son el mismo.

Uso: python mundo/audios_repetidos.py     (dos minutos)
Deja mundo/datos/audios_repetidos.csv con las parejas donde al menos uno es del examen. mundo/medir_sonido.py cuenta una sola
vez cada audio, y ninguna si las dos veces lo anotaron con una especie distinta.
"""
import os
from collections import Counter, defaultdict

import numpy as np

from bajar_sonidos import ruta_de
from comun import DATOS, RAIZ, escribir, leer
from entrenar_oido import ENTRENA, las_que_validan, para_entrenar

CARPETA = RAIZ / "data" / "mundo_sonido"
LARGO, DESDE, IGUALES = 65_536, 60_000, 10
MEZCLA = np.array([0x9E3779B97F4A7C15, 0xC2B2AE3D27D4EB4F, 0x165667B19E3779F9, 1], np.uint64)


def marcas(b):
    """Numeros que salen de los sitios donde el contenido cumple una regla fija: no dependen de cuanto este corrido el archivo."""
    if len(b) < 2100:
        return np.zeros(0, np.uint64)
    w = np.ndarray((len(b) - 7,), "<u8", b, 0, (1,))
    a = np.flatnonzero((w[:len(b) - 31] * MEZCLA[0]) >> np.uint64(53) == 0)
    a = [j for j in a[::max(1, len(a) // 100)].tolist() if len(set(b[j:j + 32])) >= 14]        # un pedazo en silencio se repite mucho
    a = np.array(a, int)
    return np.unique(np.bitwise_xor.reduce([w[a + 8 * k] * MEZCLA[k] for k in range(4)])) if len(a) else np.zeros(0, np.uint64)


def pedazo(ruta):
    largo = os.path.getsize(ruta)
    with open(ruta, "rb") as f:
        f.seek(DESDE if largo >= DESDE + LARGO else max(0, largo - LARGO))
        return f.read(LARGO)


def main():
    examen = {x["id"]: x for t in ("prueba_sonido", "comunes_sonido") for x in leer(DATOS / f"{t}.csv") if x["parte"] == "examen"}
    otros = {x["id"]: x for t, p, _ in ENTRENA for x in leer(DATOS / f"{t}.csv") if x["parte"] == p and para_entrenar(x)}
    otros |= {x["id"]: x for x in las_que_validan()}
    filas = [x for x in [*examen.values(), *otros.values()] if ruta_de(x, CARPETA).exists()]
    de_quien, juntas = defaultdict(list), Counter()
    for i, x in enumerate(filas):
        for m in marcas(pedazo(ruta_de(x, CARPETA))).tolist():
            de_quien[m].append(i)
    for v in de_quien.values():
        if 2 <= len(v) <= 40:
            juntas.update((a, b) for n, a in enumerate(v) for b in v[n + 1:])
    sale = []
    for (a, b), n in sorted(juntas.items()):
        a, b = filas[a], filas[b]
        if n >= IGUALES and a["id"] in examen:
            sale.append({"id": a["id"], "especie": a["especie"], "autor": a["autor"], "otro_id": b["id"], "otra_especie": b["especie"],
                         "otro_autor": b["autor"], "otro_es": "examen" if b["id"] in examen else "entrena o valida", "marcas": n})
    escribir(DATOS / "audios_repetidos.csv", sale, ["id", "especie", "autor", "otro_id", "otra_especie", "otro_autor", "otro_es", "marcas"])
    print(f"{len(filas)} archivos, {len(sale)} parejas iguales con el examen: {dict(Counter(x['otro_es'] for x in sale))}; "
          f"{sum(x['especie'] != x['otra_especie'] for x in sale)} con dos especies distintas")


if __name__ == "__main__":
    main()
