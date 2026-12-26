"""Escribe mundo/CREDITOS.md: de quien son las grabaciones, las fotos y los modelos con que se hizo esto.

Cuenta lo que de verdad se uso: lo que dice oido.npz y ojo*.npz que entreno, y lo que hay en los examenes. El autor, la licencia
y el numero de cada archivo estan uno por uno en las listas de mundo/datos/. fotos_extra.csv.gz pesa 23 MB y no va en git: de ahi se
dejan en fotos_extra_usadas.csv.gz las fotos con que de verdad se entreno.

Uso: python mundo/creditos.py
"""
import csv
import gzip
from collections import Counter, defaultdict

import numpy as np

from comun import CALCULOS, DATOS, RAIZ, leer
from decidir import CABEZAS_FOTO
from entrenar_oido import ENTRENA, IMITA, las_que_validan, para_entrenar
from fotos import leer_lista

MODELOS = """
| Modelo | De quién | Licencia | Para qué |
|---|---|---|---|
| [BirdNET+ V3.0.1](https://birdnet.cornell.edu) | Laboratorio de Ornitología de Cornell y Universidad Tecnológica de Chemnitz | Apache 2.0 | canto |
| BirdNET Geomodel | los mismos | Apache 2.0 | lugar |
| [Perch 2](https://www.kaggle.com/models/google/bird-vocalization-classifier) | Google | Apache 2.0 | canto |
| [Bio-DINO M/14](https://huggingface.co/birder-project/rope_deit3_m14_dino-v2-dist-bio) | proyecto Birder | Apache 2.0 | fotos, en la página y en el computador |
| [BioCLIP 2.5 H/14](https://huggingface.co/imageomics/bioclip-2.5-vith14) | Instituto Imageomics | MIT | fotos en el computador; lo que sabe de los nombres, también en la página |

Ninguno de ellos respalda ni revisó este trabajo.
"""
OTROS = """
| Qué | Fuente | Licencia |
|---|---|---|
| Lista de especies | [AviList 2025](https://www.avilist.org) | CC BY 4.0 |
| Nombres en español | SEO/BirdLife, por la taxonomía de BirdNET+; [lista del IOC 15.2](https://www.worldbirdnames.org) (Gill, Donsker y Rasmussen); Wikipedia; iNaturalist | la de cada una; IOC, CC BY 3.0 |
| Nombres que se usan en Colombia | Lista de la Asociación Colombiana de Ornitología, 2022 ([10.15472/qhsz0p](https://doi.org/10.15472/qhsz0p)), y listas de fauna del [SiB Colombia](https://biodiversidad.co) | CC BY 4.0 y las de cada lista |
| Resúmenes | Wikipedia en español, recortada; traducciones de BirdNET+ Taxonomy v0.5; Wikidata | CC BY-SA 4.0; Wikidata, CC0 |
| Medidas para revisar los resúmenes | AVONET ([10.1111/ele.13898](https://doi.org/10.1111/ele.13898)) | CC BY 4.0 |
| Dónde vive cada ave | [Catálogo abierto de iNaturalist](https://github.com/inaturalist/inaturalist-open-data) | la de cada observación |
| Ruidos para aprender a callarse | [ESC-50](https://github.com/karolpiczak/ESC-50), Karol J. Piczak | CC BY-NC 3.0 |
| Fotos sin aves y cajas de aves | [COCO 2017](https://cocodataset.org) | anotaciones CC BY 4.0; fotos de Flickr con licencia Creative Commons |
| Borde de Colombia | [Natural Earth](https://www.naturalearthdata.com) | dominio público |
"""


def mil(n):
    return f"{n:,}".replace(",", ".")


def cuenta(nombre, filas):
    return f"| {nombre} | {mil(len(filas))} | {mil(len({x['especie'] for x in filas}))} | {mil(len({x['autor'] for x in filas}))} |"


def licencia(texto):
    """"http://creativecommons.org/licenses/by-nc/4.0/" y "cc-by-nc" quedan "CC BY-NC"."""
    t = texto.lower().replace("creativecommons.org/publicdomain/zero", "cc0").replace("creativecommons.org/licenses/", "cc-")
    for clave, nombre in (("cc0", "CC0"), ("by-nc-sa", "CC BY-NC-SA"), ("by-nc-nd", "CC BY-NC-ND"), ("by-nc", "CC BY-NC"), ("by-sa", "CC BY-SA"),
                          ("by-nd", "CC BY-ND"), ("by", "CC BY"), ("pd", "dominio público")):
        if clave in t.replace(" ", "-"):
            return nombre
    return "sin anotar"


def reparto(filas):
    return ", ".join(f"{k}: {mil(n)}" for k, n in Counter(licencia(x["licencia"]) for x in filas).most_common())


def main():
    with np.load(CALCULOS / "oido.npz") as z:
        ids = set(z["entreno"].astype(str).tolist())
    canto = list({x["id"]: x for t, _, _ in ENTRENA for x in leer(DATOS / f"{t}.csv") if x["id"] in ids}.values())
    viejas = [x for t, p, _ in IMITA if (t, p) not in [q[:2] for q in ENTRENA] for x in leer(DATOS / f"{t}.csv") if x["parte"] == p and para_entrenar(x)]
    examen = list({x["id"]: x for t in ("prueba_sonido", "comunes_sonido") for x in leer(DATOS / f"{t}.csv") if x["parte"] == "examen"}.values())
    ids = set()
    for ruta in CABEZAS_FOTO.values():
        if ruta.exists():
            with np.load(ruta) as z:
                ids |= set(z["entreno"].tolist())
    listas, extra, *otras = leer_lista(), *([x for x in leer_lista(DATOS / f"fotos_{q}.csv.gz") if int(x["foto"]) in ids] for q in ("extra", "unicas", "commons"))
    with gzip.open(DATOS / "fotos_extra_usadas.csv.gz", "wt", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(extra[0]))
        w.writeheader()
        w.writerows(extra)
    foto = [x for x in listas if int(x["foto"]) in ids] + extra + sum(otras, [])
    foto_examen = [x for x in listas if x["parte"] == "examen"] + leer_lista(DATOS / "fotos_raras.csv.gz")
    gente = defaultdict(Counter)
    for tipo, filas in (("canto", canto + viejas + examen + las_que_validan()), ("foto", foto + foto_examen)):
        for x in filas:
            gente[tipo][x["autor"].strip() or "sin nombre"] += 1
    texto = [f"""# Créditos del modelo mundial

Esto existe por {mil(len(gente['canto']))} personas que grabaron aves y {mil(len(gente['foto']))} que les tomaron fotos, y las compartieron con una licencia
abierta en [Xeno-canto](https://xeno-canto.org), en [iNaturalist](https://www.inaturalist.org) y en [Wikimedia Commons](https://commons.wikimedia.org). Gracias.

El autor, la licencia y el enlace de cada archivo están uno por uno en `mundo/datos/` (`*_sonido.csv` y `fotos_*.csv.gz`). Los
archivos no se redistribuyen. Uso académico y no comercial.

## Grabaciones y fotos

| Para qué | Cuántas | Especies | Personas |
|---|---|---|---|""",
             cuenta("Cantos para entrenar", canto), cuenta("Cantos para aprender lo que ya sabe Perch 2", viejas), cuenta("Cantos para escoger y calibrar", las_que_validan()), cuenta("Cantos del examen", examen),
             cuenta("Fotos para entrenar", foto), cuenta("Fotos para escoger y calibrar", [x for x in listas if x["parte"] == "ajuste"]),
             cuenta("Fotos del examen", foto_examen), "",
             f"Licencias de los cantos para entrenar: {reparto(canto + viejas)}.", "", f"Licencias de las fotos para entrenar: {reparto(foto)}.", "",
             "Ninguna de las que entrenan prohíbe obras derivadas.", "", "## Modelos de partida", MODELOS, "## Otros datos", OTROS]
    for tipo, titulo in (("canto", "Quienes más grabaron"), ("foto", "Quienes más fotografiaron")):
        texto += [f"## {titulo}", "", "Los 40 primeros. Los demás están en las listas.", "", ", ".join(f"{n} ({k})" for n, k in gente[tipo].most_common(40)) + ".", ""]
    (RAIZ / "mundo" / "CREDITOS.md").write_text("\n".join(texto), encoding="utf-8", newline="\n")
    print(f"{len(canto)} cantos y {len(foto)} fotos para entrenar; {len(gente['canto'])} y {len(gente['foto'])} personas")


if __name__ == "__main__":
    main()
