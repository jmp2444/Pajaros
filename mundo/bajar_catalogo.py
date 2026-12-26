"""Baja el catalogo abierto de iNaturalist (observaciones y fotos con licencia libre) desde Amazon.

Son dos archivos grandes: observations.csv.gz (14 GB) y photos.csv.gz (21 GB). Se bajan por pedazos en
paralelo y se puede cortar y volver a correr: cada pedazo listo queda anotado.
Fuente: https://github.com/inaturalist/inaturalist-open-data

Uso: python mundo/bajar_catalogo.py [--hilos 16]
"""
import argparse
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
import urllib3

DESTINO = Path(__file__).resolve().parent.parent / "modelos_base" / "inat_catalogo"
URL = "https://inaturalist-open-data.s3.amazonaws.com/"
ARCHIVOS = ["taxa.csv.gz", "observers.csv.gz", "observations.csv.gz", "photos.csv.gz"]
PEDAZO = 32 * 1024 * 1024


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hilos", type=int, default=16)
    args = ap.parse_args()
    DESTINO.mkdir(parents=True, exist_ok=True)
    candado, bajado, inicio = threading.Lock(), [0], time.time()
    local = threading.local()

    def bajar(t):
        nombre, i, ini, fin, hechos = t
        for intento in range(8):
            try:
                s = getattr(local, "s", None) or requests.Session()
                local.s = s
                # Amazon marca el archivo como gzip y requests lo abriria solo: se leen los bytes crudos
                with s.get(URL + nombre, headers={"Range": f"bytes={ini}-{fin}"}, timeout=120, stream=True) as r:
                    r.raise_for_status()
                    crudo = r.raw.read(decode_content=False)
                assert len(crudo) == fin - ini + 1
                with open(DESTINO / nombre, "r+b") as f:
                    f.seek(ini)
                    f.write(crudo)
                with candado:
                    with open(hechos, "a") as f:
                        f.write(f"{i}\n")
                    bajado[0] += len(crudo)
                    if i % 8 == 0:
                        v = bajado[0] / (time.time() - inicio) / 1e6
                        print(f"{nombre} {bajado[0] / 1e9:.1f} GB a {v:.0f} MB/s", flush=True)
                return
            except (requests.RequestException, urllib3.exceptions.HTTPError, AssertionError, OSError) as e:
                print(f"  reintento {nombre} {i}: {type(e).__name__}", flush=True)
                time.sleep(3 * (intento + 1))
        raise SystemExit(f"no se pudo bajar {nombre} {i}")

    tareas = []
    for nombre in ARCHIVOS:
        total = int(requests.head(URL + nombre, timeout=60).headers["content-length"])
        ruta, hechos = DESTINO / nombre, DESTINO / (nombre + ".hechos")
        if not ruta.exists():
            with open(ruta, "wb") as f:
                f.truncate(total)
        ya = set(hechos.read_text().split()) if hechos.exists() else set()
        tareas += [(nombre, i, ini, min(ini + PEDAZO, total) - 1, hechos)
                   for i, ini in enumerate(range(0, total, PEDAZO)) if str(i) not in ya]
    print(f"{len(tareas)} pedazos pendientes", flush=True)
    with ThreadPoolExecutor(args.hilos) as ex:
        list(ex.map(bajar, tareas))
    print("CATALOGO LISTO", flush=True)


if __name__ == "__main__":
    main()
