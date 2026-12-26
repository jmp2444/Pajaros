"""Lista maestra de las aves del mundo y como se llama cada una en los modelos base.

La lista es AviList 2025 (11.131 especies, CC BY 4.0). Cada modelo base usa su propia taxonomia,
asi que cada etiqueta se busca en AviList en este orden, y se anota con que regla se encontro:
  nombre      el nombre cientifico es el mismo
  codigo      mismo codigo de eBird
  epiteto     cambio de genero: mismo epiteto y mismo nombre en ingles
  ingles      mismo nombre en ingles y misma familia
  subespecie  AviList la trata como subespecie de otra (se le asigna esa otra)
  epiteto     epiteto unico en la familia, si el nombre en ingles no lo contradice
  gbif        sinonimo segun el catalogo de GBIF

Entradas (no van a git): modelos_base/ y el archivo avilist_2025.rda del paquete avilistr de CRAN.
Deja en mundo/datos/:
  especies_mundo.csv   una fila por especie de AviList, con nombre en espanol y si cada modelo la conoce
  etiquetas_<modelo>.csv   una fila por salida del modelo: a que especie de AviList corresponde

Uso: python mundo/lista_maestra.py --avilist ruta/avilist_2025.rda
"""
import argparse
import csv
import json
import re
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import openpyxl
import pyreadr
import requests

RAIZ = Path(__file__).resolve().parent.parent
BASE = RAIZ / "modelos_base"
DATOS = RAIZ / "mundo" / "datos"
CABECERA = {"User-Agent": "bird-song-student-project/0.2"}
EXTINTA = {"Extinct", "(extinct)", "Extinct in the Wild"}
# nombres que ya usa el proyecto en Bogota: mandan sobre los de las fuentes
PROPIOS = {
    "Turdus fuscater": "mirla patinaranja", "Zonotrichia capensis": "copetón", "Zenaida auriculata": "torcaza",
    "Colibri coruscans": "colibrí chillón", "Columba livia": "paloma", "Tyrannus melancholicus": "sirirí",
    "Molothrus bonariensis": "chamón", "Orochelidon murina": "golondrina", "Spinus psaltria": "jilguero aliblanco",
    "Diglossa humeralis": "picaflor negro", "Diglossa sittoides": "picaflor canela", "Mimus gilvus": "sinsonte",
    "Pyrocephalus rubinus": "petirrojo", "Vanellus chilensis": "alcaraván", "Thraupis episcopus": "azulejo",
    "Synallaxis subpudica": "chamicero", "Elaenia frantzii": "elaenia montañera", "Piranga rubra": "piranga abejera",
    "Spinus spinescens": "chisga andina", "Icterus chrysater": "toche", "Rallus semiplumbeus": "tingua bogotana",
    "Cistothorus apolinari": "cucarachero de pantano",
}


def leer(ruta, **k):
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, **k))


def escribir(ruta, filas):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)


def texto(v):
    return v if isinstance(v, str) else ""


def raiz_epiteto(e):
    """Epiteto sin la terminacion de genero: cinerea, cinereus y cinereum quedan iguales."""
    return re.sub(r"(us|a|um|is|e|er|ra|rum|os|on)$", "", e)


def plano(s):
    return re.sub(r"[^a-z]", "", (s or "").lower().replace("grey", "gray"))


class AviList:
    def __init__(self, ruta):
        t = pyreadr.read_r(str(ruta))["avilist_2025"]
        self.especies = []
        self.sub = defaultdict(set)          # (genero, subespecie) -> especies que la contienen
        self.sub_epiteto = defaultdict(set)  # subespecie -> especies, para cambios de genero
        for f in t.to_dict("records"):
            if f["Taxon_rank"] == "species":
                self.especies.append(f)
            elif f["Taxon_rank"] == "subspecies":
                g, e, s = f["Scientific_name"].split()[:3]
                if s != e:
                    self.sub[g, s].add(f"{g} {e}")
                    self.sub_epiteto[s].add(f"{g} {e}")
        self.por_nombre = {f["Scientific_name"]: i for i, f in enumerate(self.especies)}
        self.por_codigo = {f["Species_code_Cornell_Lab"]: i for i, f in enumerate(self.especies)
                           if texto(f["Species_code_Cornell_Lab"])}
        self.por_epiteto = defaultdict(list)
        self.por_ingles = {}
        for i, f in enumerate(self.especies):
            self.por_epiteto[raiz_epiteto(f["Scientific_name"].split()[1])].append(i)
            for c in ("English_name_AviList", "English_name_Clements_v2024", "English_name_BirdLife_v9"):
                if texto(f[c]):
                    self.por_ingles.setdefault(plano(f[c]), i)
        self.familia_de = {f["Scientific_name"].split()[0]: texto(f["Family"]) for f in self.especies}

    def buscar(self, nombre, codigo="", ingles=""):
        """(indice en AviList, regla) o (-1, "")."""
        if nombre in self.por_nombre:
            return self.por_nombre[nombre], "nombre"
        if codigo in self.por_codigo:
            return self.por_codigo[codigo], "codigo"
        partes = nombre.split()
        if len(partes) < 2:
            return -1, ""
        genero, epiteto = partes[0], partes[1]
        candidatos = self.por_epiteto.get(raiz_epiteto(epiteto), [])
        familia = self.familia_de.get(genero)
        por_ingles = self.por_ingles.get(plano(ingles), -1) if ingles else -1
        if por_ingles in candidatos:
            return por_ingles, "epiteto"
        if por_ingles >= 0 and familia in (None, texto(self.especies[por_ingles]["Family"])):
            return por_ingles, "ingles"
        madres = self.sub.get((genero, epiteto), set())
        if len(madres) == 1:
            return self.por_nombre[next(iter(madres))], "subespecie"
        # solo el epiteto: tiene que ser unico en la familia y no contradecir el nombre en ingles
        misma = [i for i in candidatos if familia and texto(self.especies[i]["Family"]) == familia]
        if len(misma) == 1 and (not ingles or plano(ingles.split()[-1]) ==
                                plano(texto(self.especies[misma[0]]["English_name_AviList"]).split()[-1])):
            return misma[0], "epiteto"
        return -1, ""


def sinonimo_gbif(nombre):
    """Nombre aceptado en GBIF si es un ave, o ""."""
    for intento in range(4):
        try:
            r = requests.get("https://api.gbif.org/v1/species/match", headers=CABECERA, timeout=40,
                             params={"name": nombre, "class": "Aves", "strict": "true"})
            r.raise_for_status()
            d = r.json()
            return d.get("species", "") if d.get("class") == "Aves" and d.get("rank") in ("SPECIES", "SUBSPECIES") else ""
        except requests.RequestException:
            time.sleep(2 * (intento + 1))
    return ""


def etiquetas(avi, modelo, filas, dudosas=()):
    """filas: (salida, nombre, codigo, ingles, es_ave). es_ave puede ser None si el modelo no lo dice.

    dudosas: generos en los que vale la pena preguntarle a GBIF por un sinonimo."""
    salida, por_gbif = [], []
    for k, nombre, codigo, ingles, ave in filas:
        i, regla = avi.buscar(nombre, codigo, ingles) if ave is not False else (-1, "")
        salida.append({"salida": k, "etiqueta": nombre, "ave": "" if ave is None else int(ave),
                       "avilist": i, "regla": regla})
        if i < 0 and ave is not False and nombre.split()[0] in dudosas:
            por_gbif.append(len(salida) - 1)
    with ThreadPoolExecutor(8) as ex:
        nombres = list(ex.map(lambda j: sinonimo_gbif(salida[j]["etiqueta"]), por_gbif))
    for j, n in zip(por_gbif, nombres):
        i, _ = avi.buscar(n) if n else (-1, "")
        if i >= 0:
            salida[j] |= {"avilist": i, "regla": "gbif"}
    for f in salida:
        if f["avilist"] >= 0:
            f["ave"] = 1
        f["especie"] = avi.especies[f["avilist"]]["Scientific_name"] if f["avilist"] >= 0 else ""
    escribir(DATOS / f"etiquetas_{modelo}.csv", salida)
    aves = [f for f in salida if f["ave"] == 1]
    print(f"{modelo:<14} salidas {len(salida):>6}  aves {len(aves):>6}  especies de AviList "
          f"{len({f['avilist'] for f in salida} - {-1}):>6}  reglas {dict(Counter(f['regla'] for f in aves))}", flush=True)
    faltan = [f["etiqueta"] for f in aves if f["avilist"] < 0]
    if faltan:
        print(f"           sin pareja {len(faltan)}: {', '.join(faltan[:12])}")
    return salida


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--avilist", type=Path, required=True)
    args = ap.parse_args()
    avi = AviList(args.avilist)
    generos = {n.split()[0] for n in avi.por_nombre}

    bn = leer(BASE / "zenodo" / "labels.csv")
    tablas = {"birdnet": etiquetas(avi, "birdnet", [
        (int(x["ix"]), x["scientific_name"], x["ebird_code"], x["common_name_en"], x["taxon_group"] == "Aves")
        for x in bn], generos)}
    # version liviana para el navegador (68 MB), con su propio modelo de lugar
    movil = leer(BASE / "zenodo" / "x_bnl" / "BirdNET+_V3.0_Global_10K_BNL" / "BirdNET+_V3.0_Global_10K_Labels.csv")
    tablas["birdnet_movil"] = etiquetas(avi, "birdnet_movil", [
        (int(x["ix"]), x["scientific_name"], x["ebird_code"], x["common_name_en"], x["taxon_group"] == "Aves")
        for x in movil], generos)
    # el modelo fuente de BirdNET trae todas las clases, tambien las aves con muy pocos audios que no
    # entraron a la version publicada. Su tabla ya dice como se llama cada una en AviList
    hoja = openpyxl.load_workbook(BASE / "zenodo" / "x_source_checkpoint" / "BiophonyNET_26.10.1_Labels.xlsx",
                                  read_only=True).worksheets[0].iter_rows(values_only=True)
    col = {c: i for i, c in enumerate(next(hoja))}
    def de(f, c):
        return f[col[c]] or ""
    fuente = [(f, next((de(f, c) for c in ("sciName (AviList)", "sciName (Clements/eBird/ML)", "sciName (GBIF)",
                                           "sciName (IOC)") if de(f, c)), "")) for f in hoja]
    # la columna de clase viene vacia o errada en 80 aves (Astur cooperii sale como planta): manda tambien el genero
    tablas["birdnet_fuente"] = etiquetas(avi, "birdnet_fuente", [
        (de(f, "ix") or 0, n or f"clase {i}", de(f, "code (Clements/eBird/ML)"), de(f, "comNameEn (Clements/eBird/ML)"),
         de(f, "class (GBIF)") == "Aves" or n.split(" ")[0] in generos or de(f, "code (Clements/eBird/ML)") in avi.por_codigo)
        for i, (f, n) in enumerate(fuente)], generos)
    inat = leer(DATOS / "inat_taxones.csv")
    tablas["inat"] = etiquetas(avi, "inat", [
        (int(x["inat_id"]), x["nombre_cientifico"], "", x["nombre_en"], True) for x in inat])
    ingles = {x["nombre_cientifico"]: x["nombre_en"] for x in inat}
    # el diccionario de Perch viene numerado desde 1 y en el mismo orden de sus salidas
    perch = json.loads((BASE / "perch" / "class_names.json").read_text(encoding="utf-8"))
    viejos = generos | {n.split()[0] for n in ingles}
    tablas["perch"] = etiquetas(avi, "perch", [
        (k - 1, n, "", ingles.get(n, ""), True if n in ingles else None) for n, k in perch.items()], viejos)
    geo_tax = {x["species_code"]: x for x in leer(BASE / "geo" / "taxonomy.csv")}
    with open(BASE / "geo" / "labels_upstream.txt", encoding="utf-8") as f:
        geo = [linea.rstrip("\n").split("\t") for linea in f]
    tablas["geo"] = etiquetas(avi, "geo", [
        (k, n, c, en, geo_tax[c]["class_name"] == "aves" if c in geo_tax else None)
        for k, (c, n, en) in enumerate(geo)], generos)

    conoce = {m: {f["avilist"] for f in t} for m, t in tablas.items()}
    nombre_inat = {}
    for f, x in zip(tablas["inat"], inat):
        if f["avilist"] >= 0 and (f["avilist"] not in nombre_inat or f["regla"] == "nombre"):
            nombre_inat[f["avilist"]] = x
    es_geo, es_bn = {}, {}
    for f, (c, _, _) in zip(tablas["geo"], geo):
        if f["avilist"] >= 0 and c in geo_tax:
            es_geo.setdefault(f["avilist"], geo_tax[c])
    for f, x in zip(tablas["birdnet"], bn):
        if f["avilist"] >= 0:
            es_bn.setdefault(f["avilist"], x)

    filas = []
    for i, e in enumerate(avi.especies):
        n, x = e["Scientific_name"], nombre_inat.get(i, {})
        en = texto(e["English_name_AviList"])
        opciones = [PROPIOS.get(n, ""), x.get("nombre_co", ""), x.get("nombre_es", ""),
                    es_geo.get(i, {}).get("common_name_es_EC", ""), es_geo.get(i, {}).get("common_name_es", ""),
                    es_bn.get(i, {}).get("common_name_es", "")]
        # las fuentes repiten el nombre en ingles o el cientifico cuando no tienen uno en espanol
        es = next((o for o in opciones if o and plano(o) not in (plano(en), plano(n), plano(x.get("nombre_en", "")))), "")
        filas.append({
            "indice": i, "nombre_cientifico": n, "nombre_es": es, "nombre_en": en,
            "orden": texto(e["Order"]), "familia": texto(e["Family"]), "familia_en": texto(e["Family_English_name"]),
            "uicn": texto(e["IUCN_Red_List_Category"]), "extinta": int(texto(e["Extinct_or_possibly_extinct"]) in EXTINTA),
            "codigo_ebird": texto(e["Species_code_Cornell_Lab"]), "inat_id": x.get("inat_id", ""),
            **{f"en_{m}": int(i in c) for m, c in conoce.items()}})
    escribir(DATOS / "especies_mundo.csv", filas)
    vivas = [f for f in filas if not f["extinta"]]
    print(f"\nAviList: {len(filas)} especies, {len(vivas)} vivas. Con nombre en espanol: "
          f"{sum(bool(f['nombre_es']) for f in vivas)}")
    for m in conoce:
        print(f"  {m:<14} conoce {sum(f[f'en_{m}'] for f in vivas):>6} vivas ({sum(f[f'en_{m}'] for f in vivas) / len(vivas):.1%})")
    alguno = sum(f["en_birdnet_fuente"] or f["en_perch"] for f in vivas)
    print(f"  sonido (birdnet completo o perch) {alguno} vivas ({alguno / len(vivas):.1%})")


if __name__ == "__main__":
    main()
