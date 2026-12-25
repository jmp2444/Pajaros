"""Rearma la parte de iNaturalist del examen de sonido con grabaciones que ya estan en el disco.

El 25 de diciembre de 2026 iNaturalist dejo de entregar audios: en un dia se habian bajado 25 GB y su tope es de 24.
Faltaban las 5.214 grabaciones suyas del examen. Se cambian antes de que nadie las oiga ni las mida: una de cada cinco
personas de iNaturalist que no validan sale de TODAS las listas para entrenar y pasa al examen, de dos maneras:

  prueba_sonido.csv    hasta 3 grabaciones por especie, primero una por persona, igual que el sorteo original
  comunes_sonido.csv   lo que esas personas subieron a iNaturalist, al azar y sin emparejar especies: casi todo aves comunes

Las 5.214 originales quedan en la lista como "examen_pendiente", sin oir: sirven para un segundo examen.

Uso: python mundo/listar_examen.py
"""
import hashlib
import os
import random
from collections import Counter, defaultdict

from bajar_sonidos import ruta_de
from comun import DATOS, RAIZ, escribir, leer
from entrenar_oido import validan
from listar_sonido import CAMPOS, POR_ESPECIE, SEMILLA, persona


def al_examen(autor):
    """Una de cada cinco personas, siempre las mismas."""
    return hashlib.sha256(f"examen-{persona(autor)}".encode()).digest()[0] % 5 == 0


def main():
    carpeta = RAIZ / "data" / "mundo_sonido"
    disco, no = {e.name for e in os.scandir(carpeta)}, validan()
    sirve = lambda x: (x["fuente"] == "inaturalist" and al_examen(x["autor"]) and persona(x["autor"]) not in no
                       and ruta_de(x, carpeta).name in disco)
    prueba, comunes = leer(DATOS / "prueba_sonido.csv"), leer(DATOS / "comunes_sonido.csv")
    if any(x["parte"] == "examen_pendiente" for x in prueba):
        raise SystemExit("El examen ya se habia rearmado: no se toca otra vez.")
    grupos, vistas = defaultdict(list), set()
    for x in prueba + leer(DATOS / "nuevas_sonido.csv"):
        clave = x["especie"], persona(x["autor"]), x["fecha"], x["lat"][:6], x["lon"][:6]
        if x["parte"] in ("ajuste", "entrena") and sirve(x) and clave not in vistas:
            vistas.add(clave)
            grupos[x["especie"]].append(x)
    azar, nuevas = random.Random(SEMILLA), []
    for especie in sorted(grupos):
        filas, van, orden = sorted(grupos[especie], key=lambda x: x["id"]), Counter(), []
        azar.shuffle(filas)
        for x in filas:
            van[x["autor"]] += 1
            orden.append((van[x["autor"]], len(orden), x))
        nuevas += [x | {"parte": "examen"} for _, _, x in sorted(orden, key=lambda t: t[:2])[:POR_ESPECIE]]
    ya = {x["id"] for x in nuevas}
    for x in prueba:
        if x["parte"] == "examen" and x["fuente"] == "inaturalist":
            x["parte"] = "examen_pendiente"
    escribir(DATOS / "prueba_sonido.csv", [x for x in prueba if x["id"] not in ya] + nuevas, ["parte", "especie", *CAMPOS])
    for x in comunes:
        if x["parte"] == "entrena" and sirve(x) and x["id"] not in ya:
            x["parte"] = "examen"
    escribir(DATOS / "comunes_sonido.csv", comunes, ["parte", "especie", "puesto", *CAMPOS])
    for t in ("prueba_sonido", "comunes_sonido"):
        f = [x for x in leer(DATOS / f"{t}.csv") if x["parte"] == "examen"]
        print(f"{t}, examen: {len(f)} grabaciones de {len({x['especie'] for x in f})} especies y {len({persona(x['autor']) for x in f})} "
              f"personas; {dict(Counter(x['fuente'] for x in f))}")


if __name__ == "__main__":
    main()
