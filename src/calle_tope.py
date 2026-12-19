"""La calle con tope de audios por autor: que una sola persona no decida la cifra.

En data/calle.csv una persona aporta casi la mitad de los audios. Este script:
1. Arma data/calle_tope5.csv: maximo 5 audios por autor y por ave, sorteados con semilla fija.
2. Si se le pasan predicciones (las de src/evaluar.py o las de src/comparar_birdnet.py), recalcula
   sobre esa lista top-1, top-3 y F1 macro, con DOS intervalos del 95 %: sorteando grabaciones
   (como evaluar.py) y sorteando autores (mas honesto cuando hay autores con muchos audios).
   No vuelve a correr ningun modelo: solo filtra las predicciones que ya existen.

  python src/calle_tope.py                                   solo arma la lista
  python src/calle_tope.py --predicciones runs/evaluacion/calle/R1-ajuste-ruido/predicciones.csv
  python src/calle_tope.py --predicciones evaluacion/birdnet/calle/predicciones.csv --nombre birdnet

Deja en evaluacion/calle_tope5/<nombre>/: resumen.md y resumen.json.
"""
import argparse
import csv
import json
import random
from collections import defaultdict
from pathlib import Path

import numpy as np
from sklearn.metrics import f1_score

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "data"
NO_ES_ESPECIE = {"archivo", "especie_real"}
REMUESTREOS = 1000


def armar_lista(tope, semilla=42):
    with open(DATOS / "calle.csv", encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    grupos = defaultdict(list)
    for x in filas:
        grupos[x["especie"], x["autor"]].append(x)
    azar = random.Random(semilla)
    elegidas = []
    for clave in sorted(grupos):
        g = sorted(grupos[clave], key=lambda x: x["archivo"])
        elegidas += azar.sample(g, tope) if len(g) > tope else g
    elegidas.sort(key=lambda x: (x["especie"], x["archivo"]))
    ruta = DATOS / f"calle_tope{tope}.csv"
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(elegidas)
    print(f"{ruta.name}: {len(elegidas)} de {len(filas)} audios, {len({x['autor'] for x in elegidas})} autores")
    return elegidas


def medidas(prob, real):
    orden = np.argsort(-prob, 1)
    return [float((orden[:, 0] == real).mean()), float((orden[:, :3] == real[:, None]).any(1).mean()),
            float(f1_score(real, orden[:, 0], average="macro", labels=sorted(set(real)), zero_division=0))]


def intervalo(prob, real, grupos, semilla=42):
    """Sortea grupos con reemplazo (una grabacion o un autor) y repite la medida."""
    azar = np.random.default_rng(semilla)
    ids = np.unique(grupos)
    indice = {g: np.flatnonzero(grupos == g) for g in ids}
    m = []
    for _ in range(REMUESTREOS):
        i = np.concatenate([indice[g] for g in azar.choice(ids, len(ids))])
        m.append(medidas(prob[i], real[i]))
    return np.percentile(m, [2.5, 97.5], axis=0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tope", type=int, default=5)
    ap.add_argument("--predicciones", type=Path)
    ap.add_argument("--nombre", help="carpeta de salida; por defecto, la de las predicciones")
    args = ap.parse_args()

    lista = armar_lista(args.tope)
    if not args.predicciones:
        return
    autor = {x["archivo"]: x["autor"] for x in lista}
    with open(args.predicciones, encoding="utf-8") as f:
        filas = [x for x in csv.DictReader(f) if x["archivo"] in autor]
    especies = [k for k in filas[0] if k not in NO_ES_ESPECIE]
    filas = [x for x in filas if x["especie_real"] in especies]
    prob = np.array([[float(x[e]) for e in especies] for x in filas])
    real = np.array([especies.index(x["especie_real"]) for x in filas])
    grab = np.array([x["archivo"] for x in filas])
    aut = np.array([autor[x["archivo"]] for x in filas])

    m = medidas(prob, real)
    ic_g, ic_a = intervalo(prob, real, grab), intervalo(prob, real, aut)
    nombre = args.nombre or args.predicciones.parent.name
    salida = RAIZ / "evaluacion" / f"calle_tope{args.tope}" / nombre
    salida.mkdir(parents=True, exist_ok=True)
    claves = ("top1", "top3", "f1")
    res = {"nombre": nombre, "predicciones": str(args.predicciones), "grabaciones": len(real),
           "autores": len(set(aut)), "aves": len(set(real))}
    for j, k in enumerate(claves):
        res |= {k: round(m[j], 4), f"{k}_ic_grabaciones": [round(ic_g[0][j], 4), round(ic_g[1][j], 4)],
                f"{k}_ic_autores": [round(ic_a[0][j], 4), round(ic_a[1][j], 4)]}
    (salida / "resumen.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")

    def p(x):
        return f"{x:.1%}"
    lineas = [f"# Calle con tope de {args.tope} audios por autor y ave · {nombre}", "",
              f"{len(real)} grabaciones de {len(set(aut))} autores y {len(set(real))} aves. Solo aves, una respuesta por grabación.", "",
              "| Medida | Valor | IC 95 % sorteando grabaciones | IC 95 % sorteando autores |", "|---|---|---|---|"]
    for j, k in enumerate(claves):
        fmt = (lambda x: f"{x:.3f}") if k == "f1" else p
        lineas.append(f"| {k} | {fmt(m[j])} | {fmt(ic_g[0][j])} a {fmt(ic_g[1][j])} | {fmt(ic_a[0][j])} a {fmt(ic_a[1][j])} |")
    (salida / "resumen.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print("\n".join(lineas))


if __name__ == "__main__":
    main()
