"""Escoge las grabaciones para entrenar nuestra cabeza de sonido: pocas por especie, buenas y de muchas personas.

Fuentes:
  - la lista completa de Xeno-canto (936.817 grabaciones), que publica Naturalis para GBIF
  - lo que grabaron desde abril de 2026 las personas de "ajuste" y que no entro en la prueba

Reglas: ninguna persona del examen, ninguna grabacion de la prueba, y ninguna licencia que prohiba obras
derivadas (ND). Primero las de mejor calidad, sin otras especies de fondo y una por persona.

Uso: python mundo/listar_escuela.py [--por-especie 6]    -> mundo/datos/escuela_sonido.csv
     python mundo/listar_escuela.py --comunes            -> mundo/datos/comunes_sonido.csv
       una muestra al azar de lo que la gente subio desde abril de 2026, tal como lo subio: muchos mirlos y pocas
       rarezas. Ensena las aves comunes con muchos ejemplos y, con personas aparte, mide como le va con ellas.
     python mundo/listar_escuela.py --nuevas 20          -> mundo/datos/nuevas_sonido.csv
       hasta 20 por especie de lo subido desde abril de 2026, de personas distintas. Los modelos base se publicaron
       antes: con ellas se ven sus errores de verdad. Con las grabaciones viejas no, porque ya las habian oido.
Antes: descargar https://api.biodiversitydata.nl/v2/specimen/dwca/getDataSet/wildlife-sounds-birds
       en modelos_base/xeno_dwca/archivo.zip
"""
import argparse
import csv
import hashlib
import io
import re
import sys
import zipfile
from collections import Counter, defaultdict

from comun import BASE, DATOS, escribir, leer
from lista_maestra import AviList
from limpieza import para_validar
from listar_sonido import CAMPOS, CRUDO, parte_de, persona

ZIP = BASE / "xeno_dwca" / "archivo.zip"
DE_AFUERA = 4            # tope de grabaciones nuevas por especie


def tabla(z, nombre):
    csv.field_size_limit(sys.maxsize if sys.maxsize < 2**31 else 2**31 - 1)
    return csv.DictReader(io.TextIOWrapper(z.open(nombre), encoding="utf-8-sig", newline=""))


def nombrador():
    """Funcion que lleva cualquier nombre cientifico a nuestra lista, o a vacio."""
    avi = AviList(BASE / "avilist" / "avilist_2025.rda")
    nombres = [e["Scientific_name"] for e in avi.especies]
    pareja = {}
    for t in ("birdnet_fuente", "geo", "perch", "inat"):
        pareja |= {x["etiqueta"]: x["especie"] for x in leer(DATOS / f"etiquetas_{t}.csv") if x["especie"]}

    def especie_de(n, ingles=""):
        if n not in pareja:
            i, _ = avi.buscar(n, ingles=ingles)
            pareja[n] = nombres[i] if i >= 0 else ""
        return pareja[n]
    return especie_de


def comunes(entrena=9000, valida=1500, por_persona=12, por_especie=80):
    """Al azar entre lo subido, sin personas del examen ni nada que ya este en la prueba o en la escuela."""
    especie_de, usadas = nombrador(), {x["id"] for t in ("prueba_sonido", "escuela_sonido") for x in leer(DATOS / f"{t}.csv")}
    todas = [x for f in ("inat", "xeno") for x in leer(CRUDO / f"{f}.csv")]
    todas.sort(key=lambda x: hashlib.sha256(f"comunes-{x['id']}".encode()).digest())
    tope, sale = {"entrena": entrena, "valida": valida}, []
    personas, especies, van = Counter(), Counter(), Counter()
    for x in todas:
        parte, quien = "valida" if para_validar(x["autor"]) else "entrena", persona(x["autor"])
        if van[parte] >= tope[parte] or x["id"] in usadas or parte_de(x["autor"]) != "ajuste" or not x["licencia"] \
                or "nd" in re.split(r"[-/ ]", x["licencia"].lower()) or personas[quien] >= por_persona:
            continue
        e = especie_de(x["especie_fuente"])
        if not e or parte == "entrena" and especies[e] >= por_especie:
            continue
        personas[quien] += 1
        especies[e] += parte == "entrena"
        van[parte] += 1
        sale.append(x | {"especie": e, "parte": parte, "puesto": 0})
    escribir(DATOS / "comunes_sonido.csv", sale, ["parte", "especie", "puesto", *CAMPOS])
    for t in tope:
        f = [x for x in sale if x["parte"] == t]
        print(f"comunes, {t}: {len(f)} grabaciones de {len({x['especie'] for x in f})} especies y {len({persona(x['autor']) for x in f})} "
              f"personas; {dict(Counter(x['fuente'] for x in f))}")


def recientes(por_especie, por_persona=2):
    """Lo subido desde abril de 2026 por personas que no son del examen ni validan, por rondas: una de cada especie, luego
    otra de cada una, y asi. Se empieza por personas distintas."""
    especie_de = nombrador()
    usadas = {x["id"] for t in ("prueba_sonido", "comunes_sonido") for x in leer(DATOS / f"{t}.csv")}
    validan = {persona(x["autor"]) for x in leer(DATOS / "comunes_sonido.csv") if x["parte"] == "valida"} | {
        persona(x["autor"]) for x in leer(DATOS / "prueba_sonido.csv") if x["parte"] == "ajuste" and para_validar(x["autor"])}
    ya = {x["id"] for x in leer(DATOS / "escuela_sonido.csv")}             # las que ya se bajaron van primero
    grupos = defaultdict(list)
    for x in (x for f in ("inat", "xeno") for x in leer(CRUDO / f"{f}.csv")):
        quien = persona(x["autor"])
        if x["id"] in usadas or parte_de(x["autor"]) != "ajuste" or quien in validan or not x["licencia"] \
                or "nd" in re.split(r"[-/ ]", x["licencia"].lower()):
            continue
        e = especie_de(x["especie_fuente"])
        if e:
            grupos[e].append((x["id"] not in ya, hashlib.sha256(f"nuevas-{x['id']}".encode()).digest(), quien, x))
    sale = []
    for e, filas in grupos.items():
        van, orden = Counter(), []
        for falta, azar, quien, x in sorted(filas, key=lambda t: t[:2]):
            van[quien] += 1
            if van[quien] <= por_persona:
                orden.append((van[quien], falta, azar, x))
        sale += [x | {"especie": e, "parte": "entrena", "puesto": k} for k, (*_, x) in enumerate(sorted(orden, key=lambda t: t[:3])[:por_especie])]
    sale.sort(key=lambda x: x["puesto"])
    escribir(DATOS / "nuevas_sonido.csv", sale, ["parte", "especie", "puesto", *CAMPOS])
    print(f"nuevas: {len(sale)} grabaciones de {len(grupos)} especies y {len({persona(x['autor']) for x in sale})} personas; "
          f"{dict(Counter(x['fuente'] for x in sale))}; ya estaban bajadas {sum(x['id'] in ya for x in sale)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--por-especie", type=int, default=6)
    ap.add_argument("--comunes", action="store_true")
    ap.add_argument("--nuevas", type=int, default=0)
    args = ap.parse_args()
    if args.comunes:
        return comunes()
    if args.nuevas:
        return recientes(args.nuevas)
    especie_de, prueba = nombrador(), {x["id"] for x in leer(DATOS / "prueba_sonido.csv")}
    fuera, grupos = Counter(), defaultdict(list)
    with zipfile.ZipFile(ZIP) as z:
        sonido = {}
        for m in tabla(z, "Multimedia.txt"):
            if m["type"] == "Sound" and m["accessURI"]:
                seg = re.match(r"(\d+)\s*s", m["description"] or "")
                sonido[m["CoreId"]] = (m["accessURI"], int(m["Rating"] or 0), int(seg.group(1)) if seg else 0, m["license"])
        for o in tabla(z, "Occurrence.txt"):
            s = sonido.get(o["id"])
            quien = o["recordedBy"]
            if not s:
                fuera["sin audio publico"] += 1
            elif o["catalogNumber"] in prueba or parte_de(quien) == "examen":
                fuera["persona del examen o ya en la prueba"] += 1
            elif "ND" in s[3].upper().replace("-", " ").split():
                fuera["licencia sin obras derivadas"] += 1
            elif not s[3]:
                fuera["sin licencia"] += 1
            elif not 3 <= s[2] <= 240 or s[1] < 3:
                fuera["corta, larga o de mala calidad"] += 1
            else:
                e = especie_de(o["scientificName"] if len(o["scientificName"].split()) == 2 else f"{o['genus']} {o['specificEpithet']}",
                               o["vernacularName"])
                if not e:
                    fuera["especie sin pareja en AviList"] += 1
                    continue
                url = s[0]
                fondo = (o["Associated Taxa"] or "").removeprefix("has background sounds: ")
                # menos es mejor: calidad, fondo, y mp3 antes que wav porque pesa menos
                nota = (5 - s[1]) + (1.5 if fondo else 0) + (1 if url.lower().endswith(".wav") else 0)
                grupos[e].append((nota, int(re.sub(r"\D", "", o["catalogNumber"]) or 0) * 2654435761 % 2**32, {
                    "id": o["catalogNumber"], "fuente": "xeno-canto", "especie": e, "especie_fuente": o["scientificName"],
                    "autor": quien, "fecha": o["eventDate"][:10], "lat": o["latitudeDecimal"], "lon": o["longitudeDecimal"],
                    "pais": o["country"], "segundos": s[2], "tipo": o["behavior"], "fondo": fondo, "licencia": s[3], "url": url,
                    "pagina": o["references"]}))
    nuevas = defaultdict(list)
    for x in leer(CRUDO / "inat.csv"):
        e = especie_de(x["especie_fuente"])
        if e and x["id"] not in prueba and parte_de(x["autor"]) == "ajuste":
            nuevas[e].append((0, int(x["id"][2:]) * 2654435761 % 2**32, x | {"especie": e}))
    sale = []
    for lista, tope in ((grupos, args.por_especie), (nuevas, DE_AFUERA)):
        for e, filas in lista.items():
            por, orden = Counter(), []
            for nota, azar, x in sorted(filas, key=lambda t: t[:2]):
                por[persona(x["autor"])] += 1
                orden.append((por[persona(x["autor"])] * 2 + nota, azar, x))
            for k, (_, _, x) in enumerate(sorted(orden, key=lambda t: t[:2])[:tope]):
                sale.append(x | {"parte": "entrena", "puesto": k})
    sale.sort(key=lambda x: x["puesto"])                       # por rondas: si se corta, queda parejo
    escribir(DATOS / "escuela_sonido.csv", sale, ["parte", "especie", "puesto", *CAMPOS])
    print("fuera:", dict(fuera))
    c = Counter(x["especie"] for x in sale)
    print(f"escuela: {len(sale)} grabaciones de {len(c)} especies y {len({x['autor'] for x in sale})} personas; "
          f"{dict(Counter(x['fuente'] for x in sale))}; con una sola: {sum(v == 1 for v in c.values())}")


if __name__ == "__main__":
    main()
