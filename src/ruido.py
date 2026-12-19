"""Curva de ruido: cuanto baja el acierto cuando el ruido de fondo suena cada vez mas fuerte.

Mezcla cada canto con ruido ambiental de ESC-50 (trafico, lluvia, perros, casa) que ningun modelo oyo al entrenar, a varios
niveles. 20 dB: el canto suena mucho mas fuerte que el ruido. 0 dB: suenan igual.
Todos los modelos oyen exactamente las mismas mezclas.

  python src/ruido.py                                        con validacion
  python src/ruido.py --parte examen --final                 UNA vez, modelo congelado

Deja en runs/evaluacion/<parte>/: ruido.csv y ruido.png
"""
import argparse

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch

from audio import Mel
from datos import DATOS, RAIZ, SIN_AVE
from entrenar import leer_indice, por_grabacion, predecir_trozos
from evaluar import abrir, escribir_csv, medidas

NIVELES = [None, 20, 10, 5, 0, -5]
REPETICIONES = 3


def intervalo_top1(prob, real, semilla=42):
    ok = prob.argmax(1) == real
    i = np.random.default_rng(semilla).integers(0, len(ok), (2000, len(ok)))
    return np.percentile(ok[i].mean(1), [2.5, 97.5])


def mezclar(aves, ruido, db, azar):
    if db is None:
        return aves
    x = aves.astype(np.float32) / 32768
    r = ruido[azar.integers(0, len(ruido), len(x))].astype(np.float32) / 32768
    px, pr = (x ** 2).mean(1, keepdims=True), (r ** 2).mean(1, keepdims=True) + 1e-9
    m = x + r * np.sqrt(px / pr / 10 ** (db / 10))
    m = m / np.maximum(np.abs(m).max(1, keepdims=True), 1e-6) * 0.9
    return (m * 32767).astype(np.int16)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--parte", choices=["valida", "examen"], default="valida")
    ap.add_argument("--corridas", nargs="*")
    ap.add_argument("--final", action="store_true")
    args = ap.parse_args()
    base = RAIZ / "runs" / "evaluacion" / args.parte
    if args.parte == "examen" and (not args.final or (base / "ruido.csv").exists()):
        raise SystemExit("El examen se mira UNA sola vez, con el modelo congelado y --final.")
    base.mkdir(parents=True, exist_ok=True)

    filas = [f for f in leer_indice() if f["parte"] == args.parte]
    todo = np.load(DATOS / "trozos.npy", mmap_mode="r")
    aves = [f for f in filas if f["especie"] != SIN_AVE]
    x = np.asarray(todo[[int(f["idx"]) for f in aves]])
    ruido = np.asarray(todo[[int(f["idx"]) for f in filas if f["especie"] == SIN_AVE]])
    grab = [f["grabacion"] for f in aves]

    dev = "cuda" if torch.cuda.is_available() else "cpu"
    mel = Mel().to(dev)
    nombres = args.corridas or sorted(p.parent.name for p in (RAIZ / "runs").glob("R*/mejor.pt"))
    modelos = {n: abrir(RAIZ / "runs" / n / "mejor.pt", dev) for n in nombres}
    acumulado = {}
    for db in NIVELES:
        for rep in range(1 if db is None else REPETICIONES):
            mezcla = mezclar(x, ruido, db, np.random.default_rng(1000 + rep))
            for n, (red, especies) in modelos.items():
                y = np.array([especies.index(f["especie"]) for f in aves])
                p = predecir_trozos(red, mel, mezcla, np.arange(len(x)), dev, dev == "cuda").softmax(1).numpy()
                _, prob, real = por_grabacion(p, grab, y)
                acumulado.setdefault((n, db), []).append((medidas(prob, real), intervalo_top1(prob, real)))

    tabla = []
    for (n, db), v in acumulado.items():
        f = {"corrida": n, "ruido_db": "sin ruido" if db is None else db}
        f |= {"top1": round(float(np.mean([m["top1"] for m, _ in v])), 4),
              "top1_min": round(float(np.mean([i[0] for _, i in v])), 4),
              "top1_max": round(float(np.mean([i[1] for _, i in v])), 4),
              "f1": round(float(np.mean([m["f1"] for m, _ in v])), 4)}
        tabla.append(f)
    escribir_csv(base / "ruido.csv", tabla)

    eje = range(len(NIVELES))
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for n in nombres:
        f = [t for t in tabla if t["corrida"] == n]
        linea, = ax.plot(eje, [t["top1"] for t in f], marker="o", label=n)
        ax.fill_between(eje, [t["top1_min"] for t in f], [t["top1_max"] for t in f],
                        alpha=0.10, color=linea.get_color())
    ax.set_xticks(eje, ["sin ruido"] + [f"{d} dB" for d in NIVELES[1:]])
    ax.set(ylim=(0, 1), ylabel="Acierto a la primera", xlabel="Más ruido de fondo →",
           title=f"¿Cuánto aguanta cada modelo? · {args.parte}")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(base / "ruido.png", dpi=140)
    for n in nombres:
        print(f"{n:<18}" + "  ".join(f"{t['ruido_db']}: {t['top1']:.3f}" for t in tabla if t["corrida"] == n))


if __name__ == "__main__":
    main()
