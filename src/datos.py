"""Convierte los audios en trozos de 5 s y reparte quien entrena y quien examina.

El reparto es por AUTOR: ninguna persona que grabo queda en dos lados. Asi el modelo
no puede acertar reconociendo el microfono o el lugar en vez del canto.

Salida:
  data/trozos.npy   int16, N x 160.000
  data/trozos.csv   idx, grabacion, especie, autor, parte
  partes: entrena, valida, examen, desconocida (aves que nunca se entrenan)

Uso: python src/datos.py [--trozos 6]
"""
import argparse
import csv
import io
import os
import random
import zipfile
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from audio import cargar, cortar

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / os.environ.get("PAJAROS_DATOS", "data")      # data50 para el modelo extra
ESC50 = RAIZ / "data" / "ruido" / "esc50.zip"
REPARTO = DATOS / "reparto.csv"
SIN_AVE = "sin_ave"
CLASES_DE_AVES = {"chirping_birds", "crow", "rooster", "hen"}
TOPE_RUIDO = {"entrena": 400, "valida": 100, "examen": 100}


def repartir(filas, intentos=4000):
    """Prueba repartos al azar por autor y deja el que mas se acerca a 70/15/15 en cada especie."""
    total = Counter(f["especie"] for f in filas)
    por_autor = defaultdict(Counter)
    for f in filas:
        por_autor[f["autor"]][f["especie"]] += 1
    autores = sorted(por_autor)
    mejor, mejor_costo = None, float("inf")
    for semilla in range(intentos):
        azar = random.Random(semilla)
        lado = {a: azar.choices(("entrena", "valida", "examen"), (70, 15, 15))[0] for a in autores}
        cuenta = {"valida": Counter(), "examen": Counter()}
        for a, l in lado.items():
            if l != "entrena":
                cuenta[l].update(por_autor[a])
        costo = sum((c[e] / total[e] - 0.15) ** 2 for c in cuenta.values() for e in total)
        costo += sum(1 for c in cuenta.values() for e in total if c[e] < 4)
        if costo < mejor_costo:
            mejor, mejor_costo = lado, costo
    return mejor


def procesar(trabajo):
    fila, maximo = trabajo
    try:
        y = cargar(RAIZ / fila["archivo"])
        pico = np.abs(y).max() if len(y) else 0
        if len(y) < 32000 or pico < 1e-4:
            return fila["id"], None, "muy corto o en silencio"
        trozos = cortar(y, maximo)
        # cada trozo se lleva a un volumen parecido antes de pasar a int16
        picos = np.abs(trozos).max(1, keepdims=True)
        trozos = trozos[picos[:, 0] > pico * 0.02]
        trozos = trozos / np.abs(trozos).max(1, keepdims=True) * 0.9
        return fila["id"], (trozos * 32767).astype(np.int16), ""
    except Exception as e:  # noqa: BLE001
        return fila["id"], None, repr(e)[:100]


def ruido():
    """Ruido de ESC-50 sin aves. Carpetas 1 a 3 entrenan, 4 valida, 5 examina."""
    import librosa
    import soundfile as sf

    salida = defaultdict(list)
    with zipfile.ZipFile(ESC50) as z:
        meta = next(n for n in z.namelist() if n.endswith("meta/esc50.csv"))
        base = meta.rsplit("meta/", 1)[0]
        filas = list(csv.DictReader(io.StringIO(z.read(meta).decode())))
        random.Random(42).shuffle(filas)
        for f in filas:
            parte = {"4": "valida", "5": "examen"}.get(f["fold"], "entrena")
            if f["category"] in CLASES_DE_AVES or len(salida[parte]) >= TOPE_RUIDO[parte]:
                continue
            y, sr = sf.read(io.BytesIO(z.read(f"{base}audio/{f['filename']}")), dtype="float32")
            y = librosa.resample(y, orig_sr=sr, target_sr=32000)
            if np.abs(y).max() < 1e-3:
                continue
            t = cortar(y)[:1]
            t = (t / np.abs(t).max() * 0.9 * 32767).astype(np.int16)
            # los clips de una misma fuente comparten src_file y siempre la misma carpeta
            salida[parte].append((f"ESC50-{f['filename']}", "ESC-50 " + f["src_file"], t))
    return salida


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trozos", type=int, default=6, help="maximo por grabacion")
    ap.add_argument("--procesos", type=int, default=8)
    args = ap.parse_args()

    with open(DATOS / "manifiesto.csv", encoding="utf-8") as f:
        filas = [r for r in csv.DictReader(f) if (RAIZ / r["archivo"]).exists()]
    # El reparto de la primera corrida queda fijo: asi validacion y examen no cambian al
    # sumar audios. Los autores nuevos solo entrenan.
    if REPARTO.exists():
        with open(REPARTO, encoding="utf-8") as f:
            fijo = {r["autor"]: r["parte"] for r in csv.DictReader(f)}
        lado = {f["autor"]: fijo.get(f["autor"], "entrena") for f in filas}
    else:
        lado = repartir([f for f in filas if f["grupo"] == "entrena"])
        with open(REPARTO, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows([["autor", "parte"], *sorted(lado.items())])
    por_id = {f["id"]: f for f in filas}

    bloques, indice, n = [], [], 0

    def agregar(grabacion, especie, autor, parte, trozos):
        nonlocal n
        bloques.append(trozos)
        for _ in trozos:
            indice.append([n, grabacion, especie, autor, parte])
            n += 1

    fallos = 0
    with ProcessPoolExecutor(args.procesos) as ex:
        for i, (rid, trozos, error) in enumerate(
                ex.map(procesar, [(f, args.trozos) for f in filas], chunksize=8), 1):
            if trozos is None:
                fallos += 1
                print(f"  fuera {rid}: {error}", flush=True)
                continue
            f = por_id[rid]
            parte = "desconocida" if f["grupo"] == "desconocida" else lado[f["autor"]]
            agregar(rid, f["especie"], f["autor"], parte, trozos)
            if i % 300 == 0:
                print(f"{i}/{len(filas)} grabaciones", flush=True)
    for parte, clips in ruido().items():
        for grabacion, autor, t in clips:
            agregar(grabacion, SIN_AVE, autor, parte, t)

    np.save(DATOS / "trozos.npy", np.concatenate(bloques))
    with open(DATOS / "trozos.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["idx", "grabacion", "especie", "autor", "parte"])
        w.writerows(indice)

    # comprobacion: ningun autor en dos lados
    lados = defaultdict(set)
    for _, _, especie, autor, parte in indice:
        if parte != "desconocida" and especie != SIN_AVE:
            lados[autor].add(parte)
    assert all(len(v) == 1 for v in lados.values()), "hay autores en dos lados"

    grab = defaultdict(set)
    for _, g, especie, _, parte in indice:
        grab[especie, parte].add(g)
    print(f"\n{'especie':<26}entrena valida examen  (grabaciones)")
    for e in sorted({r[2] for r in indice if r[4] != "desconocida"}):
        print(f"{e:<26}" + "".join(f"{len(grab[e, p]):>7}" for p in ("entrena", "valida", "examen")))
    print(f"\n{n} trozos, {fallos} grabaciones descartadas, {Counter(r[4] for r in indice)}")


if __name__ == "__main__":
    main()
