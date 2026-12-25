"""Busca en Wikimedia Commons fotos de las aves que casi no tienen con que entrenar, y las baja.

Casi todas las fotos salen de iNaturalist, pero de muchas especies vivas no hay ninguna que sirva. Aqui se mira en Commons la
categoria de cada una (la de su nombre cientifico y la que diga Wikidata) y se deja lo que parece foto de un ave viva: JPG, tomada
entre 1990 y febrero de 2026, sin palabras de lamina, mapa, huevo o museo. Lo que Commons copio de iNaturalist solo se trae si no esta ya
en las otras listas. Despues limpieza.py saca lo que se parezca a los examenes.

Deja mundo/datos/fotos_commons.csv.gz, con las columnas de las otras listas mas el titulo del archivo en Commons, y las fotos en
data/mundo_fotos. El numero de cada foto es el de su pagina en Commons mas 10^12, para que no choque con los de iNaturalist.

En la categoria de un ave tambien hay paisajes, trampas de camara y estampillas. Por eso, despues de mirarlas, --revisar saca de la
lista las que el ojo no cree que tengan un ave:

  .venv/Scripts/python mundo/listar_commons.py [--hasta 11] [--tope 15]
  .venv-gpu/Scripts/python mundo/ver_fotos.py --lista mundo/datos/fotos_commons.csv.gz
  .venv/Scripts/python mundo/listar_commons.py --revisar
"""
import argparse
import csv
import gzip
import html
import json
import re
import time
from collections import defaultdict

import numpy as np
import requests

from comun import CABECERA, CALCULOS, DATOS, aves
from fotos import CARPETA, leer_lista, ruta_foto
from limpieza import cuales_limpias, sin_derivadas

SALIDA, CRUDO = DATOS / "fotos_commons.csv.gz", DATOS / "crudo" / "commons.json"
CAMPOS = ["parte", "especie", "foto", "ext", "persona", "autor", "licencia", "lat", "lon", "fecha", "titulo", "url"]
NO_ES = re.compile(r"\b(map|range|distribution|egg|eggs|nest|nests|skull|skeleton|bones?|specimens?|skins?|holotype|syntype|lectotype|museum|naturalis|mus[eé]um|"
                   r"nhm|mhnt|zoologicum|taxiderm\w*|stuffed|mounted|feathers?|stamps?|illustrations?|drawings?|paintings?|plates?|lithographs?|engravings?|watercolou?rs?|"
                   r"keulemans|gould|monograph|biodiversity heritage|sculptures?|logo|coat of arms|sonograms?|spectrograms?|fossils?)\b", re.I)
SIRVE = re.compile(r"^(cc0|cc[ -]by([ -]sa)?|public domain|pdm|no restrictions|attribution)", re.I)
s = requests.Session()
s.headers.update(CABECERA)


def pedir(url, metodo="get", intentos=8, pausa=2, **k):
    """Una consulta cada dos segundos; si el servidor pide esperar, se espera lo que diga."""
    for i in range(intentos):
        time.sleep(pausa)
        try:
            r = getattr(s, metodo)(url, timeout=60, **k)
        except requests.RequestException as e:
            que = type(e).__name__
            time.sleep(10)
            continue
        if r.status_code == 200:
            return r
        que = r.status_code
        if que in (400, 403, 404, 410):
            break
        time.sleep(int(r.headers.get("retry-after") or 20) + 5)
    print("no se pudo:", que, url[:90], flush=True)


def categorias(especies):
    """{especie: categorias de Commons}: la de su nombre, y las que diga Wikidata por el nombre o por el codigo de eBird."""
    sale, por = {a["nombre_cientifico"]: {a["nombre_cientifico"]} for a in especies}, {a["codigo_ebird"]: a["nombre_cientifico"] for a in especies if a["codigo_ebird"]}
    for i in range(0, len(especies), 200):
        lote = especies[i:i + 200]
        q = ("SELECT ?n ?c ?cat ?img WHERE { { VALUES ?n {" + " ".join(f'"{a["nombre_cientifico"]}"' for a in lote) + "} ?t wdt:P225 ?n } UNION { VALUES ?c {"
             + " ".join(f'"{a["codigo_ebird"]}"' for a in lote if a["codigo_ebird"]) + "} ?t wdt:P3444 ?c } ?t wdt:P373 ?cat }")
        r = pedir("https://query.wikidata.org/sparql", "post", data={"query": q, "format": "json"})
        for b in r.json()["results"]["bindings"] if r else []:
            n = b["n"]["value"] if "n" in b else por.get(b["c"]["value"])
            if n in sale:
                sale[n].add(b["cat"]["value"])
        time.sleep(1)
    return sale


def api(**p):
    r = pedir("https://commons.wikimedia.org/w/api.php", "post", data={"action": "query", "format": "json", "formatversion": 2} | p)
    return r.json() if r else {}


def con_archivos(categorias):
    """{categoria: numero de su pagina} de las que existen y tienen algun archivo."""
    sale = {}
    for i in range(0, len(categorias), 50):
        r = api(titles="|".join(f"Category:{c}" for c in categorias[i:i + 50]), prop="categoryinfo")
        sale |= {p["title"].split(":", 1)[1]: p["pageid"] for p in r.get("query", {}).get("pages", []) if "pageid" in p and p.get("categoryinfo", {}).get("files")}
    return sale


def archivos(numeros, juntas=20):
    """Los archivos JPG de esas categorias, de a varias por consulta. Cada archivo dice en que categorias esta."""
    sale = {}
    for i in range(0, len(numeros), juntas):
        sigue = {}
        while True:
            r = api(generator="search", gsrsearch="incategory:" + "|".join(f"id:{n}" for n in numeros[i:i + juntas]) + " filemime:jpeg", gsrnamespace=6, gsrlimit=100, prop="imageinfo",
                    iiprop="url|extmetadata|mime|size", iiurlwidth=500, iiextmetadatafilter="DateTimeOriginal|DateTime|LicenseShortName|Artist|Categories|Credit|ImageDescription|GPSLatitude|GPSLongitude", **sigue)
            sale |= {p["pageid"]: p for p in r.get("query", {}).get("pages", []) if p.get("imageinfo")}
            sigue = r.get("continue") or {}
            if not sigue or len(sale) > 60000:
                break
        print(f"{min(i + juntas, len(numeros))}/{len(numeros)} categorias, {len(sale)} archivos", flush=True)
    return list(sale.values())


def texto(m, clave):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", str(m.get(clave, {}).get("value", "")))).split())


def fila(especie, p, tenemos=()):
    """La foto como una fila de las listas, o por que no sirve. tenemos: los numeros de las fotos de iNaturalist que ya estan."""
    i = (p.get("imageinfo") or [{}])[0]
    m = i.get("extmetadata", {})
    # de las que miden menos de 500 pixeles no hay miniatura, y Commons no deja bajar originales a un programa
    if i.get("mime") != "image/jpeg" or min(i.get("width", 0), i.get("height", 0)) < 300 or "/thumb/" not in i.get("thumburl", ""):
        return "no es JPG o es muy pequena"
    if NO_ES.search(" ".join([p["title"], *(texto(m, k) for k in ("Categories", "Credit", "ImageDescription"))])):
        return "lamina, mapa o museo"
    copia = re.search(r"inaturalist\.org/photos/(\d+)", m.get("Credit", {}).get("value", "")) or "naturalist" in texto(m, "Categories") and re.search(r"(\d{6,})\.jpe?g$", p["title"], re.I)
    if copia and int(copia[1]) in tenemos:
        return "ya estaba en iNaturalist"
    licencia = texto(m, "LicenseShortName")
    if not SIRVE.match(licencia) or sin_derivadas(licencia) or re.search(r"\bnc\b", licencia.lower()):
        return "licencia"
    d = texto(m, "DateTimeOriginal")
    dia = re.search(r"\b((?:19|20)\d\d)[-:](\d\d)[-:](\d\d)", d)
    ano = re.search(r"\b((?:19|20)\d\d)\b", d)
    fecha = "-".join(dia.groups()) if dia else f"{ano[1]}-00-00" if ano else "" if re.match("public|pdm", licencia, re.I) else texto(m, "DateTime")[:10]     # sin fecha, la de subirla
    if not "1990" <= fecha < ("2026-03-01" if dia else "2026"):
        return "fecha"
    autor = texto(m, "Artist")[:100] or "sin nombre"
    lat, lon = (texto(m, k) if re.fullmatch(r"-?\d+(\.\d+)?", texto(m, k)) else "" for k in ("GPSLatitude", "GPSLongitude"))
    return {"parte": "entrena", "especie": especie, "foto": 10 ** 12 + p["pageid"], "ext": "jpg", "persona": f"commons {autor}", "autor": autor,
            "licencia": "PD" if re.match("public|pdm|no rest", licencia, re.I) else licencia, "lat": lat, "lon": lon, "fecha": fecha, "titulo": p["title"], "url": i["thumburl"]}


def escribir_lista(filas):
    with gzip.open(SALIDA, "wt", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        w.writeheader()
        w.writerows(filas)
    print(f"LISTAS {len(filas)} fotos de {len({x['especie'] for x in filas})} especies", flush=True)


def revisar(pierde=0.02):
    """Deja las que parecen tener un ave. El corte es el que deja pasar al 98 % de las fotos de ajuste, que todas tienen una."""
    from decidir import cabeza_foto
    from ojo import NOMBRE, normalizar
    c, notas = cabeza_foto(), {}
    for lista, parte in (("fotos_mundo", "ajuste"), ("fotos_commons", "entrena")):
        notas[lista] = {}
        for p in sorted((CALCULOS / lista / NOMBRE).glob(f"{parte}-*.npz")):
            with np.load(p) as z:
                notas[lista] |= dict(zip(z["foto"].tolist(), (normalizar(z["vector"]) @ c["w_ave"] + c["b_ave"]).tolist()))
    corte, filas = np.quantile(list(notas["fotos_mundo"].values()), pierde), leer_lista(SALIDA)
    quedan = [x for x in filas if notas["fotos_commons"].get(int(x["foto"]), -np.inf) >= corte]
    print(f"sin ave a la vista, o sin mirar: {len(filas) - len(quedan)} de {len(filas)}")
    escribir_lista(quedan)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--revisar", action="store_true", help="saca de la lista las que no parecen tener un ave")
    ap.add_argument("--hasta", type=int, default=11, help="se buscan las especies que tengan hasta esa cantidad de fotos")
    ap.add_argument("--tope", type=int, default=15, help="cuantas fotos de cada una")
    args = ap.parse_args()
    if args.revisar:
        return revisar()
    tenemos = [cuales_limpias(x) for x in ("fotos_mundo", "fotos_extra")]
    hay, tenemos = sum(np.bincount(e, minlength=len(aves())) for _, e in tenemos), {n for f, _ in tenemos for n in f.tolist()}
    faltan = [a for a, n in zip(aves(), hay) if n <= args.hasta and a["extinta"] != "1"]
    print(f"{len(faltan)} especies vivas con {args.hasta} fotos o menos", flush=True)
    if not CRUDO.exists():
        de = categorias(faltan)
        numeros = con_archivos(sorted({c for q in de.values() for c in q}))
        por = {c: e for e, q in de.items() for c in q if c in numeros}
        print(f"{len(set(por.values()))} especies tienen algo en Commons", flush=True)
        CRUDO.parent.mkdir(parents=True, exist_ok=True)
        CRUDO.write_text(json.dumps({"por": por, "archivos": archivos(sorted(numeros.values()))}, ensure_ascii=False), encoding="utf-8")
    crudo, suyos = json.loads(CRUDO.read_text(encoding="utf-8")), defaultdict(list)
    for p in crudo["archivos"]:
        for e in {crudo["por"][c] for c in texto(p["imageinfo"][0].get("extmetadata", {}), "Categories").split("|") if c in crudo["por"]}:
            suyos[e].append(p)
    inicio = time.time()
    filas, no, ya = [], {}, set()
    for a in faltan:
        suyas = []
        for p in suyos[a["nombre_cientifico"]]:
            x = fila(a["nombre_cientifico"], p, tenemos)
            if isinstance(x, str):
                no[x] = no.get(x, 0) + 1
            elif x["foto"] not in ya:
                suyas.append(x)
        # primero una de cada autor y dia: diez fotos del mismo rato ensenan casi lo mismo que una
        vistas, orden = {}, []
        for x in suyas:
            k = x["autor"], x["fecha"]
            vistas[k] = vistas.get(k, -1) + 1
            orden.append((vistas[k], x["foto"], x))
        suyas = [x for _, _, x in sorted(orden, key=lambda t: t[:2])][:args.tope]
        ya |= {x["foto"] for x in suyas}
        filas += suyas
    print(f"{len(filas)} fotos de {len({x['especie'] for x in filas})} especies. Por fuera: {no}", flush=True)
    van = []
    for i, x in enumerate(filas, 1):
        p = ruta_foto(x, CARPETA)
        if not p.exists():
            r = pedir(x["url"], pausa=0.3, intentos=4)
            if r is None or not r.headers.get("content-type", "").startswith("image/jpeg"):
                continue
            p.parent.mkdir(parents=True, exist_ok=True)
            t = p.with_suffix(".jpg.parcial")
            t.write_bytes(r.content)
            t.replace(p)
        van.append(x)
        if i % 200 == 0 or i == len(filas):
            print(f"{i}/{len(filas)} fotos, {time.time() - inicio:.0f} s", flush=True)
    escribir_lista(van)


if __name__ == "__main__":
    main()
