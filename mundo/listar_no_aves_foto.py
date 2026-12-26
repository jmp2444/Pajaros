"""Fotos que NO son de aves, para que el modelo sepa decirlo: animales, plantas y hongos de iNaturalist, y
escenas de todos los dias (personas, perros, carros, comida) de COCO.

Reparto igual al de las aves: por persona en iNaturalist y por numero de foto en COCO (80 % entrena, 8 %
ajuste, 12 % examen). Las de ajuste y examen de iNaturalist se tomaron desde el 1 de marzo de 2026.

  python mundo/listar_no_aves_foto.py       -> mundo/datos/fotos_no_aves.csv.gz (misma forma que fotos_mundo)
Antes, para COCO: http://images.cocodataset.org/zips/val2017.zip y annotations_trainval2017.zip en
modelos_base/coco/. Las fotos de COCO son de Flickr, con licencias Creative Commons que vienen en sus anotaciones.
"""
import csv
import gzip
import io
import json
import time
import zipfile
from collections import Counter

import numpy as np

from comun import BASE, DATOS, RAIZ
from listar_sonido import pedir

GRUPOS = ["Mammalia", "Insecta", "Plantae", "Reptilia", "Amphibia", "Fungi", "Arachnida", "Actinopterygii", "Mollusca"]
COCO = BASE / "coco"


def parte_de(persona):
    """La misma cuenta que listar_fotos.py: una persona que sube aves y perros cae en la misma parte."""
    h = int((np.uint64(persona) * np.uint64(0x9E3779B97F4A7C15) >> np.uint64(32)) % np.uint64(100))
    return "entrena" if h < 80 else "ajuste" if h < 88 else "examen"


def de_inat():
    filas = []
    for grupo in GRUPOS:
        for d1, d2, paginas in (("2024-01-01", "2026-02-28", 2), ("2026-03-01", "2026-12-20", 5)):
            for pagina in range(1, paginas + 1):
                d = pedir("https://api.inaturalist.org/v2/observations", {
                    "iconic_taxa": grupo, "photos": "true", "quality_grade": "research", "d1": d1, "d2": d2,
                    "photo_license": "cc0,cc-by,cc-by-nc,cc-by-sa,cc-by-nc-sa", "per_page": 200, "page": pagina,
                    "order_by": "random", "fields": "(id:!t,observed_on:!t,taxon:(name:!t),user:(id:!t,login:!t),"
                                                    "photos:(id:!t,url:!t,license_code:!t))"})
                for o in d["results"]:
                    f = next((p for p in o.get("photos", []) if p.get("license_code") and "open-data" in (p.get("url") or "")), None)
                    if f:
                        filas.append({"parte": parte_de(o["user"]["id"]), "especie": o["taxon"]["name"], "foto": f["id"],
                                      "ext": f["url"].rsplit(".", 1)[-1].split("?")[0], "persona": o["user"]["id"],
                                      "autor": o["user"]["login"], "licencia": f["license_code"], "lat": "", "lon": "",
                                      "fecha": o.get("observed_on", ""), "grupo": grupo})
                time.sleep(0.8)
        print(grupo, len(filas), flush=True)
    return [x for x in {x["foto"]: x for x in filas}.values() if x["parte"] == "entrena" or x["fecha"] >= "2026-03-01"]


def de_coco():
    """Las fotos de validacion de COCO sin ningun ave anotada. Se copian a data/mundo_fotos con numero negativo."""
    if not (COCO / "val2017.zip").exists():
        print("sin COCO: falta modelos_base/coco/val2017.zip")
        return []
    with zipfile.ZipFile(COCO / "annotations_trainval2017.zip") as z:
        a = json.load(io.TextIOWrapper(z.open("annotations/instances_val2017.json"), encoding="utf-8"))
    ave = next(c["id"] for c in a["categories"] if c["name"] == "bird")
    con_ave = {x["image_id"] for x in a["annotations"] if x["category_id"] == ave}
    lic = {x["id"]: x["name"] for x in a["licenses"]}
    cat, principal = {c["id"]: c["name"] for c in a["categories"]}, {}
    for x in a["annotations"]:
        if x["area"] > principal.get(x["image_id"], (0,))[0]:
            principal[x["image_id"]] = (x["area"], cat[x["category_id"]])
    filas, azar = [], np.random.default_rng(42)
    with zipfile.ZipFile(COCO / "val2017.zip") as z:
        for i in a["images"]:
            if i["id"] in con_ave:
                continue
            n = -i["id"]
            destino = RAIZ / "data" / "mundo_fotos" / str(n)[-2:] / f"{n}.jpg"
            if not destino.exists():
                destino.parent.mkdir(parents=True, exist_ok=True)
                destino.write_bytes(z.read(f"val2017/{i['file_name']}"))
            h = azar.random()
            filas.append({"parte": "entrena" if h < 0.8 else "ajuste" if h < 0.88 else "examen", "especie": principal.get(i["id"], (0, "escena"))[1],
                          "foto": n, "ext": "jpg", "persona": n, "autor": i.get("flickr_url", ""), "licencia": lic[i["license"]],
                          "lat": "", "lon": "", "fecha": i["date_captured"][:10], "grupo": "COCO"})
    return filas


if __name__ == "__main__":
    filas = de_inat() + de_coco()
    np.random.default_rng(42).shuffle(filas)
    with gzip.open(DATOS / "fotos_no_aves.csv.gz", "wt", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    print("LISTO", len(filas), dict(Counter(x["parte"] for x in filas)), dict(Counter(x["grupo"] for x in filas)))
