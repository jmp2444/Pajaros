"""BirdNET sobre los mismos audios, solo como comparacion. No es un modelo nuestro ni se entrena.

Corre BirdNET 3.0 (ONNX, CPU, sin internet despues de la primera vez) limitado a nuestras
23 aves y deja un CSV con el mismo formato que las predicciones de src/evaluar.py:
archivo, especie_real y una columna por especie. La puntuacion de cada especie en una
grabacion es la maxima de sus segmentos de 3 s (BirdNET da puntuaciones, no probabilidades).

  python src/comparar_birdnet.py                     data/calle.csv
  python src/comparar_birdnet.py --lista otra.csv    cualquier CSV con archivo y especie

Deja en evaluacion/birdnet/<nombre de la lista>/: predicciones.csv y resumen.md.

Ojo al leer el resultado: BirdNET se entreno con Xeno-canto y Macaulay, asi que puede haber
oido algunas de estas grabaciones. Su cifra es un techo de referencia, no una competencia limpia.
"""
import argparse
import csv
from pathlib import Path

import birdnet
import numpy as np
from sklearn.metrics import f1_score

RAIZ = Path(__file__).resolve().parent.parent
# nombre en nuestros archivos -> nombres con los que aparece en BirdNET
ALIAS = {"Troglodytes aedon": ["Troglodytes aedon", "Troglodytes musculus"]}


def nuestras():
    with open(RAIZ / "especies.csv", encoding="utf-8") as f:
        return [e["nombre_cientifico"] for e in csv.DictReader(f)
                if e["en_el_modelo"] == "sí" and e["nombre_cientifico"] != "sin_ave"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lista", type=Path, default=RAIZ / "data" / "calle.csv")
    args = ap.parse_args()

    especies = nuestras()
    with open(args.lista, encoding="utf-8-sig") as f:
        filas = [x for x in csv.DictReader(f) if x["especie"] in especies and (RAIZ / x["archivo"]).exists()]
    modelo = birdnet.load("acoustic", "3.0", "onnx")
    etiqueta = {l.split("_", 1)[0]: l for l in modelo.species_list}
    a_nuestra = {etiqueta[n]: e for e in especies for n in ALIAS.get(e, [e]) if n in etiqueta}

    rutas = [str((RAIZ / x["archivo"]).resolve()) for x in filas]
    res = modelo.predict(rutas, custom_species_list=list(a_nuestra), default_confidence_threshold=0.0,
                         top_k=len(a_nuestra)).to_dataframe()
    res["nuestra"] = res["species_name"].map(a_nuestra)
    puntaje = res.groupby(["input", "nuestra"])["confidence"].max().unstack(fill_value=0.0)

    prob = np.zeros((len(filas), len(especies)))
    for i, r in enumerate(rutas):
        clave = next((k for k in puntaje.index if Path(k).resolve() == Path(r)), None)
        if clave is not None:
            prob[i] = [puntaje.loc[clave].get(e, 0.0) for e in especies]
    real = np.array([especies.index(x["especie"]) for x in filas])

    salida = RAIZ / "evaluacion" / "birdnet" / args.lista.stem
    salida.mkdir(parents=True, exist_ok=True)
    with open(salida / "predicciones.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["archivo", "especie_real", *especies])
        for x, p in zip(filas, prob):
            w.writerow([x["archivo"], x["especie"], *np.round(p, 5)])

    orden = np.argsort(-prob, 1)
    top1 = float((orden[:, 0] == real).mean())
    top3 = float((orden[:, :3] == real[:, None]).any(1).mean())
    f1 = float(f1_score(real, orden[:, 0], average="macro", labels=sorted(set(real)), zero_division=0))
    lineas = [f"# BirdNET 3.0 sobre {args.lista.name}", "",
              f"{len(filas)} grabaciones, limitado a nuestras {len(especies)} aves. Una respuesta por grabación.", "",
              f"- Top-1: {top1:.1%}", f"- Top-3: {top3:.1%}", f"- F1 macro: {f1:.3f}", "",
              "| Especie | n | Aciertos top-1 |", "|---|---|---|"]
    for c in sorted(set(real), key=lambda c: -(real == c).sum()):
        lineas.append(f"| {especies[c]} | {(real == c).sum()} | {((real == c) & (orden[:, 0] == c)).sum()} |")
    (salida / "resumen.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print("\n".join(lineas))


if __name__ == "__main__":
    main()
