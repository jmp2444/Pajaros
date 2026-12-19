"""Escribe CREDITOS.md con el autor y la licencia de cada audio y cada foto que usa el proyecto.

Uso: python src/creditos.py
"""
import csv
from collections import Counter, defaultdict

from datos import DATOS, RAIZ


def leer(ruta):
    if not ruta.exists():
        return []
    with open(ruta, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def corta(licencia):
    t = licencia.lower().split("/licenses/")[-1].split("/publicdomain/")[-1].strip("/")
    if t.startswith("zero") or t == "cc0":
        return "CC0"
    t = t.removeprefix("cc-").replace("/", " ")
    return "CC " + t.upper()


def tabla(filas):
    autores = defaultdict(list)
    for x in filas:
        autores[x["autor"].replace("|", "/")].append(corta(x["licencia"]))
    sal = ["| Autor | Audios | Licencias |", "|---|---|---|"]
    for a, l in sorted(autores.items(), key=lambda x: (-len(x[1]), x[0].lower())):
        sal.append(f"| {a} | {len(l)} | {', '.join(sorted(set(l)))} |")
    return sal


def main():
    xc, calle, otras = leer(DATOS / "manifiesto.csv"), leer(DATOS / "calle.csv"), leer(DATOS / "calle_desconocidas.csv")
    inat = calle + otras
    nd = sum("nd" in x["licencia"].lower() for x in xc)
    cuenta = Counter(corta(x["licencia"]) for x in xc)
    s = ["# Créditos", "",
         f"Este proyecto existe gracias a **{len({x['autor'] for x in xc})} personas** que grabaron aves y compartieron "
         "sus audios en Xeno-canto, y a quienes los compartieron en iNaturalist.", "",
         "Uso académico y no comercial. Los audios no están en este repositorio: aquí quedan su enlace, autor y licencia.", "",
         "| Qué | Fuente | Cuántos | Detalle de cada uno |", "|---|---|---|---|",
         f"| Cantos para entrenar, validar y examinar | [Xeno-canto](https://xeno-canto.org), por [GBIF](https://www.gbif.org/dataset/b1047888-ae52-4179-9dd5-5448ea342a24) | {len(xc)} | `data/manifiesto.csv` |",
         f"| Prueba de la calle | [iNaturalist](https://www.inaturalist.org) | {len(inat)} | `data/calle.csv` y `data/calle_desconocidas.csv` |",
         "| Ruido de fondo | [ESC-50](https://github.com/karolpiczak/ESC-50), K. J. Piczak, CC BY-NC | 600 | `data/trozos.csv` |",
         "| Fotos de la app | iNaturalist | 23 | `app/fotos/fotos.csv` |",
         "| Red de partida | EfficientNet con pesos de ImageNet, librería [timm](https://github.com/huggingface/pytorch-image-models) | | |", "",
         "## Licencias de los cantos", "",
         ", ".join(f"{k}: {v}" for k, v in cuenta.most_common()) + ".", "",
         f"{nd} audios tienen licencia sin obras derivadas (ND). Se usaron para aprender y no se redistribuyen.", "",
         "## Autores en Xeno-canto", "", *tabla(xc), "", "## Autores en iNaturalist", "", *tabla(inat)]
    (RAIZ / "CREDITOS.md").write_text("\n".join(s) + "\n", encoding="utf-8")
    print(f"CREDITOS.md: {len(xc)} cantos, {len(inat)} de la calle")


if __name__ == "__main__":
    main()
