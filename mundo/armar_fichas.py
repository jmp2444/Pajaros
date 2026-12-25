"""Arma la ficha en espanol de cada especie de la lista maestra: como se llama, como reconocerla y como canta.

De donde sale cada cosa. Todo se baja una sola vez a modelos_base/fichas/, que no va a git:
  nombre_es   taxonomia BirdNET+ (los nombres de SEO/BirdLife que usa eBird), lista del IOC, Wikidata,
              iNaturalist y Wikipedia, en ese orden. Si ninguna lo trae, queda vacio
  nombre_co   el que se usa en Colombia, si es otro. Votan las listas de fauna que publican las entidades del
              pais en SiB Colombia / GBIF (un voto por entidad), iNaturalist y Wikipedia
  resumen_es  frases del articulo de Wikipedia en espanol, sin los nombres repetidos ni la taxonomia. Solo se
              recorta, no se redacta nada. Las escoge resumir() con puntos; las de unas aves muy vistas se
              escogieron a mano (mundo/datos/resumenes_a_mano.txt). Si el articulo dice poco o no hay, la traduccion
              del articulo en ingles que trae BirdNET+, y si tampoco, el sitio donde vive segun Wikidata. AVONET
              (medidas de cada especie) solo sirve para descartar pesos y largos imposibles
  canto_*     Xeno-canto, del mismo archivo que usa listar_escuela.py

Uso, en este orden. Cada paso se puede cortar y volver a correr:
  python mundo/armar_fichas.py bajar      taxonomia, IOC, Wikidata, AVONET, Wikipedia y listas de Colombia (hora y media)
  python mundo/armar_fichas.py cantos     las mejores grabaciones de cada especie (tres minutos)
  python mundo/armar_fichas.py enlaces    comprueba enlaces y busca el mp3 de las que estan en wav (una hora)
  python mundo/armar_fichas.py armar      -> mundo/datos/fichas.csv (cuatro minutos y 320 MB de memoria)
"""
import argparse
import csv
import heapq
import html
import io
import json
import os
import random
import re
import time
import unicodedata
import zipfile
from collections import Counter, defaultdict
from functools import lru_cache
from urllib.parse import unquote

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")      # sin esto, abrir numpy aparta medio giga de memoria

import numpy as np
import openpyxl
import requests

from comun import BASE, CABECERA, DATOS, aves, escribir, leer
from lista_maestra import PROPIOS, AviList, raiz_epiteto

F = BASE / "fichas"
XENO = BASE / "xeno_dwca" / "archivo.zip"
WIKI = "https://es.wikipedia.org/w/api.php"
ACO = "https://ipt.biodiversidad.co/sib/archive.do?r=aco_listaavescolombia2017"       # aves de Colombia, doi 10.15472/qhsz0p
CAMPOS = ["indice", "nombre_cientifico", "nombre_es", "fuente_nombre", "nombre_co", "fuente_co", "resumen_es", "resumen_url",
          "fuente_resumen", "canto_url", "canto_pagina", "canto_autor", "canto_licencia", "canto_tipo"]
MAXIMO = 220                    # letras del resumen
PAUSA = 4.5                     # segundos entre pedidos a Wikipedia: sin cuenta deja unos 12 por minuto
csv.field_size_limit(2**31 - 1)
S = requests.Session()
S.headers.update(CABECERA)


# ---------- lo compartido
def pedir(url, metodo="GET", **k):
    """Una peticion con paciencia: respeta 429, Retry-After y maxlag. None si no hubo forma."""
    for intento in range(8):
        try:
            r = S.request(metodo, url, timeout=180, **k)
        except requests.RequestException:
            time.sleep(5 * (intento + 1))
            continue
        lento = "json" in r.headers.get("Content-Type", "") and '"maxlag"' in r.text[:200]
        if lento or r.status_code in (429, 500, 502, 503, 504):
            espera = r.headers.get("Retry-After", "")
            time.sleep(min(int(espera) if espera.isdigit() else 10 * (intento + 1), 300) + 1)
            continue
        return r
    return None


def lineas(ruta):
    """Los registros de un .jsonl. Nada si todavia no existe."""
    if ruta.exists():
        with open(ruta, encoding="utf-8") as f:
            for renglon in f:
                yield json.loads(renglon)


def anotar(f, registro):
    f.write(json.dumps(registro, ensure_ascii=False) + "\n")


def clave(s):
    """Solo letras, sin tildes ni mayusculas, para comparar nombres."""
    s = unicodedata.normalize("NFKD", (s or "").lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z]", "", s)


def suena(palabra):
    """Clave de como suena una palabra: junta gorgi y gorji, rabirojo y rabirrojo, Iguaza e Iguasa."""
    s = clave(palabra)
    for a, b in (("qu?", "k"), ("ch", "x"), ("h", ""), ("v", "b"), ("z", "s"), (r"c(?=[ei])", "s"), (r"g(?=[ei])", "j"),
                 ("c", "k"), ("ll", "y"), (r"(.)\1", r"\1"), ("bientri", "bentri")):
        s = re.sub(a, b, s)
    return s


def oido(nombre):
    """Lo mismo para un nombre completo, sin "de" ni "la" y sin la terminacion: 'Tangara de cabeza negra' = 'tangara cabeza negra'."""
    p = [suena(w) for w in re.findall(r"[^\s-]+", (nombre or "").lower()) if w not in ("de", "del", "la", "las", "los", "el")]
    return re.sub(r"[oa]s?$", "", "".join(p))


@lru_cache(maxsize=1)
def avilist():
    return AviList(BASE / "avilist" / "avilist_2025.rda")


@lru_cache(maxsize=1)
def sinonimos():
    """Nombre cientifico en cualquiera de los modelos -> indice en la lista maestra, segun las tablas ya revisadas."""
    pareja = {}
    for t in ("birdnet_fuente", "geo", "perch", "inat"):
        pareja |= {x["etiqueta"]: int(x["avilist"]) for x in leer(DATOS / f"etiquetas_{t}.csv") if x["especie"]}
    return pareja


# ---------- paso 1: bajar
def bajar_taxonomia():
    """Lo que sirve de la taxonomia BirdNET+ (201 MB de JSON), una linea por ave."""
    origen, destino = next((BASE / "zenodo" / "x_taxonomy").glob("*.json")), F / "birdnet_es.jsonl"
    if destino.exists():
        return
    with open(origen, encoding="utf-8") as f, open(destino, "w", encoding="utf-8") as g:
        pedazo = []
        for renglon in f:
            if renglon.startswith("  {"):
                pedazo = ["{"]
            elif renglon.startswith("  }"):
                x = json.loads("".join(pedazo) + "}")
                pedazo = []
                if x["taxon_group"] == "Aves":
                    wiki = x["wikipedia_urls"] or {}
                    anotar(g, {"n": x["scientific_name"], "alias": x["scientific_name_aliases"], "ebird": x["ebird_code"],
                               "en": x["common_names"].get("en") or x["common_name"], "es": {"es": x["common_names"].get("es", "")},
                               "des": x["descriptions"].get("es", ""), "fuente": (x["description_sources"] or {}).get("es"),
                               "wiki": {k: v for k, v in wiki.items() if k in ("es", "en")}, "q": x["wikidata_qid"]})
            elif pedazo:
                pedazo.append(renglon)


def bajar_ioc():
    """La lista multilingue del IOC, la ultima que salio: [nombre cientifico, ingles, espanol]."""
    destino = F / "ioc" / "ioc_es.json"
    if destino.exists():
        return
    destino.parent.mkdir(parents=True, exist_ok=True)
    r = pedir("https://worldbirdnames.org/Multiling%20IOC%2015.2.xlsx")
    hoja = openpyxl.load_workbook(io.BytesIO(r.content), read_only=True).worksheets[0].iter_rows(values_only=True)
    cabeza = next(hoja)
    col = [next(k for k, c in enumerate(cabeza) if c and str(c).startswith(t)) for t in ("IOC", "English", "Spanish")]
    destino.write_text(json.dumps([[f[c] for c in col] for f in hoja if f[col[0]]], ensure_ascii=False), encoding="utf-8")


def bajar_wikidata():
    """Por nombre cientifico: articulo en espanol, nombres comunes (P1843) y descripcion."""
    ruta = F / "wikidata.jsonl"
    hechos = {x["n"] for x in lineas(ruta)}
    faltan = [a["nombre_cientifico"] for a in aves() if a["nombre_cientifico"] not in hechos]
    with open(ruta, "a", encoding="utf-8") as f:
        for k in range(0, len(faltan), 200):
            lote = faltan[k:k + 200]
            r = pedir("https://query.wikidata.org/sparql", "POST", headers={"Accept": "application/sparql-results+json"}, data={
                "query": "SELECT ?n ?i ?p ?v WHERE { VALUES ?n { " + " ".join(json.dumps(n) for n in lote) + """ } ?i wdt:P225 ?n .
                    { ?a schema:about ?i ; schema:isPartOf <https://es.wikipedia.org/> ; schema:name ?v . BIND("wiki" AS ?p) }
                    UNION { ?i schema:description ?v FILTER(LANG(?v) = "es") BIND("des" AS ?p) }
                    UNION { ?i wdt:P1843 ?v FILTER(STRSTARTS(LANG(?v), "es")) BIND("comun" AS ?p) }
                    UNION { ?i wdt:P225 ?v BIND("taxon" AS ?p) } }"""})
            sale = {}
            for b in r.json()["results"]["bindings"]:
                n, q = b["n"]["value"], b["i"]["value"].rsplit("/", 1)[1]
                x = sale.setdefault((n, q), {"n": n, "q": q, "wiki": [], "des": [], "comun": [], "taxon": []})
                x[b["p"]["value"]].append(b["v"]["value"])
            hay = {n for n, _ in sale}
            for x in [*sale.values(), *({"n": n, "q": ""} for n in lote if n not in hay)]:
                anotar(f, x)
            f.flush()
            print(f"wikidata {k + len(lote)}/{len(faltan)}", flush=True)
            time.sleep(1.5)


def bajar_sitios():
    """De donde es endemica o donde vive cada especie segun Wikidata (P183 y P9714), para las que no tienen articulo que lo diga."""
    ruta = F / "wikidata_sitios.jsonl"
    hechos = {x["n"] for x in lineas(ruta)}
    faltan = [a["nombre_cientifico"] for a in aves() if a["nombre_cientifico"] not in hechos]
    with open(ruta, "a", encoding="utf-8") as f:
        for k in range(0, len(faltan), 100):
            lote = faltan[k:k + 100]
            r = pedir("https://query.wikidata.org/sparql", "POST", headers={"Accept": "application/sparql-results+json"}, data={
                "query": "SELECT ?n ?p ?v WHERE { VALUES ?n { " + " ".join(json.dumps(n) for n in lote) + """ } ?i wdt:P225 ?n .
                    { ?i wdt:P183 ?x . ?x rdfs:label ?v . FILTER(LANG(?v) = "es") BIND("endemica" AS ?p) } UNION
                    { ?i wdt:P9714 ?x . ?x rdfs:label ?v . FILTER(LANG(?v) = "es") BIND("vive" AS ?p) } }"""})
            sale = {n: {"n": n, "endemica": [], "vive": []} for n in lote}
            for b in r.json()["results"]["bindings"]:
                x = sale[b["n"]["value"]][b["p"]["value"]]
                if b["v"]["value"] not in x:
                    x.append(b["v"]["value"])
            for x in sale.values():
                anotar(f, x)
            f.flush()
            time.sleep(1.5)


def bajar_avonet():
    """Peso y medidas de cada especie (AVONET, CC BY 4.0): sirven para no repetir los errores de medida de los articulos."""
    destino = F / "avonet" / "medidas.json"
    if destino.exists():
        return
    destino.parent.mkdir(parents=True, exist_ok=True)
    libro, sale = openpyxl.load_workbook(io.BytesIO(pedir("https://ndownloader.figshare.com/files/34480856").content), read_only=True), {}
    for hoja, columna in (("AVONET1_BirdLife", "Species1"), ("AVONET2_eBird", "Species2")):
        filas = libro[hoja].iter_rows(values_only=True)
        cabeza = list(next(filas))
        col = [cabeza.index(c) for c in (columna, "Mass", "Wing.Length", "Tail.Length", "Beak.Length_Culmen", "Tarsus.Length")]
        for f in filas:
            n, *x = [f[c] for c in col]
            if n and all(isinstance(v, (int, float)) and v > 0 for v in x):
                sale.setdefault(n, x)
    destino.write_text(json.dumps(sale), encoding="utf-8")


# articulos que siguen con el nombre de antes y a los que no lleva ninguna de las fuentes
OTRO_TITULO = {"Ninox albifacies": "Sceloglaux albifacies", "Otus grucheti": "Mascarenotus grucheti", "Otus murivorus": "Mascarenotus murivorus",
               "Otus sauzieri": "Mascarenotus sauzieri", "Eudyptes filholi": "Eudyptes chrysocome filholi"}


def titulos():
    """Todos los titulos que vale la pena pedirle a Wikipedia: el nombre cientifico y los enlaces de Wikidata y BirdNET+."""
    t = dict.fromkeys([a["nombre_cientifico"] for a in aves()] + list(OTRO_TITULO.values()), 1)
    for x in lineas(F / "wikidata.jsonl"):
        t |= {w: 1 for w in x.get("wiki", [])}
    for x in lineas(F / "birdnet_es.jsonl"):
        t[x["n"]] = 1
        if x["wiki"].get("es"):
            t[unquote(x["wiki"]["es"].split("/wiki/")[1]).replace("_", " ")] = 1
    return [x for x in t if x and "|" not in x]


def bajar_wikipedia():
    """La introduccion de cada articulo, 20 por pedido, y a que pagina llega cada titulo."""
    ruta = F / "wikipedia_es.jsonl"
    ya = {x["pedido"] for x in lineas(ruta)}
    faltan = [t for t in titulos() if t not in ya]
    with open(ruta, "a", encoding="utf-8") as f:
        for k in range(0, len(faltan), 20):
            lote = faltan[k:k + 20]
            d = pedir(WIKI, "POST", data={
                "action": "query", "prop": "extracts|pageprops|info", "exintro": 1, "explaintext": 1, "exlimit": 20,
                "redirects": 1, "inprop": "url", "ppprop": "wikibase_item|disambiguation", "titles": "|".join(lote),
                "format": "json", "formatversion": 2, "maxlag": 5}).json()["query"]
            paso = {x["from"]: x["to"] for x in d.get("normalized", [])}
            sigue = {x["from"]: x["to"] for x in d.get("redirects", [])}
            pagina = {p["title"]: p for p in d.get("pages", [])}
            for t in lote:
                x = paso.get(t, t)
                for _ in range(4):
                    x = sigue.get(x, x)
                p = pagina.get(x, {"missing": True})
                props = p.get("pageprops", {})
                anotar(f, {"pedido": t, "titulo": "" if p.get("missing") else p["title"], "id": p.get("pageid"),
                           "rev": p.get("lastrevid"), "url": p.get("fullurl", ""), "q": props.get("wikibase_item", ""),
                           "ambigua": "disambiguation" in props, "texto": p.get("extract") or ""})
            f.flush()
            if k % 1000 == 0:
                print(f"wikipedia {k + len(lote)}/{len(faltan)}", flush=True)
            time.sleep(PAUSA)


def bajar_articulos():
    """El articulo completo de cada pagina, 50 por pedido: de sus secciones salen el tamano, los colores y el sitio."""
    ruta = F / "wikitexto_es.jsonl"
    ya = {x["id"] for x in lineas(ruta)}
    faltan = sorted({x["id"] for x in lineas(F / "wikipedia_es.jsonl") if x["id"] and not x["ambigua"]} - ya)
    with open(ruta, "a", encoding="utf-8") as f:
        for k in range(0, len(faltan), 50):
            pide, sigue, listos = {
                "action": "query", "prop": "revisions", "rvprop": "content|ids", "rvslots": "main", "format": "json",
                "formatversion": 2, "maxlag": 5, "pageids": "|".join(map(str, faltan[k:k + 50]))}, {}, set()
            while sigue is not None:
                d = pedir(WIKI, "POST", data=pide | sigue).json()
                for p in d["query"]["pages"]:
                    if p.get("revisions") and p["pageid"] not in listos:
                        listos.add(p["pageid"])
                        r = p["revisions"][0]
                        anotar(f, {"id": p["pageid"], "titulo": p["title"], "rev": r["revid"],
                                   "texto": r["slots"]["main"].get("content", "")})
                sigue = d.get("continue")
                time.sleep(PAUSA)
            f.flush()
            if k % 1000 == 0:
                print(f"articulos {k + 50}/{len(faltan)}", flush=True)


def tablas_dwc(z):
    """Las tablas de un archivo Darwin Core: (tipo, filas, columna de cada termino, columna del id). Lo dice meta.xml."""
    for tipo, t in re.findall(r"<(core|extension)\b(.*?)</\1>", z.read("meta.xml").decode("utf-8-sig", "replace"), re.S):
        def de(p, si_no=""):
            m = re.search(p, t)
            return m[1] if m else si_no
        comilla = html.unescape(de(r'fieldsEnclosedBy="(.*?)"'))
        lector = csv.reader(io.TextIOWrapper(z.open(de(r"<location>(.*?)</location>")), encoding=de(r'encoding="(.*?)"', "UTF-8"),
                                             errors="replace", newline=""),
                            delimiter=de(r'fieldsTerminatedBy="(.*?)"').replace("\\t", "\t"),
                            **({"quotechar": comilla} if comilla else {"quoting": csv.QUOTE_NONE}))
        for _ in range(int(de(r'ignoreHeaderLines="(\d+)"', "0"))):
            next(lector, None)
        col = {}
        for campo in re.findall(r"<field\b([^>]*)/?>", t):
            i, termino = re.search(r'index="(\d+)"', campo), re.search(r'term="(.*?)"', campo)
            if i and termino:
                col[termino[1].rsplit("/", 1)[-1]] = int(i[1])
        yield tipo, lector, col, int(de(r'<(?:id|coreid)[^>]*index="(\d+)"', "0"))


def bajar_colombia():
    """La lista oficial de aves del pais y los nombres comunes de las listas de fauna que publican sus entidades en GBIF."""
    carpeta = F / "colombia"
    (carpeta / "zip").mkdir(parents=True, exist_ok=True)
    if not (carpeta / "aco.zip").exists():
        (carpeta / "aco.zip").write_bytes(pedir(ACO).content)
    indice = carpeta / "listas_gbif.json"
    if not indice.exists():
        listas = {}
        for q in ("aves", "avifauna", "birds", "biodiversidad", "fauna", "vertebrados", "ornitofauna", "pájaros"):
            desde, total = 0, 1
            while desde < total:
                d = pedir("https://api.gbif.org/v1/dataset/search", params={
                    "q": q, "type": "CHECKLIST", "publishingCountry": "CO", "limit": 100, "offset": desde}).json()
                for x in d["results"]:
                    listas.setdefault(x["key"], (x["title"], x.get("publishingOrganizationTitle"), x.get("license"), q))
                desde, total = desde + 100, d["count"]
                time.sleep(0.6)
        indice.write_text(json.dumps(listas, ensure_ascii=False, indent=1), encoding="utf-8")
    listas = json.loads(indice.read_text(encoding="utf-8"))
    marca = carpeta / "hechas.txt"
    hechas = set(marca.read_text().split()) if marca.exists() else set()
    for k, (titulo, *_) in listas.items():
        if k in hechas:
            continue
        r = pedir(f"https://api.gbif.org/v1/dataset/{k}")
        url = next((e["url"] for e in (r.json().get("endpoints", []) if r else []) if e["type"] == "DWC_ARCHIVE"), "")
        r = pedir(url) if url else None
        if r is not None and r.content[:2] == b"PK":
            (carpeta / "zip" / f"{k}.zip").write_bytes(r.content)
            try:
                with zipfile.ZipFile(io.BytesIO(r.content)) as z, open(carpeta / "nombres.jsonl", "a", encoding="utf-8") as f:
                    for x in nombres_de_lista(z, bool(re.search("aves|avifauna", titulo, re.I))):
                        anotar(f, {"lista": k} | x)
            except (KeyError, AttributeError, zipfile.BadZipFile, LookupError) as e:
                print(f"  no se pudo leer {titulo[:70]}: {type(e).__name__}", flush=True)
        with open(marca, "a") as f:
            f.write(k + "\n")
        time.sleep(0.7)


def nombres_de_lista(z, solo_aves):
    """(nombre cientifico, comun, idioma) de las aves de una lista. solo_aves: el titulo dice que la lista es de aves."""
    aves_de = {}
    for tipo, lector, col, kid in sorted(tablas_dwc(z), key=lambda t: t[0]):              # primero la tabla principal
        for f in lector:
            def de(c):
                return f[col[c]].strip() if c in col and col[c] < len(f) else ""
            if tipo == "core":
                n = de("scientificName") or f"{de('genus')} {de('specificEpithet')}"
                if de("class").lower() == "aves" or not de("class") and solo_aves:
                    if len(n.split()) >= 2:
                        aves_de[f[kid]] = n
            if "vernacularName" in col and kid < len(f) and f[kid] in aves_de and de("vernacularName"):
                yield {"n": aves_de[f[kid]], "comun": de("vernacularName"), "idioma": de("language") if tipo != "core" else ""}


def bajar():
    F.mkdir(parents=True, exist_ok=True)
    for paso in (bajar_taxonomia, bajar_ioc, bajar_wikidata, bajar_sitios, bajar_avonet, bajar_colombia, bajar_wikipedia, bajar_articulos):
        paso()
        print("listo", paso.__name__, flush=True)


# ---------- paso 2: las mejores grabaciones
CANTA = re.compile(r"\b(songs?|singing|sings|canto|duet|gesang|chant|cant)\b")
LLAMA = re.compile(r"\b(calls?|llamado|chamado|reclamo|cri|ruf)\b")
IMITA = re.compile(r"imitat|mimic|aberrant|subsong|hybrid|playback|\?|wing|mechanical|bill|splash")
PIDE = re.compile(r"begging|juvenile|nestling|fledg|hatchling|chick|young")
ALARMA = re.compile(r"alarm|distress|anxiety|scold|mobbing|interaction|aggress")
LICENCIAS = ["", "CC0 1.0"]            # se va llenando al leer; en memoria cada grabacion guarda solo el numero
# nombres de Xeno-canto que no cruzan solos con la lista maestra, revisados a mano
SUELTOS = {"Lophochroa leadbeateri": "Cacatua leadbeateri", "Bubo vosseleri": "Ketupa poensis",
           "Accipiter toussenelii": "Aerospiza tachiro"}


def en_mp3(url):
    """Xeno-canto guarda un mp3 al lado de cada wav: pesa mucho menos y es el que conviene en un celular."""
    return re.sub(r"\.(wav)?$", ".mp3", url, flags=re.I)          # el que ya es .MP3 se deja: alla distinguen mayusculas


def tipo_de(nota):
    """(que tanto le quita, tipo en espanol) segun lo que anoto quien grabo. Menos es mejor: se busca el canto."""
    nota = nota.lower()
    canta, llama = bool(CANTA.search(nota.replace("subsong", ""))), bool(LLAMA.search(nota))
    llamados = [x for x in nota.split(",") if "call" in x]
    if canta:
        costo, tipo = (0.6, "canto y llamado") if llama else (0.0, "canto")
    elif llama and llamados and all("nocturnal" in x for x in llamados):
        costo, tipo = 4.5, "llamado"
    elif llama and llamados and all("flight" in x for x in llamados):
        costo, tipo = 3.4, "llamado"
    elif llama:
        costo, tipo = 3.0, "llamado"
    else:
        costo, tipo = (4.0, "tamborileo") if "drumming" in nota else (4.5, "sin anotar")
    costo += 1.5 * bool(IMITA.search(nota)) + (1.0 if canta else 2.5) * bool(PIDE.search(nota))
    return costo + (0.6 if canta else 1.0) * bool(ALARMA.search(nota)), tipo


def tabla_xeno(z, nombre):
    """(columna de cada campo, filas) de una de las dos tablas del archivo de Xeno-canto."""
    f = csv.reader(io.TextIOWrapper(z.open(nombre), encoding="utf-8-sig", newline=""))
    return {c: i for i, c in enumerate(next(f))}, f


def especie_xeno():
    """Funcion que pasa genero, epiteto y subespecie de Xeno-canto a la lista maestra: (indice o -1, si alla es otra especie)."""
    avi, pareja = avilist(), sinonimos()

    @lru_cache(maxsize=None)
    def de(genero, epiteto, sub, ingles):
        if sub and f"{genero} {sub}" in avi.por_nombre:          # AviList ya la trata como especie aparte
            return avi.por_nombre[f"{genero} {sub}"], False
        n = f"{genero} {epiteto}"
        n = SUELTOS.get(n, n)
        i = avi.por_nombre.get(n, pareja.get(n, -1))
        i = avi.buscar(n, ingles=ingles)[0] if i < 0 else i
        return i, i >= 0 and raiz_epiteto(epiteto) != raiz_epiteto(avi.especies[i]["Scientific_name"].split()[1])
    return de


def cantos(cuantas=12):
    """Deja en cantos.jsonl las mejores grabaciones de cada especie, de menor a mayor costo.

    Lee el zip tres veces para no tener 936.817 fichas en memoria: primero calidad, duracion y licencia,
    despues especie y tipo, y al final el enlace de las escogidas."""
    de, avi, mejores, cuenta = especie_xeno(), avilist(), defaultdict(list), Counter()
    tope = 1_500_000                                              # los numeros de XC van por 1,1 millones
    nota, segundos, extra = np.zeros(tope, np.int8), np.zeros(tope, np.int32), np.zeros(tope, np.float32)
    licencia = np.zeros(tope, np.int8)
    with zipfile.ZipFile(XENO) as z:
        c, filas = tabla_xeno(z, "Multimedia.txt")
        for x in filas:
            if x[c["type"]] == "Sound" and x[c["accessURI"]] and x[c["license"]]:
                k = int(x[0].split("@")[0])
                m = re.match(r"(\d+)\s*s", x[c["description"]])
                if x[c["license"]] not in LICENCIAS:
                    LICENCIAS.append(x[c["license"]])
                nota[k], segundos[k] = int(x[c["Rating"]] or 0), min(int(m[1]), 100000) if m else 0
                licencia[k] = LICENCIAS.index(x[c["license"]])
                extra[k] = 0.5 * (en_mp3(x[c["accessURI"]]) != x[c["accessURI"]]) + 3 * ("Artificial" in x[c["physicalSetting"]])
        c, filas = tabla_xeno(z, "Occurrence.txt")
        for x in filas:
            i, otra = de(x[c["genus"]], x[c["specificEpithet"]], x[c["infraspecificEpithet"]], x[c["vernacularName"]])
            k = int(x[c["id"]].split("@")[0])
            if i < 0 or not licencia[k]:
                cuenta["especie sin pareja" if i < 0 else "sin audio o sin licencia"] += 1
                continue
            seg, edad, preparado = int(segundos[k]), x[c["lifeStage"]], x[c["preparations"]]
            fondo = [s for s in x[c["Associated Taxa"]].replace("has background sounds:", "").split(",") if s.strip()]
            costo, tipo = tipo_de(x[c["behavior"]])
            costo += float(extra[k]) + {5: 0, 4: 1.6, 3: 3.5, 2: 6, 1: 9}.get(int(nota[k]), 3.5)
            costo += min(1.5 + 0.4 * (len(fondo) - 1), 3.5) if fondo else 0
            costo += (0 if 10 <= seg <= 40 else 0.3 if 5 <= seg <= 60 else 1.5 if 3 <= seg < 5 else 1.2 if 60 < seg <= 120
                      else 2.5 if 120 < seg <= 240 else 4)
            costo += 12 * bool(x[c["identificationRemarks"]])                  # alguien dudo de la especie
            costo += 2 * ("in the hand" in preparado or "net" in preparado) + 0.3 * (x[c["basisOfRecord"]] == "MachineObservation")
            costo += 1.5 * (("juvenile" in edad or "nestling" in edad) and "adult" not in edad)
            costo += 1.0 * otra                                                # AviList junta dos: primero la que da el nombre
            costo -= 1.2 * (x[c["country"]] == "Colombia")                     # a igual calidad, la que se grabo aca
            y = (-round(costo, 2), -abs(seg - 20), -k, {
                "tipo": tipo, "nota": int(nota[k]), "seg": seg, "fondo": len(fondo), "licencia": LICENCIAS[licencia[k]],
                "pais": x[c["country"]], "xc": x[c["scientificName"]], "duda": bool(x[c["identificationRemarks"]]),
                "autor": x[c["recordedBy"]]})
            (heapq.heappush if len(mejores[i]) < cuantas else heapq.heappushpop)(mejores[i], y)
        elegidas = {-y[2]: y[3] for v in mejores.values() for y in v}
        c, filas = tabla_xeno(z, "Multimedia.txt")
        for x in filas:
            d = elegidas.get(int(x[0].split("@")[0]))
            if d is not None and x[c["type"]] == "Sound":
                d |= {"url": x[c["accessURI"]], "autor": d["autor"] or x[c["creator"]]}
    with open(F / "cantos.jsonl", "w", encoding="utf-8") as g:
        for i in sorted(mejores):
            anotar(g, {"i": i, "n": avi.especies[i]["Scientific_name"],
                       "mejores": [{"xc_id": -k, "costo": -c, **d} for c, _, k, d in sorted(mejores[i], key=lambda y: y[:3], reverse=True)]})
    print(f"{len(mejores)} especies con grabacion. Fuera: {dict(cuenta)}")


# ---------- paso 3: los enlaces
# las listas del pais usan nombres de antes de partir una especie: la que vive en Colombia es hoy la segunda
ACA_ES = {"Tyto alba": "Tyto furcata", "Troglodytes aedon": "Troglodytes musculus", "Numenius phaeopus": "Numenius hudsonicus",
          "Basileuterus rufifrons": "Basileuterus delattrii", "Turdus assimilis": "Turdus daguae", "Gygis alba": "Gygis candida",
          "Amaurospiza concolor": "Amaurospiza aequatorialis", "Laniisoma elegans": "Laniisoma buckleyi",
          "Zimmerius vilissimus": "Zimmerius parvus", "Zimmerius viridiflavus": "Zimmerius chrysops", "Circus cyaneus": "Circus hudsonius",
          "Sarkidiornis melanotos": "Sarkidiornis sylvicola", "Anas flavirostris": "Anas andium", "Colibri thalassinus": "Colibri cyanotus",
          "Melanerpes chrysauchen": "Melanerpes pulcher", "Machaeropterus regulus": "Machaeropterus striolatus",
          "Sclerurus mexicanus": "Sclerurus obscurior", "Pseudocolaptes lawrencii": "Pseudocolaptes johnsoni",
          "Gallinula chloropus": "Gallinula galeata", "Vireo crassirostris": "Vireo pallens", "Vanellus cayanus": "Hoploxypterus cayanus",
          "Bubulcus ibis": "Ardea ibis"}


@lru_cache(maxsize=None)
def indice_co(nombre, ingles=""):
    """De que especie de la lista maestra habla una lista de Colombia, o -1."""
    nombre = ACA_ES.get(nombre, nombre)
    i = avilist().por_nombre.get(nombre, sinonimos().get(nombre, -1))
    return i if i >= 0 else avilist().buscar(nombre, ingles=ingles)[0]


@lru_cache(maxsize=1)
def lista_aco():
    """La lista oficial de aves de Colombia (ACO, 2022): {nombre cientifico: ingles}."""
    with zipfile.ZipFile(F / "colombia" / "aco.zip") as z:
        return {x["scientificName"]: x["vernacularName"] for x in csv.DictReader(
            io.TextIOWrapper(z.open("taxon.txt"), encoding="utf-8"), delimiter="\t")}


def de_colombia():
    """Indices de las aves de Colombia."""
    return {indice_co(n, en) for n, en in lista_aco().items()} - {-1}


SIN_NOMBRE = re.compile(r"unknown|mystery|unident|desconocid|identificar|%3F", re.I)         # quien la subio no sabia que ave era


def elegir(x, visto):
    """(grabacion, enlace, si ya se probo): la mejor de la especie que no tenga dudas de identificacion ni el enlace roto."""
    for y in sorted(x["mejores"], key=lambda y: y["costo"] + 2.5 * bool(SIN_NOMBRE.search(y["url"]))):
        for u in dict.fromkeys((en_mp3(y["url"]), y["url"])):
            if not y["duda"] and u.lower().endswith((".mp3", ".wav")) and visto.get(u, 200) == 200:      # sin extension no suena en el navegador
                return y, u, u in visto
    return None, "", True


def enlaces(muestra=300):
    """Pregunta, sin bajar el audio, si abren: el mp3 de las que estan en wav, las de aves de Colombia y una muestra del resto."""
    ruta, aca = F / "enlaces.jsonl", de_colombia()
    todas = list(lineas(F / "cantos.jsonl"))
    aca |= set(random.Random(0).sample([x["i"] for x in todas], muestra))
    visto = {x["url"]: x["estado"] for x in lineas(ruta)}
    while True:                                       # si una no abre, sigue la siguiente de esa especie
        pide = [u for x in todas for y, u, probado in [elegir(x, visto)] if not probado and (x["i"] in aca or u != y["url"])]
        print(f"{len(pide)} enlaces por revisar", flush=True)
        if not pide:
            break
        with open(ruta, "a", encoding="utf-8") as f:
            for k, u in enumerate(pide):
                r = pedir(u, "HEAD", allow_redirects=True)
                visto[u] = r.status_code if r is not None else 0
                anotar(f, {"url": u, "estado": visto[u], "tipo": r.headers.get("Content-Type", "") if r is not None else "",
                           "bytes": int(r.headers.get("Content-Length") or 0) if r is not None else 0})
                f.flush()
                if k % 200 == 0:
                    print(f"  {k}/{len(pide)}", flush=True)
                time.sleep(1.5)
    print("estados", dict(Counter(visto.values())), "ENLACES LISTO", flush=True)


# ---------- paso 4: como se llama
MENUDAS = {"de", "del", "la", "las", "los", "el", "y", "o", "u", "e", "a", "al", "con", "sin", "en"}
ANTES_DE_PROPIO = MENUDAS | {"isla", "islas", "von", "der", "do", "da", "dos"}
ERRATAS = {"Monarca de isla Ua huka": "Monarca de isla Ua Huka", "Estrornino misterioso": "Estornino misterioso",
           "Hormiguero de Stutch": "Hormiguero de Skutch", "Tpquí orejiblanco": "Toquí orejiblanco", "Lori cuellirojo": "Lori cuellirrojo",
           "Cacatú abanderada": "Cacatúa abanderada", "Mango puertoriqueño dorado": "Mango puertorriqueño dorado",
           "Oruguero de las las Andamán": "Oruguero de las Andamán", "Cisticola de Kilombero": "Cistícola de Kilombero",
           "Cisticola coliblanco": "Cistícola coliblanco", "Mosquitero de Kamtchatka": "Mosquitero de Kamchatka",
           "Monarca de Livingston": "Monarca de Livingstone", "Zorzal de Piaggi": "Zorzal de Piaggia",
           "Atlapetes de Taczanowskii": "Atlapetes de Taczanowski", "Camaróptera del Stierling": "Camaróptera de Stierling"}
# palabras de los nombres de Colombia que las listas escriben mal o con mayuscula sin ser nombres propios
PALABRAS = {"buhíto": "buhito", "biemparado": "bienparado", "curucucú": "currucutú", "dabusia": "dubusia", "collajero": "collarejo"}
VETADOS = {"Azar bicolor"}            # en dos listas, por azor: es otro gavilan
COMUNES = {clave(w): w for w in "banda ciénaga gallinazos hacha liguero oro piedra torrente".split()}
INVISIBLES = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u200e\u200f\u2060\ufeff\xad"))


def pulir(n):
    """Un nombre que ya viene bien escrito: solo espacios, apostrofos y alguna mayuscula suelta ("Loro Gigante")."""
    n = n.translate(INVISIBLES).translate(str.maketrans("´`’ʻ‘", "'''''"))
    p = re.sub(r"(?<!\w)'", "", ERRATAS.get(n, n)).strip(" .,;:-\"").split()
    for k in range(1, len(p)):
        # tras un nombre comun va un adjetivo, y tras "de" o "isla" si puede venir un lugar o un apellido
        if p[k] == "Isla" or clave(p[k - 1]) not in ANTES_DE_PROPIO and (k == 1 or p[k - 1][0].islower()):
            p[k] = p[k].lower()
    n = " ".join(p)
    return n[:1].upper() + n[1:]


class Ortografia:
    """Que palabras van en mayuscula y con que tildes, aprendido de los 11.000 nombres de SEO/BirdLife."""

    def __init__(self, nombres):
        self.propia, self.comun, self.pareja = Counter(), Counter(), Counter()
        self.forma, self.sonido = defaultdict(Counter), {}     # sin tildes -> como se escribe; como suena -> como se escribe
        for n in nombres:
            p = re.findall(r"[^\s-]+", n)
            for k, w in enumerate(p):
                self.forma[clave(w)][w if k else w.lower()] += 1
                if k and w[0].isupper():
                    self.propia[clave(w)] += 1
                    self.pareja[clave(p[k - 1]), clave(w)] += 1
                else:
                    self.comun[clave(w)] += 1
                    self.sonido.setdefault(suena(w), w.lower())

    def conoce(self, w):
        return bool(self.comun[clave(w)] or self.propia[clave(w)])

    def aprender(self, nombres):
        """Palabras que no estan en la lista oficial (currucutú, bichofué): vale la forma mas repetida, y mejor si trae tilde."""
        veces = defaultdict(Counter)
        for n in nombres:
            for w in re.findall(r"[^\W\d_]{3,}", n.lower()):
                if not self.conoce(w):
                    veces[suena(w)][PALABRAS.get(w, w)] += 1
        for k, formas in veces.items():
            self.sonido.setdefault(k, max(formas, key=lambda f: formas[f] * (1 if f.isascii() else 4)))

    def corriente(self, w):
        """Si es una palabra comun, tambien en otro genero o numero: raqueta por raquetas, rayada por rayado."""
        c = clave(w)
        r = re.sub(r"(os|as|es|o|a|s)$", "", c)
        return c in COMUNES or bool(self.comun[c]) or len(r) > 3 and any(self.comun[r + t] for t in ("o", "a", "os", "as", "es", "s", ""))

    def poner(self, nombre):
        """'ATRAPAMOSCAS DE CAYENA' -> 'Atrapamoscas de Cayena'."""
        p = re.split(r"([\s-]+)", re.sub(r"-(de|y|perdiz)\b-?", r" \1 ", pulir(nombre), flags=re.I))
        # si trae en mayuscula palabras comunes, Escribe Todo Asi y sus mayusculas no dicen nada
        titulo = any(w[0].isupper() and self.corriente(w) and not self.propia[clave(w)] for w in p[2::2] if w)
        antes = ""
        for k in range(0, len(p), 2):
            w, c = PALABRAS.get(p[k].lower(), p[k]), clave(p[k])
            if not c:
                continue
            propia = self.propia[c] and (not self.comun[c] or self.pareja[antes, c]) and k
            formas = Counter({f: v for f, v in self.forma.get(c, {}).items()
                              if f[0].isupper() == bool(propia) and ("ñ" in f or "ñ" not in w)})      # montana no es montaña
            if c in MENUDAS or w != p[k]:
                p[k] = w.lower()
            elif c in COMUNES:
                p[k] = COMUNES[c]
            elif formas:
                p[k] = formas.most_common(1)[0][0]
            elif titulo or self.corriente(w) or antes not in MENUDAS or len(w) > 1 and w.isupper():
                p[k] = self.sonido.get(suena(w), w.lower())     # desconocida: la mayuscula solo se le cree tras "de", "de las"...
            else:
                p[k] = w
            antes = c
        n = "".join(p).replace("de el ", "de El ").replace(" de montana", " de montaña")
        n = re.sub(r"\bde la (?=Española|Guajira|Palma\b)", "de La ", n)
        return pulir(n)


def cruzar(filas):
    """(nombre cientifico, codigo de eBird, ingles, dato) -> {indice: (dato, cuantas filas cayeron ahi)}. Gana el cruce mas directo."""
    orden, mejor, cuantas = {"nombre": 0, "codigo": 1, "epiteto": 2, "ingles": 3}, {}, Counter()
    for n, codigo, en, dato in filas:
        i, regla = avilist().buscar(n, codigo, en)
        if i >= 0:
            cuantas[i] += 1
            if regla in orden and (i not in mejor or orden[regla] < mejor[i][0]):
                mejor[i] = (orden[regla], dato)
    return {i: (d, cuantas[i]) for i, (_, d) in mejor.items()}


def nombres_es():
    """({indice: (nombre en espanol, fuente)}, ortografia). Solo lo que traen las fuentes, con la mayuscula pareja."""
    seo = cruzar((x["n"], x["ebird"], x["en"], x["es"].get("es", "")) for x in lineas(F / "birdnet_es.jsonl"))
    ioc = cruzar((n, "", en, es or "") for n, en, es in json.loads((F / "ioc" / "ioc_es.json").read_text(encoding="utf-8")))
    orto = Ortografia([pulir(d) for d, _ in seo.values() if d])
    wiki, inat = defaultdict(list), {}
    for x in lineas(F / "wikidata.jsonl"):
        wiki[x["n"]] += x.get("comun", [])
    for x in leer(DATOS / "inat_taxones.csv"):
        i = sinonimos().get(x["nombre_cientifico"], -1)
        if i >= 0 and (i not in inat or x["nombre_cientifico"] == aves()[i]["nombre_cientifico"]):
            inat[i] = x["nombre_es"]
    sale = {}
    for i, a in enumerate(aves()):
        n, varias = a["nombre_cientifico"], seo.get(i, ("", 1))[1] > 1
        opciones = [(pulir(seo.get(i, ("",))[0]), "SEO/BirdLife (taxonomía BirdNET+)"), (orto.poner(ioc.get(i, ("",))[0]), "IOC 15.2")]
        b, c = (clave(o[0]) for o in opciones)
        if b and c and b != c and c in (clave(n), clave(a["nombre_en"])):
            # el oficial es el mismo cientifico y BirdNET+ puso otro; pero si es el mismo en ingles (Kakapo), ese es
            opciones[0] = (opciones[0][0], "BirdNET+")
            varias = varias or c != clave(n)
        opciones = opciones[::-1] if varias else opciones       # BirdNET+ ya la partio en varias: sirve el nombre de antes
        opciones += [(orto.poner(w), "Wikidata") for w in wiki[n]] + [(orto.poner(inat.get(i, "")), "iNaturalist")]
        for nombre, fuente in opciones:
            # Wikidata e iNaturalist repiten el cientifico o el ingles cuando no hay nombre. En las listas de ornitologos no pasa:
            # el kea y el dodo si se llaman asi
            copia = clave(nombre) in (clave(n), clave(a["nombre_en"])) and fuente in ("Wikidata", "iNaturalist")
            if len(clave(nombre)) > 1 and not copia and not re.search(r"\d", nombre):
                sale[i] = (nombre, fuente)
                break
    return sale, orto


EN_COLOMBIA = re.compile(r"\((?:en\s+)?[^()]*\bColombia\b[^()]*\)")
ALLA_LE_DICEN = re.compile(r"\ben Colombia,?\s+(?:también\s+)?(?:se\s+l[aeo]s?\s+)?(?:conoce|llama|denomina|es\s+conocid[oa]|es\s+llamad[oa]|"
                           r"recibe\s+el\s+nombre\s+de)n?\s+(?:también\s+)?(?:como\s+|de\s+)?([^,.;()]{4,60})", re.I)


NO_ES_NOMBRE = re.compile(r"[\d?:=_]|'s\b|\b(?:sp|spp|cf|aff|ssp|nombre|común en|américa|ecuador|perú|venezuela|panamá|brasil|bolivia|méxico|"
                          r"argentina|costa rica|(?:centro|sud|sur|norte)américa)\b$|^(?:sin|no|en|por|como|y|con|para)\b", re.I)


def dicho_en_colombia(texto):
    """Los nombres que un articulo de Wikipedia marca "(en Colombia)": [(nombre, puntos)]."""
    t = texto.translate(INVISIBLES).split("\n")[0]
    sale = [(m[1], 2.0) for m in ALLA_LE_DICEN.finditer(t)]
    for m in EN_COLOMBIA.finditer(t):
        antes = re.split(r"[),;(]|\b(?:denominad|conocid|llamad)[oa]s?\b(?:\s+como\b)?", t[:m.start()])[-1]
        nombres = [x for x in re.split(r"\s+[ou]\s+|^[ou]\s+", antes.strip()) if x and x.strip()]
        sale += [(x, 2.0 if k == len(nombres) - 1 else 1.0) for k, x in enumerate(nombres)]      # "a o b (en Colombia)": seguro, b
    return [(re.sub(r"^(?:(?:el|la|los|las|también|como|y)\s+)+", "", x.strip(), flags=re.I), p) for x, p in sale]


def nombres_co(es, orto, articulos):
    """{indice: (nombre, fuentes)} con el nombre que se usa en Colombia cuando es otro.

    Un punto por cada entidad que lo publica en una lista del pais, dos si lo dice Wikipedia y tres si es el que
    muestra iNaturalist a la gente de Colombia. Se necesitan dos puntos, y que el nombre sea mas de esa ave que de
    todas las otras juntas: "colibri" y "martin pescador" no le sirven a ninguna."""
    listas = json.loads((F / "colombia" / "listas_gbif.json").read_text(encoding="utf-8"))
    puntos, forma, aca = defaultdict(lambda: defaultdict(dict)), defaultdict(Counter), de_colombia()
    ingles = {clave(w) for a in aves() for w in re.findall(r"[A-Za-z']+", a["nombre_en"])}
    otra_lengua = {w for w in ingles if len(w) > 2 and not orto.comun[w] and not orto.propia[w]}
    ajenos = {clave(a[c]) for a in aves() for c in ("nombre_cientifico", "nombre_en")}
    dichos = []                                       # (especie, nombre tal cual, quien lo dice, puntos)
    for x in lineas(F / "colombia" / "nombres.jsonl"):
        titulo, entidad = listas[x["lista"]][:2]
        i = indice_co(" ".join(x["n"].split()[:2]))
        # las listas de invasoras traen los nombres en seis idiomas revueltos
        if i >= 0 and x["idioma"].lower() in ("", "es", "español") and not re.search("invasor|introducid|exótic", titulo, re.I):
            dichos += [(i, parte.strip(" .)]"), entidad, 1.0) for parte in re.split(r"\s*(?:[|;,/(\[]|\s[ou]\s)\s*", x["comun"])]
    for x in leer(DATOS / "inat_taxones.csv"):
        i = indice_co(x["nombre_cientifico"])
        if i >= 0 and x["nombre_co"] and clave(x["nombre_co"]) != clave(x["nombre_es"]):
            dichos.append((i, x["nombre_co"], "iNaturalist", 3.0))
    for i, (_, texto) in articulos.items():
        dichos += [(indice_co(aves()[i]["nombre_cientifico"]), nombre, "Wikipedia", p) for nombre, p in dicho_en_colombia(texto)]
    orto.aprender([n for _, n, _, _ in dichos])
    for i, nombre, quien, cuanto in dichos:
        nombre = orto.poner(re.sub(r"[\"“”«»*]", "", nombre))
        if len(clave(nombre)) < 4 or len(nombre) > 45 or NO_ES_NOMBRE.search(nombre) or clave(nombre) in ajenos:
            continue
        if any(clave(w) in otra_lengua for w in re.findall(r"[^\s-]+", nombre)):
            continue
        k = oido(nombre)
        puntos[k][i][quien] = max(cuanto, puntos[k][i].get(quien, 0))
        forma[k][nombre] += cuanto
    opciones = defaultdict(list)
    for k, quienes in puntos.items():
        todos = sum(sum(v.values()) for v in quienes.values())
        for i, v in quienes.items():
            opciones[i].append((sum(v.values()), sum(v.values()) / todos, forma[k].most_common(1)[0][0], k, v))
    sale = {}
    for i, v in opciones.items():
        # una sola palabra y solo en Wikipedia suele ser un adjetivo suelto ("capigrís")
        v = [x for x in v if x[0] >= 2 and x[1] > 0.5 and x[2] not in VETADOS and (" " in x[2] or set(x[4]) != {"Wikipedia"})]
        v.sort(key=lambda x: (-x[0], -min(len(x[2].split()), 3), x[2]))       # empatados, el mas preciso
        if v and v[0][3] != oido(es.get(i, ("",))[0]) and (i in aca or "Wikipedia" in v[0][4]):
            quienes = sorted(v[0][4], key=lambda q: -v[0][4][q])
            sib = [q for q in quienes if q not in ("iNaturalist", "Wikipedia")]
            listas = [f"{len(sib)} lista{'s' * (len(sib) > 1)} de SiB Colombia"] * bool(sib)
            sale[i] = (v[0][2], "; ".join([q for q in quienes if q not in sib] + listas))
    for i, a in enumerate(aves()):
        if a["nombre_cientifico"] in PROPIOS:
            n = pulir(PROPIOS[a["nombre_cientifico"]])
            sale.pop(i, None)
            if oido(n) != oido(es[i][0]):
                sale[i] = (n, "proyecto ¿Quién canta?")
    for viejo, hoy in ACA_ES.items():
        i, j = avilist().por_nombre.get(viejo, -1), avilist().por_nombre[hoy]
        if i >= 0 and j in sale and viejo in lista_aco():       # la lista oficial todavia la llama por el nombre viejo
            sale[i] = sale[j]
    return sale, opciones


# ---------- paso 5: como reconocerla
# El articulo se parte en frases, cada una gana puntos por lo que cuenta (donde vive, tamano, colores, canto) y pierde por lo
# que a la gente no le sirve (taxonomia, historia, jerga). Quedan una o dos. Aqui no se redacta: solo se quita.
SECCIONES = re.compile(r"^(?:descripci|informaci[oó]n general|d\w{0,4}tribuci|caracter|aspecto|aparienc|morfolog|identific|rasgos|distribu|"
                       r"h[aá]bitat|ecolog|canto|voz|vocaliz|costumbres|h[aá]bitos|comportam|biolog|historia natural|dimorf|plumaje|[aá]rea de|zona "
                       r"de dist|localizac|ubicac|tamaño|conducta|macho|adulto|description|decripci|detalles de la especie)(?!.*(?:original|"
                       r"subespec))")
SIN_LEER = "\ufffd"             # donde habia una plantilla de wiki que no se entiende; la frase que la tenga no se usa
MAYUS = "A-ZÁÉÍÓÚÑÜ"


def plantilla(cuerpo):
    """Lo que queda de una plantilla {{...}} del articulo: su texto si es de unidades o de idioma, nada si es una nota."""
    p = [x.strip() for x in cuerpo.split("|")]
    n = re.sub(r"[\s_]+", " ", p[0]).strip().lower()
    a = [x for x in p[1:] if not re.match(r"\w[\w ]*=", x)]
    if n.startswith("formatnum:"):
        return n.split(":", 1)[1]
    if n in ("unidad", "unidades", "convertir", "convert") and a:
        if len(a) >= 4 and n.startswith("conv") and a[1] in ("a", "-", "–", "y"):
            return " ".join(a[:4])
        if len(a) == 1 or re.fullmatch(r"[\d.,\s–-]+", a[0]) and re.fullmatch(r"[^\d]{1,14}", a[1]):
            return " ".join(a[:2])
        return SIN_LEER
    if n in ("esp", "nbsp", "espacio", "spaces", "·", "esd") and not a:
        return " "
    if n in ("nowrap", "esd", "nobr", "small", "versalita", "v", "sic", "abbr") and a:
        return a[0]
    if n in ("lang", "idioma", "transl") and len(a) >= 2:
        return a[-1]
    nota = re.match(r"(?:cita\w*|cite|cr|sfnp?|harv|refn?|rp?|citar|demostrar|autorizar|clear|limpiar|-|esbozo|mejorar|referencias|autortl|avibase|"
                    r"iucn|ficha|redirige|otros usos|véase|ap|vt|at|commons|wiki|zona de tax|control de|listaref|reflist|anexo|no confundir|main|"
                    r"art[ií]culo|en obras|nombres aves|clements|ioc|sacc|obra citada|imagen|archivo|galer|gallery|iso|portal|birdlife|xeno|ebird|"
                    r"ibc|enlace|versión|audio|leyenda|lista|columnas|taxon)(?:\b|$)", n)
    return "" if nota else SIN_LEER


def sin_archivos(t):
    """Quita [[Archivo:...]] aunque su leyenda traiga otros enlaces."""
    sale, desde = [], 0
    for m in re.finditer(r"\[\[\s*(?:archivo|imagen|file|image|media)\s*:", t, re.I):
        if m.start() < desde:
            continue
        sale.append(t[desde:m.start()])
        hondo = 0
        for c in re.finditer(r"\[\[|\]\]", t[m.start():]):
            hondo += 1 if c[0] == "[[" else -1
            if not hondo:
                break
        desde = m.start() + c.end()
    return "".join(sale) + t[desde:]


def secciones(t):
    """[(titulo en minuscula, texto sin marcas)] de un articulo. El primer titulo es '' (la introduccion)."""
    t = re.sub(r"<!--.*?-->|<ref\b[^>/]*/\s*>|<ref\b[^>]*>.*?</ref\s*>", "", t, flags=re.S | re.I)
    t = re.sub(r"<(gallery|table|math|timeline|imagemap|div|center)\b.*?</\1\s*>", "", t, flags=re.S | re.I)
    for _ in range(12):
        n = re.sub(r"\{\{((?:(?!\{\{|\}\}).)*?)\}\}", lambda m: plantilla(m[1]), t, flags=re.S)
        if n == t:
            break
        t = n
    t = sin_archivos(re.sub(r"\{\|.*?\|\}", "", t, flags=re.S))
    for que, por in ((r"\[\[(?:categoría|category)[^\]]*\]\]", ""), (r"\[\[[^\]|\[]*\|([^\]\[]*)\]\]", r"\1"), (r"\[\[([^\]\[|]*)\]\]", r"\1"),
                     (r"\[(?:https?:|//)\S*\s*([^\]]*)\]", r"\1"), (r"<br\s*/?>", "\n"), (r"'{2,5}", ""),
                     (r"</?(?:small|sup|sub|i|b|big|u|span|nowiki|abbr|p|font|s|em|strong)\b[^>]*>", "")):
        t = re.sub(que, por, t, flags=re.I)
    partes = re.split(r"^\s*(={2,5})\s*(.*?)\s*\1\s*$", html.unescape(t), flags=re.M)
    sale = [("", partes[0])] + [(re.sub(r"[^\w ]", "", partes[k + 1]).strip().lower(), partes[k + 2]) for k in range(1, len(partes) - 2, 3)]
    return [(h, "\n".join(r for r in x.split("\n") if r.strip() and not re.match(r"\s*[*#:;|!{}\[<=]", r))) for h, x in sale]


ERRATAS_WIKI = {"especie ave ": "especie de ave ", "pechode ": "pecho de ", "entre los 800 2100 msn.": "entre los 800 y 2100 msnm.",
                "En nativo del": "Es nativo del", "de ave ide la": "de ave de la", "propia Mongolia": "propia de Mongolia",
                "propia África": "propia de África", "África subsahariano": "África subsahariana", "son los son ": "son los ",
                "las islas de islas ": "las islas ", "metálico oscura": "metálico oscuro", "una tamaño": "un tamaño",
                "una, muy larga": "una muy larga", "Se la pueda encontrar": "Se la puede encontrar",
                "Se encuentre en las": "Se encuentra en las", "en una pocas": "en unas pocas",
                "endémica península": "endémica de la península", "únicamente dos de": "únicamente en dos de",
                " con de color": " son de color", "presenta a cabeza": "presenta la cabeza", "alto da cabeza": "alto de la cabeza",
                "pájaro paserino": "pájaro", "por bosque y bosque": "por bosque", "crema u naranja": "crema o naranja",
                "negruscas": "negruzcas", "Sud América": "Sudamérica", "Oriente medio": "Oriente Medio", "Mongalia": "Mongolia",
                "que ha se ha ": "que se ha ", "en la partes superior de a cabeza": "en la parte superior de la cabeza",
                "con los obispo rojo": "con el obispo rojo", "baras negras": "barras negras", " le vientre": " el vientre",
                " en desde ": " desde ", "por arribade s": "por arriba", "barbero azulado": "babero azulado",
                "las cuentas de los ríos": "las cuencas de los ríos", "regiones andina ": "regiones andinas ", " la a cabeza": " la cabeza",
                "corto que pueden erizar": "corto que puede erizar", "pueden haber ": "puede haber ",
                "superior del mando de": "superior del manto de", "de la de Guadalcanal": "de Guadalcanal",
                "y el de montano": "y el montano",
                "Turquía y la de la región del Cáucaso, por las de Asia Central": "Turquía y la región del Cáucaso, por Asia Central",
                "de una rosa más oscuro": "de un rosa más oscuro", " en le bosque": " en el bosque", " 82 cn ": " 82 cm ",
                "inverna desde en el": "inverna en el", "verde-dorado es la espalda": "verde-dorado en la espalda",
                "un billete negro": "un pico negro", "partes superiores del son de color": "partes superiores es de color",
                "los otros picogordo.": "los otros picogordos.", "en verano el nororiente": "en verano en el nororiente",
                " en junto a ": " junto a ", "de subcontinente indio": "del subcontinente indio",
                "nativa de oeste de": "nativa del oeste de", "hasta se blanquecino": "hasta ser blanquecino",
                "nativa las islas": "nativa de las islas", "vientre partes inferiores son": "vientre son",
                "encontrada la costa": "encontrada en la costa", "tierras bajas los pantanos": "tierras bajas y los pantanos",
                "del este la isla": "del este de la isla", "es completamente rojos": "es completamente rojo",
                "arbustiva Mediterráneo": "arbustiva mediterránea", "este Guayana Francesa": "este de la Guayana Francesa",
                "excepto en a cabeza": "excepto en la cabeza", "en su mayoría de con una": "en su mayoría con una",
                ", de desde el": ", desde el", " por de Eurasia": " por Eurasia", " por de Burundi": " por Burundi",
                "distribuye desde en el": "distribuye en el", "extiende desde por las": "extiende por las",
                "así con en Filipinas": "así como en Filipinas", "la Grandes Lagos": "los Grandes Lagos",
                "parte continental Australia": "parte continental de Australia",
                "ostrero de las Chatham tienen": "ostrero de las Chatham tiene",
                "En plumaje de la cabeza y la parte posterior del cuello son": "El plumaje de la cabeza y la parte posterior del cuello es",
                "Apaentemente": "Aparentemente", "el vientre de ambos son": "el vientre de ambos es",
                "franja ferruginosa pecho": "franja ferruginosa en el pecho", "natural son el tipo": "natural es el tipo",
                "Antigua and Barbuda": "Antigua y Barbuda", "de Perú in ": "de Perú en ", "las costas de las costas de": "las costas de",
                "colorgris": "color gris", "El longitud": "La longitud", "costa del atlántica": "costa atlántica",
                "Es rapaz pequeño": "Es una rapaz pequeña"}
# palabras mal escritas en los articulos, revisadas una por una. Se corrigen asi, no se cambia nada mas
DEDAZOS = dict(x.replace("_", " ").split("=") for x in """
adyacentres=adyacentes adyadentes=adyacentes ayacentes=adyacentes aleañas=aledañas ampliampente=ampliamente antifáz=antifaz
aparamiento=apareamiento aproximadameente=aproximadamente aq=a arbolasdas=arboladas arboricola=arborícola archipélagos=archipiélagos
asitático=asiático bellisimo=bellísimo blanquecido=blanquecino borestales=forestales bosquestropicales=bosques_tropicales brde=borde
busques=bosques caracterica=caracteriza cejiarmarillo=cejiamarillo circuandan=circundan cmde=cm_de collaba=collalba consdierada=considerada
constrastantes=contrastantes contrastanto=contrastando crisum=crísum cétia=cetia densamentes=densamente desdem=desde diferncia=diferencia
discontínuamente=discontinuamente disperan=dispersan disribuye=distribuye distribudio=distribuido dosciento=doscientos
eccuatorial=ecuatorial egro=negro encontra=encuentra endémicosde=endémicos_de equatorial=ecuatorial esmerada=esmeralda especiel=especial
estre=este estrivacione=estribaciones excececión=excepción extenciónde=extensión_de fraja=franja francos=flancos gaganta=garganta
gargana=garganta grices=grises grisácesos=grisáceos griáceo=grisáceo guayanas=Guayanas hast=hasta hebazales=herbazales hervazales=herbazales
himalaya=Himalaya hormigero=hormiguero huebos=huevos húmendos=húmedos indonesa=indonesia indonésias=indonesias inferir=inferior
inverno=invierno lor=los lúgugre=lúgubre mantaña=montaña mediendo=midiendo melanesia=Melanesia mhasta=hasta micronesia=Micronesia
migratoriaque=migratoria_que molucas=Molucas monteados=moteados morso=dorso nde=de negron=negrón negruzas=negruzcas netros=negros
nigruzca=negruzca nooeste=noroeste occdiental=occidental pargo=pardo patagonia=Patagonia pecha=pecho pectorial=pectoral peninsula=península
peremnes=perennes pertenecientees=pertenecientes plumeje=plumaje poe=por propoa=propia psoee=posee reginón=región regioes=regiones
regioines=regiones regiores=regiones relatívamente=relativamente rio=río sahanas=sabanas sechas=secas som=son subropicales=subtropicales
subteopicales=subtropicales subtropicles=subtropicales sudesteasiático=sudeste_asiático supericiliar=superciliar suroccidetal=suroccidental
sélvas=selvas temblados=templados ténue=tenue topical=tropical torma=torna face=cara anaranzado=anaranjado blanquecinass=blanquecinas
castao=castaño constrastante=contrastante correspnden=corresponden escado=escamado estrias=estrías fono=fondo inferires=inferiores
laro=claro lustruso=lustroso macha=mancha mancas=manchas matíces=matices pechoy=pecho_y predominántemente=predominantemente rasco=rasgo
sastecillo=sastrecillo sudéste=sudeste únicmaente=únicamente verdeoso=verdoso extenende=extiende irisdscencias=iridiscencias
resplandesciendo=resplandeciendo rallas=rayas subbigoreras=subbigoteras surgan=surcan glosado=lustroso cn=con verdee=verde
suroreste=suroeste tropicalses=tropicales tropicasles=tropicales vegetaciónes=vegetaciones átlántica=atlántica proturberancia=protuberancia
úncicamente=únicamente únimaciente=únicamente""".split())
# "una especie de ave ... endemico de"
ES_ELLA = (re.compile(r"\b([Uu]na (?:\w+ )?especie (?:\w+mente )?(?:endémic|nativ|propi|originari|autócton|oriund|natural|exclusiv|distribuid|"
                      r"extendid|difundid|dispers|encontrad|confinad|restringid|limitad))o\b"), r"\1a")
CONCUERDA = [(re.compile(a), b) for a, b in (
    (r"\bAmerica\b", "América"), (r"\b([Uu])na ave\b", r"\1n ave"),
    (r"\b([Uu])n (pequeñ|hermos|bell|robust|esbelt|diminut|rar)o ave\b", r"\1na \2a ave"), (r"\bSus? hábitats? natural\b", "Su hábitat natural"),
    (r"\bSus? hábitats? naturales\b", "Sus hábitats naturales"), (r"\bSu hábitats son\b", "Sus hábitats son"),
    (r"\b([a-záéíóúñü]{2,})(?:\s+\1)+\b", r"\1"),
    (r"\bl(?:a|os) (?=(?:islas|montañas|selvas|costas|zonas|tierras|sabanas|dunas|praderas)\b)", "las "),
    (r"\bla (?=(?:alas|partes|cobertoras|plumas|patas)\b)", "las "), (r"\blas (?=(?:sur|norte|este|oeste) de\b)", "el "),
    (r"\bun (?=tonos\b)", "unos "), (r"\blas (?=(?:bosques|montes|manglares|pantanos|matorrales|pastizales|humedales)\b)", "los "),
    (r"\bun (?=(?:longitud|envergadura)\b)", "una "), (r"\b(El plumaje del? (?:(?! y )[^.,;]){3,45}?) son (?=del? )", r"\1 es "),
    (r"(?:[,;]? (?:y|pero|de la cual|del cual))?[,;]? no (?:se (?:le )?(?:reconocen|conocen)|tiene)(?: actualmente)? subespecies(?: reconocidas| "
     r"descritas)?(?=\.)", ""),
    (r"\b(Est[ae] \w+) (se encuentra|habita|vive|tiene|mide|posee|presenta)n\b", r"\1 \2"), (r"\bdel bosques\b", "del bosque"),
    (r"\b([Pp]ropi[oa]s?) (?=l[oa]s )", r"\1 de "), (r"\b(sur|nor) (?=e?oeste\b|este\b)", r"\1"),
    (r"(?<=[a-záéíóúñ]), (?=(?:Sus?|Se|Es|Habita|Tiene|Vive|Mide|El) [a-záéíóú])", ". "), (r"\blos cordillera\b", "la cordillera"),
    (r"\b(l[ao]s) (isla|costa|selva|sabana|montaña|tierra|cumbre|zona|bosque|monte|extremo|ojo|ala|pata)(?= \w+s\b)", r"\1 \2s"),
    (r"\blas (isla|costa|selva|sabana|montaña|tierra|cumbre|zona)\b", r"la \1"), (r"\blos (bosque|monte|extremo|ojo|cisne)\b", r"los \1s"),
    (r"\b([Ll])as parte (?=(?:sup|inf)eriores\b)", r"\1as partes "), (r"\bendémica propia de\b", "endémica de"),
    (r"(?<!de )(?<!en )(?<!entre )\b([Ll]os (?:adultos|machos|juveniles)|[Ll]as hembras) (tiene|posee|presenta|muestra|luce|lleva|"
     r"mide)\b", r"\1 \2n"),
    (r"\b(una (?:longitud|envergadura|altura|talla)) (?=\d)", r"\1 de "), (r"\b(garganta|cuello|cabeza) y (el |su )?peso\b", r"\1 y \2pecho"),
    (r"\by (?=[Hh]?[IiÍí][b-df-hj-np-tv-z])", "e "), (r"\bo (?=[Hh]?o[a-z])", "u "), (r"(?<=\d) e (?=\d)", " y "),
    (r"\b(norte|sur|este|oeste|nor[od]?este|sur?[do]?este|sud?oeste|centro) (?=(?:Perú|Japón|Bolivia|Arabia|Madagascar|China|India|Brasil|México|"
     r"Colombia|Venezuela|Ecuador|Argentina|Chile|Angola|Kenia|Tanzania|Australia|Borneo|Sumatra)\b)", r"\1 de "),
    (r"\bson es (?=el\b)", "es "), (r"\bes son (?=l[ao]s\b)", "son "),
    (r"\b([Ee]ndémic[oa]s?) (?=(?:l[ao]s? |el )?(?:islas?|archipiélago|península|bosques?|montañas?|sierra|cordillera)\b|(?:Las? |Los |El "
     r")?[A-ZÁ])", r"\1 de "),
    (r"\bde el (?=[a-z])", "del "))]


def limpiar(t):
    """Texto corrido, sin notas ni parentesis ni espacios de mas."""
    t = re.sub(r"[\xa0\u2009\u202f]", " ", html.unescape(t).translate(INVISIBLES))
    t = re.sub(r"(?<![.!?:»”\"])[ \t]*\n+(?=\s*[a-záéíóúñü(])", " ", t)           # un renglon partido a la mitad de la frase
    t = re.sub(r"(\b(?:de|del|en|la|el|los|las|y|por|a|con))[ \t]*\n+\s*", r"\1 ", t)
    t = re.sub(r"\[\[[^\]|]*\|([^\]]*)\]\]", r"\1", t)
    t = re.sub(r"\[[^\[\]\n]{0,60}\]", "", t)
    for mal, bien in ERRATAS_WIKI.items():
        t = t.replace(mal, bien)
    t = re.sub(r"(?<![\w'’-])[a-záéíóúñü]{2,}(?![\w'’-])", lambda m: DEDAZOS.get(m[0], m[0]), t)
    for mal, bien in CONCUERDA:
        t = mal.sub(bien, t)
    antes = None
    while antes != t:
        antes, t = t, re.sub(r"\s*\([^()]*\)", "", t)
    t = re.sub(r"\bm\s*\.?\s*s\.?\s*n\.?\s*m\.*(?:\s+de altitud)?(\s*$|\s+(?=[" + MAYUS + "]))?",
               lambda m: "msnm" + ("" if m[1] is None else "." + m[1]), t, flags=re.M)            # "m s. n. m." parece fin de frase
    t = re.sub(r"\ben (?:los|las) siguientes (?:países|lugares|estados|regiones|zonas)\s*:\s*", "en ", t)
    for que, por in ((r"[ \t]+", " "), (r" +([,.;:])", r"\1"), (r"\b(e)nd[ée]m(?:ci|ic|c)"
                                                                r"([oa]s?)\b", r"\1ndémic\2"), (r",\s*,", ","), (r"[,;]\s*\.", "."),
                     (r"\.\.(?!\.)", "."), (r"(?<=\w),(?=[^\W\d_])", ", "), (r"\b(cm|mm|kg|km|gr|g|m)\. (?=[a-z])", r"\1 "),
                     (r"(\d)(cm|km|kg|mm|m|g)\b", r"\1 \2"),
                     (r"(?<=[a-záéíóúñ]), (?=(?:Sus?|Se|Es|Habita|Tiene|Vive|Mide) [a-záéíóú])", ". "),
                     (r"(?<=[a-záéíóúñ0-9]), (En|Endémic[oa]|Nativ[oa]|Propi[oa]) ", lambda m: f", {m[1].lower()} "),
                     (r"(?<=\w)\. (?=y [a-z])", " "), (r"(?<=[a-záéíóúñ])\.(?=[" + MAYUS + r"][a-záéíóú])", ". "),
                     (r"(?<=[a-záéíóúñ]) (?=(?:Es (?:una? |nativ|endémic|propi|originari)|(?:Se la|Sus?|Habita|Vive|Mide|Menos) [a-záéíóú]))", ". "),
                     (r"(?<=[a-záéíóúñ]{4})(?<!aprox)(?<!subsp)(?<!prof)(?<!gral)\. ([a-záéíóú])(?=[a-z]* )",
                      lambda m: ". " + m[1].upper())):
        t = re.sub(que, por, t, flags=re.M)
    return t.strip()


ABREVIA = set("aprox ca ej sta sto st dr dra sr sra mt ee uu ssp subsp sp spp var cf vs núm vol pág fig lat max min máx mín gral prof fr jr".split())


def frases(t):
    """Parte en frases. No corta en iniciales ni abreviaturas."""
    sale = []
    for parrafo in t.split("\n"):
        desde = 0
        for m in re.finditer(r"[.!?]['\"»”]?\s+(?=[¿¡\"«“'" + MAYUS + r"0-9])", parrafo):
            p = (re.findall(r"\w+$", parrafo[desde:m.start()]) or [""])[0]
            if parrafo[m.start()] == "." and (len(p) == 1 and p.isalpha() and p not in "mg" or p.lower() in ABREVIA) and not (
                    p in "IVX" and re.match(r"(?:Su|Sus|El|La|Es|Se|Los|Las|En|Tiene|Mide|Habita|Vive)\s", parrafo[m.end():])):
                continue
            sale.append(parrafo[desde:m.end()].strip())
            desde = m.end()
        resto = parrafo[desde:].strip()
        sale.append(resto + "." if re.search(r"\w$", resto) and resto.count(" ") > 2 else resto)
    return [f for f in sale if f]


# la primera frase: "El tal (Sci), tambien llamado cual, es una especie de ave ..."
COPULA = re.compile(r"\b(es|era|fue|son|eran)\s+(?=(?:una?|el|la|los|las|uno|endémic[oa]s?|propi[oa]s?|nativ[oa]s?|originari[oa]s?|muy|relativamente|"
                    r"común|exclusiv[oa]s?|autócton[oa]s?|exótic[oa])\b)")
SIN_ES = re.compile(r"\b(?:es\s+|se\s+)?(?=(?:una\s+)?especie\s+(?:extinta\s+)?de\s+ave\b)")
DENTRO = (r"(?:(?:actualmente\s+|además\s+)?(?:y\s+|e\s+|siendo\s+)?(?:que\s+)?(?:es\s+)?(?:perteneciente|monotípic[oa]|monoespecífic[oa]|"
          r"pertenecientes|pertenece|integrante|integrada?|integrado|integra|miembro|(?:incluid|ubicad|situad|colocad|clasificad|agrupad|englobad|"
          r"encuadrad)[oa]s?|representante|dentro|tipo|(?:la|el)\s+(?:única|único)(?:\s+(?:ave|especie|miembro|representante|integrante|"
          r"perteneciente|pertenecientes|existente|viva|viviente|conocida))*|(?:una?|uno)\s+de\s+(?:las?|"
          r"los?)\s+(?:\w+\s+){0,2}?(?:especies\s+)?(?:pertenecientes|integrantes|miembros|incluidas|especies|que\s+integran|que\s+pertenecen)?|"
          r"únic[oa](?:\s+(?:miembro|especie|representante|integrante))?|especie|especies)\s*)?(?:a|al|del?|en|dentro\s+del?|por)?\s*")
GRANDE = r"(?:(?:gran|extensa|numerosa|amplia)\s+)?"
PEDAZOS = [re.compile(p) for p in (
    r"\s*[A-Za-zé]+iformes?\b(?:\s+perteneciente\b(?=\s*[.,]?$))?",                                      # apodiforme, Trogoniformes
    rf"\s*,?\s*(?:y\s+)?{DENTRO}(?:l[oa]\s+)?(?:orden|suborden|clado|infraorden)\s+(?:de\s+(?:los|las)\s+)?\w+",
    rf"\s*,?\s*(?:y\s+)?{DENTRO}(?:(?:la|una|a)\s+)?{GRANDE}(?:sub|super)?familia\s+"
    r"(?:monotípica\s+|monogenérica\s+)?(?:[A-Z][a-zé]+|[a-zé]+(?:idae|inae))",
    rf"\s*,?\s*(?:y\s+)?{DENTRO}(?:(?:la|una|a)\s+)?{GRANDE}(?:sub|super)?familia\s+de\s+(?:los|las)\s+(?:pájaros\s+carpinteros|barbudos\s+africanos|"
    r"martines\s+pescadores|aves\s+del\s+paraíso|pinzones\s+tejedores|patos,\s+gansos\s+y\s+cisnes|petreles\s+o\s+patines|\w+)",
    r"\s+(?:neotropical|(?:sud)?american[oa]|african[oa]|asiátic[oa]|australian[oa]|paseriforme)(?=\s+(?:perteneciente|de\s+la\s+familia|"
    r"del\s+género))|\s+neotropical(?=\s+\w)",
    r"\s*[,;]\s*(?:y\s+)?(?:la|el)\s+únic[oa]\s+(?:\w+\s+)?de\s+su\s+(?:género|familia)",
    r"\s*,?\s*de\s+la\s+familia(?=\s+(?:endémic|propi|nativ|autócton|originari)[oa]s?\s+(?:del?|en)\s)",
    r"\s*,\s+una?\s+de\s+l[ao]s\s+más\s+\w+\s+de\s+la\s+familia",
    r"\s*[,;]?\s*(?:y\s+)?(?:anteriormente|hasta\s+recientemente|hasta\s+hace\s+poco|recientemente|antiguamente|antes|"
    r"previamente)\s*(?:\u2014[^\u2014]*\u2014\s*)?(?:era\s+)?(?:situad|incluid|colocad|considerad|tratad|clasificad|ubicad|separad|denominad|"
    r"conocid|llamad)[oa]\b[^,.;]*")]
COMO_ES = (r"marin[oa]|acuátic[oa]|rapaz|nocturn[oa]|diurn[oa]|limícola|playera|pelágica|terrícola|trepador[oa]?|poco\s+conocid[oa]|"
           r"no\s+volador[oa]?|zancud[oa]|canor[oa]|terrestre|corredor[oa]|gigantes?|insectívor[oa]|migratori[oa]")
BASE_LLANA = re.compile(rf"(?:(?:una?\s+)?especie\s+(?:de\s+)?(?:aves?|pájaros?)|una?\s+ave|un\s+pájaro)\b"
                        rf"(?!\s+(?:{COMO_ES}|de\s+(?:presa|rapiña|caza)))")
BASE_OTRA = re.compile(r"(?:una?|la|el)\s+(?:(?:pequeñ[oa]|gran|rar[oa]|enorme|diminut[oa]|median[oa]|bell[oa]|hermos[oa]|únic[oa]|curios[oa]|"
                       r"llamativ[oa]|poco\s+común|relativamente|muy)\s+)*(?:especie|ave|pájaro|pajarito|[a-záéíóúñü]+)(?:\s+(?:(?:posiblemente|"
                       r"probablemente)\s+)?extint[oa])?(?:\s+de\s+(?!(?:la|los|las|el|gran|tamaño|color|vivos|América|norte|sur)\b)(?:aves?|"
                       r"pájaros?|[a-záéíóúñü]+)(?:\s+(?:pescador|carpintero|tejedor))?)?"
                       rf"(?:\s+(?:{COMO_ES}|extint[oa]|paseriforme|(?:sud|centro|norte)?american[oa]|"
                       r"african[oa]|australian[oa]|asiátic[oa]|europe[oa]|neotropical|de\s+(?:tamaño\s+(?:muy\s+)?(?:pequeño|mediano|medio|grande)|"
                       r"gran\s+tamaño|pequeño\s+tamaño|mediano\s+tamaño|presa|rapiña|caza)))*")
SIGUE = re.compile(r"\s*,?\s*(?:y\s+)?(?=(?:endémic|endémci|propi[oa]|nativ|originari|autócton|oriund|exclusiv|presente|distribuid|extendid|"
                   r"ampliamente|amplia\s|residente|natural\s|encontrad|procedente|autóct|característic|caracterizad|especialmente|muy\s|bastante\s|"
                   r"poco\s+(?:común|frecuente)|habitual|nidificante|antaño|sedentari|provenient|adaptad|plenamente\s|ligad[oa]|localizad|habitante|"
                   r"migrator|hallad|vista\s|observad|limitad|restringid|que\s+(?:\w+\s+)?(?:vive|viven|habita|se\s+\w+|cría|anida|nidifica|puebla|"
                   r"ocupa|reside|ocurre|existe|crece|abunda|inverna|vivía|habitaba|vivió|habitó|migra|tiene|mide|está|es|puede|posee|presenta|llega|"
                   r"alcanza|aparece|cuenta)\b|se\s+(?:encuentra|halla|distribuye|extiende|localiza|la\s+(?:encuentra|halla))|habita|vive|cuy[oa]|"
                   r"con\s|de\s+(?:unos|aproximadamente|inconfundible|hábitos|distribución|aspecto|tamaño|color|plumaje|cola|pico|cabeza|vivos|gran|"
                   r"pequeñ|median|amplia|América|África|Asia|Australia|Oceanía|Sudamérica|Centroamérica|Europa|Eurasia)|del?\s+(?:[A-ZÁÉÍÓÚ]|"
                   r"archipiélago|océano|continente|subcontinente|norte|sur|este|oeste|centro|sudeste|sudoeste|sureste|suroeste|noreste|noroeste|"
                   r"nordeste|extremo|interior|la[s]?\s+(?:isla|costa|cuenca|región|regiones|zona|montaña|selva|tierra|Amazon|[A-ZÁ])|"
                   r"los\s+(?:bosque|Andes|monte|[A-ZÁ]))|en\s+(?:peligro|grave|gravísimo|[A-ZÁ]|el\s|la\s|las\s|los\s)|extint|común\s|típic|"
                   r"[a-z]+(?:an[oa]|ens[ei]|eñ[oa]|asiátic[oa]|europe[oa]|antártic[oa])\s|(?:asiátic|europe)[oa]\s))")
OTRA_ORACION = re.compile(r"\s*[,;.y]*\s*(?=(?:es\s+(?:endémic|nativ|propi|originari|autócton|natural|común)|se\s+(?:encuentra|halla|distribuye|"
                          r"extiende|localiza|reproduce|la\s+(?:encuentra|halla))|habita|vive|puebla|ocupa|mide|cría|anida|aparece|inverna)\w*\s)")
QUE_VIVE = re.compile(r"que\s+(?!(?:es|fue|era|no|sol[oa]|cuenta)\b)(?=(?:se\s+(?:la\s+|le\s+|lo\s+)?)?[a-záéíóúñ]+)")
DE_FAMILIA = (r"(?:sub|[Ss]uper)?familia\s+(?:endémica\s+|monotípica\s+)?(?:(?:de\s+l[oa]s\s+)?[A-Za-z][a-z]+(?:idae|inae|oidea)|"
              r"de\s+l[oa]s\s+(?:pájaros\s+carpinteros|barbudos\s+africanos|martines\s+pescadores|aves\s+del\s+paraíso|"
              r"[a-záéíóúñ]+(?:\s+o\s+[a-záéíóúñ]+)?))\b")
SUELTO = re.compile(          # lo que se puede quitar en cualquier parte de la frase: ", perteneciente a la familia X", " del genero Y"
    r"(?<!\blos)(?<!\blas)(?:,?\s+(?:y\s+)?(?:es\s+|siendo\s+)?(?:(?:la|el)\s+)?únic[oa]\s+(?:\w+\s+){0,4}?(?:del|al|a\s+la|de\s+la|en\s+el|"
    r"dentro\s+del)\s+(?:género|familia|orden)(?:\s+monotípic[oa])?\s+\w+(?:\s+y\s+(?:del|de\s+la)\s+(?:género|familia)\s+\w+)?(?:,(?=\s+que\s))?|"
    r",?\s+(?:(?:y\s+)?(?:que\s+)?(?:perteneciente|pertenece|miembro|integrante|incluid[oa]|representante)s?\s+)?(?:de|en|a|dentro\s+de)\s+la\s+"
    rf"{DE_FAMILIA}(?:,(?=\s+(?:que|cuy[oa]s?)\s))?|"
    r",?\s+(?:monotípic[oa]\s+|monoespecífic[oa]\s+)?(?:dentro\s+)?del\s+género\s+(?:monotípico\s+)?[A-Z][a-z]+\b(?:,(?=\s+que\s))?|"
    r",?\s+(?:y\s+)?(?:que\s+)?(?:perteneciente|pertenece|incluid[oa]|integrante)s?\s+(?:al?|en|del?)\s+(?:la\s+|el\s+)?(?:sub|super)?(?:familia|"
    r"género|orden)\s+(?:monotípico\s+|monoespecífico\s+)?\w+|,?\s+(?:con|sin|no\s+presenta|presentando|"
    r"presenta)\s+(?:\w+\s+){0,3}dimorfismo\b.*(?=[.]$)|\s+[A-Za-zé]+iformes?\b(?=\s+(?:de|que|en|cuy)\b))")
DESCRITA = re.compile(r"^(?:Fue descrit|Es monotípic|Pertenece|Es (?:un )?miembro)[^.;]*?\s+y\s+(?=(?:es (?:un |endémic)|se (?:la )?encuentra)\w*\s)")


def grande(t):
    return t[:1].upper() + t[1:]


def primera(f):
    """La primera frase sin nombres ni taxonomia: "Es una especie endemica de Java", "Habita en Peru". O '' si no queda nada."""
    m = COPULA.search(f) or SIN_ES.search(f)               # a veces al articulo se le olvida el "es"
    if not m or m.start() > 900:
        return ""
    verbo, f = f[m.start():m.end()].strip() or "es", SUELTO.sub("", f[m.end():])
    verbo = grande(verbo if verbo in ("es", "era", "fue", "son", "eran") else "es")
    f = re.sub(r"^una especie de (?=(?:una? )?(?:pequeñ|gran|median)\w* (?:ave|pájaro)\b)(?:una? )?", "una ", f)
    f = re.sub(r"^(una? (?:especie de )?(?:ave|pájaro)) \w+iformes? (?=(?:pequeñ|median|gran|rar|robust|diminut|esbelt|omnívor)\w*)", r"\1 ", f)
    if re.match(r"(?:una (?:subespecie|raza|familia)|un (?:género|orden)|el nombre|la subespecie)\b", f):
        return ""
    llana = BASE_LLANA.match(f)
    base = llana or BASE_OTRA.match(f)
    if not base:
        return f"{verbo} {f}"
    cabeza, resto = base[0].strip(), f[base.end():]
    extinta = re.match(r"\s+extint[oa]\b", resto)
    if extinta:
        cabeza, resto, llana = cabeza + extinta[0], resto[extinta.end():], None
    quito, sigue = False, True
    while sigue:
        sigue = False
        for p in PEDAZOS:
            m = p.match(resto)
            if m and m.end():
                resto, quito, sigue = resto[m.end():], True, True
    otra = OTRA_ORACION.match(resto)                        # "..., es endemica de Coco": lo que sigue ya es una oracion
    if otra:
        return grande(resto[otra.end():])
    s = SIGUE.match(resto)
    if s:
        resto = resto[s.end():]
    elif not re.search(r"\w", resto):
        return "" if llana or not re.search(r"\s", cabeza.replace("especie de", "").strip()) else f"{verbo} {cabeza}."
    elif quito:
        return ""
    else:
        return f"{verbo} {cabeza}{resto}"
    if llana:
        v = QUE_VIVE.match(resto)
        if v or re.match(r"(?:se|habita|vive)\s", resto):
            return grande(resto[v.end():] if v else resto)
        cabeza = "una especie" if "especie" in cabeza else cabeza
    return re.sub(r"^(\w+) una? (?=(?:nativ|endémic|originari|propi|autócton)[oa]\b)", r"\1 ", f"{verbo} {cabeza} {resto}")


def palabras(lista):
    """Expresion que encuentra cualquiera de estas palabras. El _ hace de espacio."""
    return re.compile(r"\b(?:" + "|".join(lista.split()).replace("_", r"\s+") + r")\b", re.I)


LUGAR = palabras(r"endémic[oa]s? endemismo propi[oa]s?_(?:del?|exclusivamente) nativ[oa]s? autócton[oa]s? natural_del? extendid[oa]s? "
                 r"encontrad[oa]_en procedente provenientes?_del? originari[oa]s? oriund[oa] viv[ei]n? vivía vivió habitan? habitó habitaba "
                 r"encontrar(?:se|la|lo)? confinad[oa] restringid[oa] se_limita_al? hábitats?(?:_natural(?:es)?)?_(?:es|son) limitad[oa]_al? "
                 r"se_(?:l[aeo]s?_)?(?:encuentra|halla|distribuye|extiende|localiza|reproduce|observa)n? distribu(?:ye|yen|id[oa]s?|ción) va_desde "
                 r"abarcan? difundid[oa]s?_(?:en|por|a) dispers[oa]s?_(?:en|por) desde_(?!el_nivel|l[oa]s_\d).{3,60}_hasta "
                 r"sitios?_de_(?:reproducción|cría|anidación) presente_(?:en|desde|por) pueblan? ocupan? (?:típic|característic)[oa]s?_del? "
                 r"(?:crían?|anidan?|nidifican?|aparecen?|ocurren?|común|comunes|frecuente|habitual|habituales)(?:_\w+mente)?_en invernan? reside "
                 r"residente hallarse verse_en")
SITIO = re.compile(r"(?<![.!?]\s)(?<!^)\b(?:[" + MAYUS + r"][\wáéíóúñü'’-]{2,}|norte|sur|este|oeste|centro|sudeste|sureste|suroeste|sudoeste|noreste|"
                   r"noroeste|nordeste|península|continente|subcontinente|archipiélago|meseta|altiplanicie|hemisferio|(?:sub)?árt?ctic[oa]s?|"
                   r"(?:sub)?ártic[oa]s?|(?:sub)?antártic[oa]s?|african[oa]s?|asiátic[oa]s?|europe[oa]s?|(?:sud|sur|norte|centro|"
                   r"meso)?american[oa]s?|australian[oa]s?|neozelandes\w*|siberian[oa]s?|hawaian[oa]s?|mexican[oa]s?|brasileñ[oa]s?|colombian[oa]s?|"
                   r"ecuatorian[oa]s?|peruan[oa]s?|venezolan[oa]s?|chilen[oa]s?|argentin[oa]s?|filipin[oa]s?|chin[oa]s?|japones\w*|indonesi[oa]s?|"
                   r"malay[oa]s?|mediterráne[oa]s?|tibetan[oa]s?|andin[oa]s?|amazónic[oa]s?|caribeñ[oa]s?|antillan[oa]s?|océanos?\s+tropical(?:es)?|"
                   r"mares\s+tropicales|islas\s+tropicales)\b")
NO_ES_SITIO = re.compile(r"(?:matorral\w*|tipo)\s+[Mm]editerráne[oa]s?")
PROPIO = re.compile(r"(?<![.!?]\s)(?<!^)\b[" + MAYUS + r"][\wáéíóúñü'’-]{2,}")          # un sitio con nombre dice mas que "sudamericana"
DE_ALLA = re.compile(r"(?:Es|Era) una? (?:[a-záéíóúñ]+ ){1,4}(?:del? (?:l[ao]s? )?[A-ZÁ]|del (?:archipiélago|norte|sur|este|oeste|centro|"
                     r"[sn][uo]r?[dt]?e?ste|noroeste)\b)|(?:Es|Era) (?:una?|la|el) (?:[a-záéíóúñ]+ ){1,5}(?:african|asiátic|(?:sud|sur|norte|"
                     r"centro)?american|amazónic|andin|australian|europe|antártic)[oa]\b")
HABITAT = palabras(r"bosques? selvas? manglar\w* pantanos? humedal\w* sabanas? montañ\w+ páramos? costas? playas? desiert\w+ matorral\w* jardin\w* "
                   r"jardín parques? ciudad\w* urban\w+ ríos? lagos? lagunas? arroyos? quebradas? pradera\w* pastizal\w* estepas? tundra mar(?:es)? "
                   r"océanos? acantilad\w+ sotobosque dosel cultivos? tierras_bajas altitud msnm marism\w+ juncal\w* carrizal\w* taiga yungas? "
                   r"caatinga cerrado chaco puna laderas? estuarios? arrecifes? arrozal\w* bamb[uú]\w* herbazal\w* arbust\w+ ciénagas?")
MEDIDA = re.compile(r"\d\s*(?:cm|centímetros|metros|m|mm|g|gr|gramos|kg|kilos?|kilogramos)\b(?!\s*(?:de altitud|sobre|snm|de altura sobre))")
TAMANO = palabras("miden? pesan? medir pesar tamaño talla peso longitud envergadura largo_total de_largo pequeñ[oa] grande diminut[oa] median[oa] "
                  "robust[oa] esbelt[oa]")
RECORD = re.compile(r"\b(?:más\s+(?:grande|pequeñ[oa]|pesad[oa]|alt[oa]|larg[oa]|rápid[oa])s?|mayor(?:es)?|menor(?:es)?)\s+(?:de|del|entre|ave|aves|"
                    r"especie|en|que\s+existe)\b")
PARTES = palabras("plumajes? cuerpo(?!_de_agua) cabeza pecho vientre abdomen dorso espalda lomo manto flancos rabadilla partes_(?:inferiores|"
                  "superiores) corona garganta cresta copete penacho capucha capuchón mejillas barbilla mentón cuello rostro cara disco_facial "
                  "hombros? (?:zonas?|parte|región)_(?:inferior|superior|ventral|dorsal)(?:es)?(?!_(?:del?|de_las?|de_sus?)_(?:pico|alas?|cola|patas|"
                  "mandíbula|ojos?)) (?:dorsal|ventral)mente")
DETALLES = palabras("picos? cola alas? patas ojos? cejas? antifaz máscara collar frente nuca")
COLORES = palabras(r"negr[oa]s? blanc[oa]s? roj[oa]s? rojiz[oa]s? azul(?:es|ad[oa]s?)? verdes? verd[ou]s[oa]s? verdusc[oa]s? amarill[oa]s? naranjas? "
                   r"anaranjad[oa]s? pard[oa]s? marr(?:ón|ones) castañ[oa]s? gris(?:es|áce[oa]s?)? canela ruf[oa]s? rosad[oa]s? rosáce[oa]s? rosas? "
                   r"violetas? púrpura morad[oa]s? iridiscentes? brillantes? motead[oa]s? rayad[oa]s? listad[oa]s? manch\w+ franjas? bandas? "
                   r"barrad[oa]s? barras? dorad[oa]s? turquesas? crema ocre rayas estriad[oa]s? estrías escamad[oa]s? escarlatas? carmesí bermellón "
                   r"celestes? esmeraldas? oliv(?:a|áce[oa]s?) amarillent[oa]s? blancuzc[oa]s? blanquecin[oa]s? negruzc[oa]s? pardu[sz]c[oa]s? "
                   r"cobriz[oa]s? broncead[oa]s? platead[oa]s? leonad[oa]s? (?:plumaje|color|tonos?|coloración)_(?:muy_)?(?:oscur|clar|apagad|"
                   r"discret|críptic)[oa]s? cenicient[oa]s? violáce[oa]s? acanelad[oa]s? cafés café_(?:clar|oscur|rojiz|grisáce|amarillent)[oa] "
                   r"color_café lila magenta pizarra")
ENTERA = re.compile(r"(?:(?:(?:El|Los|Un) (?:machos?|adultos?)|Ambos(?: sexos)?)(?: (?!(?:tiene|posee|presenta|muestra|luce|lleva|mide|pesa|que|"
                    r"se)n?\b)[\w-]+){0,6}? (?:(?:es|son|era) (?!más|menos|similar|parecid|fácil|muy fácil|de mayor|de menor|un poco|ligeramente)|"
                    r"(?:tiene|posee|presenta|luce)n? (?:el |un |su |una )?(?:plumaje|coloración|cuerpo|tonos?|color(?:es)?)\b)|(?:El|Su) plumaje(?! "
                    r"de(?:l| las?| los| sus?) (?:hembra|resto|juvenil|jóven|joven|cabeza|cola|alas?|garganta|cuello|cara))|(?:El|Su) color (?:es|"
                    r"general|del? (?:su |sus )?(?:cuerpo|plumaje|ave|machos?|adultos?|partes)|dominante|predominante|principal|más)\b|(?:La|Su) "
                    r"coloración(?! de(?:l| las?| los) (?:hembra|juvenil|jóven|joven))|(?:De|Con) (?:plumaje|color)|Plumaje (?:\w+mente|todo|"
                    r"uniforme|general)\b|Por (?:arriba|encima|debajo|abajo)|(?:Tiene|Posee|Presenta|Luce|Muestra) (?:el|la|una?|su) (?:plumaje|"
                    r"coloración)|(?:Es|Son|Era) (?:[\w-]+ ){0,8}?(?:(?:de|con) (?:un |el )?(?:color|plumaje|coloración|tono)|por (?:arriba|encima|"
                    r"debajo|abajo)|(?:completa|entera|total|principal|mayor|predominante)mente|tod[oa])\b)", re.I)
# lo que solo se ve a ratos o en unos cuantos no sirve para decir de que color es
A_RATOS = palabras(r"a_veces algun[oa]s_(?:son|tienen|presentan|ejemplares|individuos|machos|adultos) en_eclipse (?:demás|otras|"
                   r"algunas)_(?:subespecies|razas|poblaciones) pueden?_(?:ser|tener|presentar|estar|permanecer|mostrar)")
OCULTA = re.compile(r"\bocult[oa]s?\b|\bausentes?\b")
SENAS = palabras(r"distingu\w+ identific\w+ reconoc\w+ inconfundible característic\w+ llamativ\w+ separarla forma_de_corazón")
CANTO = palabras(r"canto canta cantos llamado llamada vocaliza\w* silbidos? trinos? reclamo gorje\w+")
CONDUCTA = palabras(r"se_alimenta aliment\w+ come insect\w+ frutas? frutos? semillas? néctar peces migrator\w+ nocturn\w+ diurn\w+ colonias? "
                    r"parejas? grupos? bandadas? vuela vuelo bucea")
ESTORBA = palabras(r"subespecies? razas? nominal nominotípica nominada conespecífic\w+ anteriormente antiguamente taxonom\w+ taxón clados? "
                   r"filogen\w+ filogén\w+ géneros? familias? orden descrit[oa]s? describió clasific\w+ superespecie sinónim\w+ híbrid\w+ "
                   r"monotípic\w+ politípic\w+ holotipo epónim\w+ conmemora\w* honor homenaje epíteto etimol\w+ científic[oa]s? nombres? nombrad\w+ "
                   r"denomina\w* llamad[oa]s?_así ornitólog\w+ naturalistas? autores genétic\w+ ADN fósil\w* parentesco emparentad\w+ congénere\w* "
                   r"separad[oa]s? tratad[oa]s? considerad[oa]s? consideraba\w* considera descubiert\w+ descubri\w+ especímenes espécimen museo "
                   r"publicad\w+ estudios? registr\w+ avistamiento\w* siglo años? década\w* ejemplares censo\w* UICN IUCN BirdLife sello\w* "
                   r"escudo(?!_guayan)\w* Lista_Roja estado_de_conservación semanas meses edad mascota amenaz\w+ evidencia\w* calentamiento "
                   r"se_separ(?:ó|aron) vulnerable emblem\w+ estatal nacional \w+idae \w+inae en_relación_con")
JERGA = palabras(r"píleo pileo lorum lorums loros?_(?:negr|gris|blanc)\w* superciliar\w* rémiges remeras rectrices coberter\w+ cobertor\w+ primarias "
                 r"secundarias terciarias tarsos? culmen mandíbula\w* maxilar? auricular\w* escapular\w* infracoberter\w+ supracoberter\w+ "
                 r"infracaudal\w* supracaudal\w* obispillo subterminal\w* bigotera\w* submalar\w* malar(?:es)? cloaca cloacal crissum calcáneo\w* "
                 r"dimorfismo filoplumas vibrisas narinas cere iris axilar\w* loral\w* postocular\w* vermiculad\w* anteado\w* ápice\w* raquis álula "
                 r"eclipse nupcial neotrop\w* neotróp\w* holártic\w* paleártic\w* neártic\w* afrotrop\w*")
CRIA = palabras(r"nidos? huevos? puesta incub\w+ polluelos? pichones eclosi\w+ cortejo nidada")
COMPARA = palabras(r"especies?_similar(?:es)? población poblaciones similar(?:es)?_al? parecid[oa]s?_al? se_parece\w* más_\w+_que_(?:el|la|los|las|"
                   r"otr\w+) a_diferencia al_igual_que igual_que semejante\w* se_diferencian?_(?:de|por) por_ejemplo (?:el|la|los|las)_mism[oa]s?")
FECHA = re.compile(r"\b(?:en|de|del|desde|hasta|año) (?:1[5-9]|20)\d\d\b(?!\s*(?:m\b|msnm|metros|g\b|km|a\b|y\b|-|–))")
OCASIONAL = palabras(r"visitantes?_(?:raro|ocasional|accidental)\w* divagantes? vagabund\w+ vagabunde\w+ ocasionalmente accidentalmente")
OTRA_EDAD = re.compile(r"(?:De igual forma, )?(?:(?:Los|Las|El|La)\s+(?:\w+\s+){0,2})?(?:juvenil|joven|jóvenes|inmadur|polluel)|(?:\w+ ){1,8}de "
                       r"l[ao]s (?:\w+ )?(?:juvenil|jóvenes)", re.I)
# la hembra suele ser la menos vistosa: pierde la frase que solo habla de ella ("La hembra es como el macho, pero mas opaca")
ELLA = re.compile(r"(?:(?:En )?(?:las?|los|el) (?:(?!machos?\b|ambos\b)[\w,]+ ){0,6}?)?hembras?\b(?!.*(?:\by|[,;]|\bpero|\bmientras(?: que)?) (?:en "
                  r")?(?:el|los|sus) machos?\b(?! (?:inmadur|joven|jóven|juven)))", re.I)
MENUDENCIA = re.compile(r"(?:No|En (?:el |la )?[A-Z]\w*|El pico tiene |.*\btambién\b|El plumaje del resto|(?:Las|Sus) patas|Los ojos|El iris)\b")
ESTE = re.compile(r"(?:Est[ae] ([a-záéíóúñü]+)|Estas aves)\b")
NO_ES_AVE = set("género grupo familia subespecie raza población isla zona región país nombre término hecho cambio comportamiento canto llamado "
                "sonido color coloración característica diferencia distribución hábitat área primer primera segundo segunda clado orden división "
                "clasificación tipo lugar sitio época periodo período temporada momento proceso fenómeno parte caso pluma mancha banda franja patrón "
                "combinación forma manera razón motivo sentido estudio trabajo artículo taxón nido huevo dieta situación técnica conducta actividad "
                "parche plumaje adaptación tendencia pérdida estrategia tamaño lista última último mismo misma otra otro ahora".split())
DEPENDE = re.compile(r"(?:Todo el resto\b|Al norte de su distribución|Est[aeo]s?\s|Tienen? el mism[oa]s?\s|El área más grande\s|Las? (?:islas?|"
                     r"región)\s|[A-Z]\. ?[a-z]|Es el (?:más pequeñ[oa]|miembro)(?:,| de mayor tamaño)|(?:Pequeños números|Amb[oa]s|Ellos|Allí|"
                     r"Además|También|Tampoco|Sin embargo|Por|En cambio|Desde allí|Y|Después|Otr[oa]s?|Algun[oa]s|Aunque|A pesar|A diferencia|Al "
                     r"igual|A veces|La primera|El último|El resto|Los de|Donde|Cuando|Mientras|Como|Salvo|Fuera|Más tarde|Ahora|Junt[oa]s?|No se|Se "
                     r"reconoce|Se conoce|Se l[ae] conoce|La población del?)\b)")
RARO = re.compile(r"[{}\[\]|<>=\\_@#*~^\ufffd]|[a-záéíóúñ]{3}\.[a-záéíóúñ]|tratamos aquí|\bmiembros?\s*[,.;]|\b(?:el|un|los) miembros? (?!de)", re.I)
VERBO = palabras(r"es son era eran fue fueron está están sea tiene tienen tenía posee poseen presenta presentan muestra muestran luce lucen lleva "
                 r"llevan mide miden pesa pesan alcanza alcanzan llega llegan vive viven vivía vivió habita\w* habitó puebla\w* ocupa\w* anida\w* "
                 r"cría\w* nidifica\w* reside\w* inverna\w* migra\w* existe\w* aparece\w* ocurre\w* abunda\w* prefiere\w* frecuenta\w* cubre\w* "
                 r"abarca\w* va van incluye\w* puede\w* suele\w* se_(?:l[aeo]s?_)?\w+ carece\w* hace\w* emite\w* canta\w* come\w* consiste\w* "
                 r"parece\w* varía\w* difiere\w* destaca\w* predomina\w* contrasta\w* termina\w* forma\w* exhibe\w* recibe\w* recuerda\w* vuela\w* "
                 r"caza\w* busca\w* construye\w* presente_en pone\w* comparte\w* comprende\w* encontramos falta\w* cuenta\w* oscila\w* ronda\w* "
                 r"permanece\w* pasa\w* tiende\w* utiliza\w* usa\w* bucea\w* ha han")


def rasgos(f, nombre=None):
    """Que cuenta la frase y cuanto vale. nombre: expresion con los nombres del ave, para no tomar su apellido por un lugar."""
    g = NO_ES_SITIO.sub("", nombre.sub("", f) if nombre else f)
    x, sitios = {}, len(SITIO.findall(g))
    if LUGAR.search(f) or DE_ALLA.match(f):
        if sitios:
            propios = len(PROPIO.findall(re.sub(r"^(?:(?:El|La|Los|Las|Est[ea]) )?(?:[" + MAYUS + r"][\wáéíóúñü-]+ )+", "", g)))
            x["lugar"] = (3.4 if propios else 2.8) + 0.2 * min(propios, 4) + 0.05 * min(sitios - propios, 4) + 0.4 * ("Colombia" in f)
        elif re.search(r"\b(?:viv|habit|encuentr|encontr|endémic|nativ|cría|anida)", f, re.I):
            x["lugar"] = 0.8                                  # "vive en bosques": no dice de que parte del mundo
    if HABITAT.search(f):
        x["habitat"] = 1.2
    if MEDIDA.search(f) and TAMANO.search(f):
        x["tamano"] = 1.15
    elif RECORD.search(f):
        x["tamano"] = 1.3
    elif TAMANO.search(f) and re.search(r"\b(?:ave|pájaro|especie|tamaño)\b", f):
        x["tamano"] = 0.9
    colores, partes = {w.lower()[:5] for w in COLORES.findall(f)}, {w.lower()[:5] for w in PARTES.findall(f)}
    ella, a_ratos = ELLA.match(f), A_RATOS.search(f.split(",")[0]) or OCULTA.search(f)
    if colores and ENTERA.match(f) and not ella and not a_ratos:
        partes |= {"toda", "ella"}                            # vale mas que un solo pedazo del cuerpo
    valor = 0.45 * min(len(colores), 4) + 0.5 * min(len(partes), 4) + 0.3 * min(len({w.lower() for w in DETALLES.findall(f)}), 3)
    if not partes and re.search(r"\b(?:se alimenta|come|comen)\b", f):
        valor = 0                                             # "se alimenta de las partes verdes de las plantas"
    if valor:
        x["rasgo"] = min(valor, 1.6 if ella else 2.4) + 0.3 * max(0, valor - 2.4) * (not ella) + 0.6 * bool(SENAS.search(f))
        if partes and COLORES.search(g) and not ella and not a_ratos:
            x["color"] = 0.8                                  # de que color es: lo que mas ayuda a reconocerla
    if CANTO.search(f):
        x["canto"] = 1.0
    if CONDUCTA.search(f):
        x["conducta"] = 0.5
    return x


def resta(f):
    """Lo que pierde por hablar de lo que no ayuda a reconocerla."""
    m = 1.6 * len(ESTORBA.findall(f)) + 0.7 * len(JERGA.findall(f)) + 1.5 * len(CRIA.findall(f)) + 0.9 * len(COMPARA.findall(f))
    m += 2.5 * (sum(w in generos() for w in re.findall(r"\b[A-Z][a-z]+\b", f)) + bool(re.search(r"\b[A-Z]\. (?:[a-z]\. )?[a-z]{4,}", f)))
    m += 0.25 * max(0, len(re.findall(r"\d+", f)) - 4)
    m += 0.9 * bool(re.search(r"\b(?:el|la) mism[oa]\b(?!.*(?:sexos|hembra))", f)) + 2 * bool(FECHA.search(f)) + 1.2 * bool(OCASIONAL.search(f))
    m += 2.5 * bool(OTRA_EDAD.match(f)) + 1.3 * bool(ELLA.match(f)) + 0.6 * bool(MENUDENCIA.match(f)) + 0.6 * bool(A_RATOS.search(f.split(",")[0]))
    m += 1.2 * bool(re.match(r"(?:Específicamente |Sobre todo )?[Ee]n (?!Colombia)[^,]{3,60},|La reserva", f))
    m += 0.4 * (not VERBO.search(f))
    return m + min(0.5 * max(0, f.count(",") - 5), 1.5) + 0.6 * f.count("\u2014") + 0.2 * f.count(":")


@lru_cache(maxsize=1)
def generos():
    """Generos de aves que no son tambien una palabra o un lugar."""
    return {a["nombre_cientifico"].split()[0] for a in aves()} - {"Sula", "Junco"}


NOMINAL = re.compile(r"(?:(?:El|La|Los|Las|Su|Sus) )?(?:plumaje|coloración|cuerpo|cabeza|dorso|espalda|partes (?:superiores|inferiores|dorsales|"
                     r"ventrales)|garganta|pecho|vientre|abdomen|corona|cuello|cara|alas|cola|pico|machos?|hembras?|adultos?)\b(?=.{12})", re.I)


def cierra(t):
    """El pedazo de frase con su punto: sin la coma o el punto y coma que quedaba al cortar."""
    return re.sub(r"[\s,;:.]+$", "", t) + "."


def sirve(f):
    """Una frase entera y limpia: empieza en mayuscula, tiene verbo (o describe el plumaje), termina en punto y cierra sus comillas."""
    return (12 <= len(f) <= MAXIMO and f[-1] in ".!" and re.match(r"[" + MAYUS + r"¡]", f) and not RARO.search(f)
            and (VERBO.search(f) or NOMINAL.match(f) and COLORES.search(f))
            and "(" not in f and ")" not in f and f.count('"') % 2 == 0 and f.count("«") == f.count("»") and f.count("“") == f.count("”")
            and f.count(":") <= ("," in f.split(":")[-1]) and not SIN_FINAL.search(f) and not A_MEDIAS.search(f))


# "tanto en el Cerrado": falta el "como en ..."
A_MEDIAS = re.compile(r"\btanto (?:en|el|la|los|las|del?|por|a|al|para|machos?|hembras?)\b(?!.*\bcomo\b)")
SIN_FINAL = re.compile(r"\b(?:de|en|y|por|una?|siguientes países|entre (?!otr[oa]s)\w+)\.$")
SOBRA = re.compile(r"(?:, (?:incluyendo|inclusive|incluid[oa]s?|encontrándose|concretamente|en particular|en especial|principalmente en|siendo|"
                   r"aunque|tales como|como|donde|pero|ya que|pues|lo que|mientras|cuy[oa]s?|considerad[oa]|por lo que|sin embargo)\b|\s+y\s+(?:fue|"
                   r"ha sido)\s|\s+(?:y\s+)?que\s+(?:ha|han)\s+sido\s|:|;).*$", re.S)
APARTE = re.compile(r",? (?:donde|cuy[oa]s?)\b| y, |, (?:(?:que|aunque|pero|se estima|al igual que)\b|y (?:es|se|su|la|el|los|las|ha|está)\b)")

# "la cabeza es negra, el pecho blanco y ...": se puede quedar en el primer color si lo que sigue ya es de otra parte del cuerpo
OTRA_PARTE = re.compile(r", (?=(?:y |mientras que )?(?:el|la|los|las|su|sus|tienen?|presentan?|poseen?) )")
UN_DETALLE = re.compile(r", (?=(?:con|clar[oa]|más|algo) )")
EN_COLOR = re.compile(r"\b(?:negr|negruzc|blanc|blanquecin|roj|rojiz|azul|azulad|verd|verdos|amarill|naranj|anaranjad|pard|marr[oó]n|castañ|gris|"
                      r"grisáce|canel|ruf|ocre|crem|rosad|rosáce|violet|púrpura|morad|dorad|turques|oliv|clar|oscur|brillant|metálic|intens|pálid|"
                      r"viv|opac|rayad|manchad|motead)\w{0,4}$")

# "Se encuentra en Angola, Benin, ... y Zambia": si no cabe, quedan los primeros cuatro paises y el ultimo
PAIS = r"(?:el |la |las |los |sur de |norte de )?[A-ZÁÉÍÓÚ][\wáéíóúñü'’-]*(?: (?:del?|la|los|[\wáéíóúñü]+)){0,4}"
LISTA_LARGA = re.compile(rf"((?:{PAIS}, ){{3}}{PAIS}), (?:{PAIS}, ){{2,}}(?:{PAIS} )?(?=[ye] )")


# "La hembra es verde; el pecho es canela. Su cola es redonda": lo que sigue habla todavia de la hembra y suelto enganaria
DE_OTRO = re.compile(r"(?:(?:En )?(?:las?|los|el|est[ae]|algun[oa]s|otras?) (?!(?:\w+ ){0,3}?(?:machos?|adult[oa]s?|sexos)\b)(?:\w+ "
                     r"){0,3}?)?(?:(hembras?)|juvenil(?:es)?|joven|jóvenes|inmadur[oa]s?|polluelos?|pichon(?:es)?|pollos?|subespecies?|razas?|"
                     r"nominal)\b(?!.*\b(?:más (?:pequeñ|grand)|tamaño))", re.I)
DE_LOS_DOS = re.compile(r"(?:El|Los|Las|Sus?) (?:pico|iris|ojos?|patas|pies)\b")           # el macho y la hembra los tienen iguales
DE_NUEVO = re.compile(r"(?:En )?(?:(?:el|los|ambos|tanto) (?:\w+ )?(?:machos?|adultos?|sexos)|ambos)\b", re.I)


def sigue_igual(f):
    """La frase no dice de quien habla, o sea del mismo que la anterior: "Su cola es redonda", "Tiene el pecho gris"."""
    m = re.match(r"(?:(?:El|La|Los|Las|Sus?) )?(\w+)", f)
    return bool(m and not LUGAR.search(f) and (
        f.startswith("Su") or m[1].lower() in ("partes", "plumas", "corona", "nuca", "garganta", "iris", "también", "además", "por")
        or any(x.fullmatch(m[1].lower()) for x in (PARTES, DETALLES, JERGA, VERBO))))


# a estas solo les falta el verbo: "Especie originaria del sur de Asia", "De plumaje pardo rojizo"
SIN_VERBO = [(re.compile(a), b) for a, b in (
    (r"^Ave (?=\w)", "Es un ave "), (r"^De (?=(?:color|plumaje|tamaño) )", "Es de "),
    (r"^(Endémic|Nativ|Propi|Originari)([oa]) (?=del?\b)", lambda m: f"Es {m[1].lower()}{m[2]} "), (r"^Distribuid[oa] (?=por\b)", "Se distribuye "))]


class Corte(str):
    """Una frase a la que se le quito un detalle para que quepa: vale un poco menos que entera."""


def oraciones(texto, es_intro):
    """(frase, habla de otro) de un pedazo del articulo; la primera de la introduccion, sin "El tal es una especie de ave"."""
    for parrafo in limpiar(texto).split("\n"):
        ajeno = None
        for f in frases(parrafo):
            propio = DE_OTRO.match(f)
            ajeno = propio or (ajeno if sigue_igual(f) else None)
            yield primera(f) if es_intro else SUELTO.sub("", f), bool(ajeno and not propio and not (ajeno[1] and DE_LOS_DOS.match(f)))
            es_intro = False


def candidatas(texto, es_intro, falso=None):
    """Las frases de un pedazo del articulo que se podrian mostrar, enteras o sin lo que sobra al final. falso: lo que no es cierto."""
    for f, ajeno in oraciones(texto, es_intro):
        if ajeno:
            continue
        f = ES_ELLA[0].sub(ES_ELLA[1], f)
        if not VERBO.search(f):
            for falta, con in SIN_VERBO:
                f = falta.sub(con, f)
        f = grande(re.sub(r"^(?:(?:Es|Son), (?=además)|(?:En concreto|En general|Concretamente|Es decir|Normalmente|Actualmente|Asimismo|Además(?! "
                          r"del?\b)),?\s+)", "", DESCRITA.sub("", f)))
        if len(f) > MAXIMO and f.count(",") > 7:
            f = LISTA_LARGA.sub(r"\1… ", f, count=1)
        este = ESTE.match(f)
        if DEPENDE.match(f) and not (este and este[1] not in NO_ES_AVE and not VERBO.fullmatch(este[1] or "aves")):
            continue
        partes, de_otro = [], False
        for g in f.split(";"):
            if partes and not VERBO.search(re.sub(r"\bque [^,]*", "", g)) and not COLORES.search(g):
                continue                                          # "sus habitats son: los esteros; los pajonales que pueden ..."
            de_otro = bool(DE_OTRO.match(g.strip())) or de_otro and not DE_NUEVO.match(g.strip())
            if not partes or not de_otro or DE_OTRO.match(g.strip()):
                partes.append(cierra(grande(g.strip())))
        errada = bool(falso and re.search(falso, f))
        if not errada and ";" in f and LUGAR.search(f) and sum(bool(PROPIO.search(g)) for g in f.split(";")) > 1:
            partes = []                                       # "vive en el norte; tambien en el sur": media frase engana
        corta = cierra(SOBRA.sub("", f))
        if ";" in f[:len(corta) + 1] and not partes or (
                "también" in f[len(corta):] and not re.search(r"\b(?:principal|mayor|especial)mente\b|\bsobre todo\b", corta)):
            corta = f
        partida = []                                              # larga o enredada: solo hasta donde empieza otra idea
        if errada or len(corta) > MAXIMO or resta(corta) > 1.5 or not sirve(corta):
            partida = [cierra(f[:m.start()]) for m in re.finditer(", ", f)
                       if len(f) > MAXIMO > m.start() and not PROPIO.search(f[m.start():])][-1:]
            partida += [cierra(f[:m.start()]) for m in APARTE.finditer(f) if not re.match(r".{0,12}\b(?:también|además)\b", f[m.start():])]
        if len(f) > 90 and COLORES.search(f):
            partida += [cierra(f[:m.start()]) for m in OTRA_PARTE.finditer(f) if m.start() > 35 and EN_COLOR.search(f[:m.start()])]
            partida += [Corte(cierra(f[:m.start()])) for m in UN_DETALLE.finditer(f)
                        if m.start() > 35 and EN_COLOR.search(f[:m.start()]) and "olores" not in f]
        for g in dict.fromkeys((f, *partes, corta, *partida)):
            if sirve(g) and not (g in partes[1:] and DEPENDE.match(g)):
                yield g


CIFRA = r"\d{1,3}(?:[., ]\d{3})+|\d+(?:[.,]\d+)?"
CON_UNIDAD = re.compile(rf"({CIFRA})(?:\s*(?:a|y|e|o|-|–|hasta|entre)\s*(?:los\s+)?({CIFRA}))?\s*"
                        r"(cm|mm|m|centímetros|milímetros|metros|g|gr|gramos|kg|kilos?|kilogramos)\b")
VALE = {"mm": 0.1, "milímetros": 0.1, "m": 100, "metros": 100, "kg": 1000, "kilo": 1000, "kilos": 1000, "kilogramos": 1000}   # los demas, 1
OTRA_COSA = re.compile(r"envergadura|colas?\b|pico|\balas?\b|tarso|cresta|altitud|altura|\balto\b|snm|diámetro|penacho|plumas|huevo|patas")


EN_CIFRAS = {w: str(k) for k, w in enumerate("cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince".split())} | {
    "veinte": "20", "treinta": "30", "cuarenta": "40", "cincuenta": "50"}


def imposible(f, medida):
    """Dice un peso o un largo que esta especie no puede tener: "mide unos 20 m de largo". medida: (gramos, centimetros)."""
    f = re.sub(r"(?<!ta y )\b(\w+)(?= (?:cm|cent[ií]metros|metros|gramos|kilo\w*)\b)", lambda m: EN_CIFRAS.get(m[1], m[1]), f)
    for m in CON_UNIDAD.finditer(f):
        antes = re.split(r"\d", f[:m.start()])[-1][-45:]                      # de que habla esta cifra y no la anterior
        despues = re.split(r"[\d,;.]| y ", f[m.end():])[0][:30]
        cifras = [float(re.sub(r"[., ]", "", x) if re.fullmatch(r"\d{1,3}(?:[., ]\d{3})+", x) else x.replace(",", ".")) for x in m.groups()[:2] if x]
        valor = sum(cifras) / len(cifras) * VALE.get(m[3], 1)
        if m[3][0] in "gk":
            mal = not 0.42 < valor / medida[0] < 2.5
        elif "envergadura" in antes + despues:
            mal = not 0.9 < valor / medida[1] < 4
        else:
            habla = re.search(r"mid|longitud|largo|tamaño|talla", antes + despues, re.I) and not OTRA_COSA.search(antes + despues)
            mal = habla and not 0.66 < valor / medida[1] < 1.75
        if mal:
            return True
    return False


SENALA = re.compile(r"\b(?:en|de|a|por|con|entre|sobre|desde|hacia|bajo|tras|que|tod[oa]s)\s+(?:est[aeo]s?|es[ao]s?|dich[oa]s?|"
                    r"aquell[oa]s?)\s+(?:(?:dos|tres|cuatro|mism[oa]s|últim[oa]s?)\s+)?(?!a |hasta |y oeste)([a-záéíóúñü]+)", re.I)


@lru_cache(maxsize=1)
def clases():
    """Como se le puede decir a un ave: colibri, loro, garza..."""
    return ({re.split(r"[\s-]", a["nombre_es"].lower())[0] for a in aves() if a["nombre_es"]}
            | {"ave", "aves", "especie", "especies", "pájaro", "pájaros", "animal", "animales"})


def cojea(t):
    """Senala algo que se explicaba antes en el articulo y aqui no esta: "en medio de estas manchas"."""
    return any(m[1].lower() not in clases() and not re.search(rf"\b{m[1][:5]}", t[:m.start()], re.I) for m in SENALA.finditer(t))


def resumir(partes, medida=None, nombre=None, falso=None):
    """partes: [(texto, es la introduccion)]. Devuelve (la mejor frase o la mejor pareja de frases, puntaje)."""
    todas = {}
    for texto, es_intro in partes:
        for f in candidatas(texto, es_intro, falso):
            if not (medida and imposible(f, medida)) and not (falso and re.search(falso, f)):
                todas.setdefault(f, len(todas))

    def vale(x, menos, largo, orden):
        junta = 0.8 * (x.get("lugar", 0) > 2 and ("rasgo" in x or "tamano" in x))
        return sum(x.values()) + junta - menos - 0.004 * largo - 0.012 * orden
    puntos = [(f, rasgos(f, nombre), resta(f) + 0.8 * isinstance(f, Corte), k) for f, k in todas.items()]
    puntos = sorted(((f, x, m, k) for f, x, m, k in puntos if x and vale(x, m, len(f), 0) > -1),
                    key=lambda y: -vale(y[1], y[2], len(y[0]), 0))[:40]
    mejor, puntaje = "", 0.0
    for f, x, m, k in puntos:
        if cojea(f):
            continue
        v = vale(x, m, len(f), k)
        if v > puntaje:
            mejor, puntaje = f, v
        for f2, x2, m2, k2 in puntos:
            if k2 <= k or len(f) + 1 + len(f2) > MAXIMO or f2[:40] == f[:40]:
                continue
            v = vale({t: max(x.get(t, 0), x2.get(t, 0)) for t in {*x, *x2}}, m + m2 + 0.35, len(f) + len(f2), k + k2)
            if v > puntaje and not cojea(f"{f} {f2}"):
                mejor, puntaje = f"{f} {f2}", v
    return mejor, round(puntaje, 2)
# ---------- paso 6: juntar todo
GENERO = re.compile(r"\bes (?:un (?:género|orden)|una familia)\b(?!.{0,200}(?:monotípic|\b(?:sola|única) especie))", re.S)
FUENTE_LLM = "BirdNET+ (traducción de Wikipedia en inglés)"


def paginas(es):
    """{indice: articulo de Wikipedia en espanol que habla de esa especie}, revisado contra Wikidata o contra el nombre cientifico."""
    lista, de = aves(), avilist().por_nombre
    pide, items, nombres = defaultdict(list), defaultdict(set), defaultdict(set)
    for i, a in enumerate(lista):
        suyos = [a["nombre_cientifico"]] + [t for n, t in OTRO_TITULO.items() if n == a["nombre_cientifico"]]
        pide[i] += suyos
        nombres[i] |= set(suyos)
    for x in lineas(F / "wikidata.jsonl"):
        i = de[x["n"]]
        pide[i] += x.get("wiki", [])
        items[i] |= {x["q"]} - {""}
        nombres[i] |= set(x.get("taxon", []))
    for i, (x, _) in cruzar((x["n"], x["ebird"], x["en"], x) for x in lineas(F / "birdnet_es.jsonl")).items():
        items[i] |= {x["q"]} - {""}
        nombres[i] |= {x["n"], *x["alias"]}
        if x["wiki"].get("es"):
            pide[i].append(unquote(x["wiki"]["es"].split("/wiki/")[1]).replace("_", " "))
    hay = {x["pedido"]: x for x in lineas(F / "wikipedia_es.jsonl")
           if x["texto"] and not x["ambigua"] and not GENERO.search(x["texto"][:500])}
    sale, usadas = {}, set()
    for exacta in (True, False):
        for i in range(len(lista)):
            for x in (hay[t] for t in pide[i] if t in hay and i not in sale):
                habla_de = re.findall(r"\(\W*([A-Z][a-z]+ [a-z]{3,})", x["texto"][:900])[:1] + [x["titulo"]]
                if exacta:
                    vale = x["q"] in items[i] or nombres[i] & set(habla_de)
                else:                                       # el articulo sigue con el genero de antes: Oceanodroma por Hydrobates
                    llama = re.match(r"(?:El|La|Los|Las)?\s*(.+?)(?:,|\s+o\s|\s*\(|\s+es\s)", x["texto"].translate(INVISIBLES))
                    vale = x["id"] not in usadas and (
                        raiz_epiteto(lista[i]["nombre_cientifico"].split()[1]) in {raiz_epiteto(n.split()[1]) for n in habla_de if " " in n}
                        or llama and oido(llama[1]) == oido(es.get(i, ("",))[0]))
                if vale:
                    sale[i] = x
                    usadas.add(x["id"])
                    break
    return sale


def medidas():
    """{indice: (peso en gramos, largo en centimetros)}, de AVONET. El largo es un calculo: sale del peso, ala, cola, pico y tarso con un
    ajuste hecho sobre los 4.459 largos que traen los mismos articulos (error tipico, 9 %)."""
    sale = {}
    for n, x in json.loads((F / "avonet" / "medidas.json").read_text(encoding="utf-8")).items():
        i = avilist().buscar(n)[0]
        if i >= 0 and (n == aves()[i]["nombre_cientifico"] or i not in sale):
            g, ala, cola, pico, tarso = np.log(x)
            sale[i] = (x[0], float(np.exp(-0.239 + 0.118 * g + 0.054 * ala + 0.554 * cola + 0.154 * pico + 0.012 * tarso
                                          + 0.008 * g * g - 0.026 * cola * cola)))
    return sale


# frases de los articulos que no son ciertas para la especie de AviList, vistas al comparar los sitios con su distribucion: unas son
# errores y otras hablan de cuando dos especies eran una sola. La frase que diga eso no se usa
FALSO = {"Mionectes olivaceus": "este de América Central|este de Costa Rica", "Formicarius nigricapillus": "América Central|Costa Rica",
         "Leptotila plumbeiceps": "oeste de Panamá", "Polioptila paraensis": "Brasil", "Chrysothlypis chrysomelas": "endémico",
         "Atlapetes tricolor": "Alpes", "Anhima cornuta": "América Central", "Cathartes melambrotus": "América Central",
         "Trogon violaceus": "México", "Trogon rufus": "Honduras", "Trogon elegans": "Norteamérica|Estados Unidos",
         "Melanerpes chrysauchen": "Colombia", "Amazona oratrix": "Colombia|Venezuela", "Chlorophonia occipitalis": "Colombia",
         "Megascops guatemalae": "Colombia|Perú", "Glaucidium minutissimum": "México", "Deconychura longicauda": "Honduras",
         "Saltator coerulescens": "recientemente", "Gygis alba": "Oceanía|Australia", "Larus schistisagus": "Alaska",
         "Hemiphaga novaeseelandiae": "África", "Eudyptula minor": "Antártida", "Ciconia episcopus": "África",
         "Anhinga melanogaster": "África", "Ardea intermedia": "África", "Eclectus roratus": "Salomón|Australia",
         "Anthus novaeseelandiae": "Australia|Nueva Guinea", "Calandrella blanfordi": "Arabia", "Calandrella cinerea": "Arabia",
         "Eremalauda dunni": "Arabia", "Bubo africanus": "Arabia", "Oenanthe bottae": "Cuerno de África", "Cecropis daurica": "África",
         "Cinnyris jugularis": "Asia hasta Australia", "Iduna opaca": "Asia", "Turdus erythropleurus": "Tasmania",
         "Hypsipetes longirostris": "Filipinas", "Acrocephalus astrolabii": "Micronesia", "Strix butleri": "Egipto|Israel",
         "Aerodramus spodiopygius": "Australia", "Eudynamys scolopaceus": "Australia", "Ptilinopus iozonus": "Australia",
         "Phylloscopus maforensis": "Molucas|Melanesia", "Theristicus melanopis": "Colombia", "Antrostomus sericocaudatus": "Colombia",
         "Chaetura fumosa": "Colombia", "Forpus xanthopterygius": "Colombia", "Euphonia violacea": "Colombia",
         "Cypsiurus gracilis": "separación"}
DEL_MAR = set("Stercorariidae Laridae Alcidae Spheniscidae Diomedeidae Oceanitidae Hydrobatidae Procellariidae Fregatidae Sulidae "
              "Phaethontidae".split())
CONTINENTES = ("América del Norte", "América Central", "América del Sur", "África", "Europa", "Asia", "Oceanía")

# resumenes escogidos a mano entre las frases del articulo, casi todos de las aves que mas se ven en Colombia: ahi vale la pena que
# digan el color. Cada pedazo va de "inicio…final"; el + salta lo que hay en medio. Si el articulo ya no lo trae, escoge resumir()
ESCOGIDAS = (DATOS / "resumenes_a_mano.txt").read_text(encoding="utf-8")


def escogida(nombre, partes):
    """El resumen que dice ESCOGIDAS para esta especie, con las palabras del articulo. '' si no esta o ya no se encuentra."""
    pedazos = re.search(rf"^{nombre}: (.*(?:\n .*)*)", ESCOGIDAS, re.M)
    if not pedazos:
        return ""
    texto, sale = " ".join(limpiar(t) for t, _ in partes), []
    for p in re.sub(r"\s*\n\s*", " ", pedazos[1]).split(" | "):
        trozos = [re.search(re.escape(x).replace("…", ".*?"), texto, re.S) for x in p.split(" + ")]
        if not all(trozos):
            return ""
        sale.append(grande(" ".join(m[0] for m in trozos)) + ".")
    r = " ".join(sale)
    return r if len(r) <= MAXIMO else ""


MEJORA = 1.3           # cuanto mas tiene que decir la traduccion del articulo en ingles para cambiar por ella un articulo en espanol que dice poco


def resumenes(pagina, es):
    """{indice: (resumen, enlace, fuente)}. Wikipedia en espanol; si dice poco, la taxonomia BirdNET+, y si no hay nada, Wikidata."""
    de_quien, sale, nota, medida = {x["id"]: i for i, x in pagina.items()}, {}, {}, medidas()

    def del_ave(i, *mas):
        """Lo que necesita resumir() para no equivocarse con esta especie: sus medidas, sus nombres y lo que no es cierto."""
        negrilla = [b for x in mas for b in re.findall(r"'{3}(?:(?:El|La|Los|Las) )?([^'\n]{4,90})'{3}", x[:4000])]
        nombres = {n for b in [es.get(i, ("",))[0], *mas[:1], *negrilla] for n in re.split(r",\s*|\s+o\s+", b) if len(n) > 3}
        cualquiera = re.compile("|".join(map(re.escape, sorted(nombres, key=len, reverse=True))) or "$^", re.I)
        return medida.get(i), cualquiera, FALSO.get(aves()[i]["nombre_cientifico"])
    for x in lineas(F / "wikitexto_es.jsonl"):
        i = de_quien.pop(x["id"], None)
        if i is not None:
            partes = [(pagina[i]["texto"], True)] + [(t, False) for h, t in secciones(x["texto"])[1:] if SECCIONES.match(h)]
            r = escogida(aves()[i]["nombre_cientifico"], partes)
            r, nota[i] = (r, 99) if r else resumir(partes, *del_ave(i, x["titulo"], x["texto"]))
            if r:
                sale[i] = (r, pagina[i]["url"], "Wikipedia en español")
    for i, (x, _) in cruzar((x["n"], x["ebird"], x["en"], x) for x in lineas(F / "birdnet_es.jsonl")).items():
        if nota.get(i, 0) < 99 and x["fuente"] == "llm" and x["wiki"].get("en"):
            mia, suyo = escogida(aves()[i]["nombre_cientifico"], [(x["des"], True)]), del_ave(i)
            r, puntos = (mia, 99) if mia else resumir([(x["des"], True)], *suyo)
            de_color = [bool(COLORES.search(suyo[1].sub("", t))) for t in (r, sale.get(i, ("",))[0])]
            if r and (i not in sale or mia or puntos > nota[i] + MEJORA and de_color == [True, False]):
                sale[i] = (r, x["wiki"]["en"], FUENTE_LLM)
    q = {x["n"]: x["q"] for x in lineas(F / "wikidata.jsonl") if x["q"]}
    for x in lineas(F / "wikidata_sitios.jsonl"):           # aqui no hay frase que recortar: solo el nombre del sitio
        i = avilist().por_nombre[x["n"]]
        if i not in sale and x["n"] in q and aves()[i]["familia"] not in DEL_MAR:
            suelo = [s for s in x["endemica"] if not re.match(r"(?:Parque|Reserva|Monte|Distrito)", s)]
            amplio = [c for c in CONTINENTES if c in x["vive"]]
            r = ""
            if len(suelo) == 1:
                r = f"Es endémica de {re.sub('^(?=Isla)', 'la ', suelo[0]).replace('la Islas', 'las islas')}."
            elif 0 < len(amplio) < 3:
                r = f"Vive en {' y '.join(amplio)}."
            if r:
                sale[i] = (r, f"https://www.wikidata.org/wiki/{q[x['n']]}", "Wikidata")
    return sale


def armar():
    """Escribe mundo/datos/fichas.csv, una fila por especie y en el orden de la lista maestra."""
    es, orto = nombres_es()
    pagina = paginas(es)
    co, _ = nombres_co(es, orto, {i: (x["titulo"], x["texto"]) for i, x in pagina.items()})
    resumen = resumenes(pagina, es)
    visto = {x["url"]: x["estado"] for x in lineas(F / "enlaces.jsonl")}
    canto = {x["i"]: elegir(x, visto)[:2] for x in lineas(F / "cantos.jsonl")}
    filas = []
    for i, a in enumerate(aves()):
        nombre, r, (y, url) = es.get(i, ("", "")), resumen.get(i, ("", "", "")), canto.get(i, (None, ""))
        de_aca = co.get(i, ("", ""))
        filas.append({
            "indice": i, "nombre_cientifico": a["nombre_cientifico"], "nombre_es": nombre[0], "fuente_nombre": nombre[1],
            "nombre_co": de_aca[0], "fuente_co": de_aca[1], "resumen_es": r[0], "resumen_url": r[1], "fuente_resumen": r[2],
            "canto_url": url, "canto_pagina": f"https://xeno-canto.org/{y['xc_id']}" if y else "", "canto_autor": y["autor"] if y else "",
            "canto_licencia": y["licencia"] if y else "", "canto_tipo": y["tipo"] if y else ""})
    escribir(DATOS / "fichas.csv", filas, CAMPOS)
    vivas = {i for i, a in enumerate(aves()) if a["extinta"] in ("", "0")}
    print(f"{len(filas)} especies, {len(vivas)} vivas")
    for c in CAMPOS[2:]:
        print(f"  {c:16s} {sum(bool(f[c]) for f in filas):6d}  vivas {sum(bool(filas[i][c]) for i in vivas):6d}")


def main():
    pasos = {"bajar": bajar, "cantos": cantos, "enlaces": enlaces, "armar": armar}
    ap = argparse.ArgumentParser()
    ap.add_argument("paso", choices=list(pasos))
    pasos[ap.parse_args().paso]()


if __name__ == "__main__":
    main()
