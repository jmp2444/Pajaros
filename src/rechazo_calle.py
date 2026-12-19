"""El "no la conozco" en la calle: aves de Bogota que el modelo nunca vio (data/calle_desconocidas.csv).

Usa el modelo con predecir() y el umbral que ya escogio src/evaluar.py con validacion
(runs/evaluacion/valida/<corrida>/umbral.json). No escoge nada: solo mide.
La confianza se calcula igual que en evaluar.py: la probabilidad mas alta, o cero si gana el ruido.

  python src/rechazo_calle.py --final                      pesos/modelo.pt y el umbral de R1
  python src/rechazo_calle.py --final --corrida R2-desde-cero --pesos runs/R2-desde-cero/mejor.pt
  python src/rechazo_calle.py --final --umbral 0.42        si no esta el umbral.json

UNA SOLA VEZ, con el modelo congelado, como el examen y la calle.
Deja en evaluacion/rechazo_calle/<corrida>/: resumen.md y predicciones.csv.
"""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path

import numpy as np

from predecir import PESOS, predecir

RAIZ = Path(__file__).resolve().parent.parent
SIN_AVE = "sin_ave"
REMUESTREOS = 1000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--final", action="store_true", help="confirma que el modelo ya esta congelado")
    ap.add_argument("--corrida", default="R1-ajuste-ruido")
    ap.add_argument("--pesos", type=Path, default=PESOS)
    ap.add_argument("--umbral", type=float)
    args = ap.parse_args()
    if not args.final:
        raise SystemExit("Se mide UNA sola vez, con el modelo congelado. Si ya es la hora, agrega --final.")
    salida = RAIZ / "evaluacion" / "rechazo_calle" / args.corrida
    if (salida / "resumen.md").exists():
        raise SystemExit(f"Ya se corrio: {salida / 'resumen.md'}. No se repite.")

    umbral = args.umbral
    if umbral is None:
        ruta = RAIZ / "runs" / "evaluacion" / "valida" / args.corrida / "umbral.json"
        if not ruta.exists():
            raise SystemExit(f"No esta {ruta}. Corre antes 'python src/evaluar.py' o pasa --umbral.")
        umbral = json.loads(ruta.read_text(encoding="utf-8"))["umbral"]

    with open(RAIZ / "data" / "calle_desconocidas.csv", encoding="utf-8") as f:
        filas = [x for x in csv.DictReader(f) if (RAIZ / x["archivo"]).exists()]
    salida.mkdir(parents=True, exist_ok=True)
    conf, dijo = [], []
    for x in filas:
        r = predecir(RAIZ / x["archivo"], args.pesos)
        conf.append(0.0 if r[0][0] == SIN_AVE else r[0][1])
        dijo.append(r[0][0])
    conf = np.array(conf)
    rechaza = conf < umbral

    # intervalo sorteando autores: hay autores con muchos audios
    autores = np.array([x["autor"] for x in filas])
    ids = np.unique(autores)
    indice = {a: np.flatnonzero(autores == a) for a in ids}
    azar = np.random.default_rng(42)
    m = [rechaza[np.concatenate([indice[a] for a in azar.choice(ids, len(ids))])].mean() for _ in range(REMUESTREOS)]
    bajo, alto = np.percentile(m, [2.5, 97.5])

    with open(salida / "predicciones.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["archivo", "especie_real", "autor", "dijo", "confianza", "rechaza"])
        for x, d, c, r in zip(filas, dijo, conf, rechaza):
            w.writerow([x["archivo"], x["especie"], x["autor"], d, round(float(c), 5), int(r)])

    lineas = [f"# \"No la conozco\" en la calle · {args.corrida}", "",
              f"{len(filas)} audios de Bogotá de {len(ids)} autores, de aves que el modelo nunca vio. Umbral {umbral:.4f}, "
              "escogido con validación.", "",
              f"**Rechaza el {rechaza.mean():.1%}** (IC 95 % sorteando autores: {bajo:.1%} a {alto:.1%}).", "",
              "| Ave nunca vista | Audios | Rechaza | Cuando no rechaza, la confunde con |", "|---|---|---|---|"]
    for e in sorted({x["especie"] for x in filas}):
        i = np.array([x["especie"] == e for x in filas])
        malas = Counter(np.array(dijo)[i & ~rechaza])
        lineas.append(f"| {e} | {i.sum()} | {rechaza[i].mean():.0%} | "
                      f"{', '.join(f'{k} ({v})' for k, v in malas.most_common(2))} |")
    (salida / "resumen.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print("\n".join(lineas))


if __name__ == "__main__":
    main()
