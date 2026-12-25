"""Baja los cantos de mundo/datos/prueba_sonido.csv (o de otra lista con las mismas columnas).

Solo el comienzo de cada archivo: alcanza para unos 30 a 60 segundos. Se puede cortar y volver a correr.
Cuida a las fuentes: pocos hilos por servidor y menos de 4,5 GB por hora desde iNaturalist, que pide no
pasar de 5 GB por hora.

Uso: python mundo/bajar_sonidos.py [--lista mundo/datos/prueba_sonido.csv] [--parte ajuste] [--carpeta data/mundo_sonido]
"""
import argparse
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import urlsplit

import requests

from comun import CABECERA, DATOS, RAIZ, leer

MAX_BYTES = {".mp3": 1_300_000, ".wav": 6_000_000}
MAX_OTROS = 8_000_000          # m4a: el indice puede ir al final, asi que se baja entero o no se baja
POR_HORA = 4_500_000_000
HILOS = {"xeno-canto": 6, "inaturalist": 5}


class Cuota:
    """Reparte los bytes de iNaturalist para no pasar del limite por hora."""

    def __init__(self, por_hora):
        self.por_segundo, self.candado, self.libre = por_hora / 3600, threading.Lock(), time.time()

    def gastar(self, n):
        with self.candado:
            self.libre = max(self.libre, time.time() - 120) + n / self.por_segundo
            espera = self.libre - time.time()
        if espera > 0:
            time.sleep(min(espera, 60))


def ruta_de(x, carpeta):
    ext = Path(urlsplit(x["url"]).path).suffix.lower() or ".mp3"
    return carpeta / f"{x['id']}{ext}"


def marca_fin(carpeta, lista, parte):
    return carpeta / f"FIN-{lista.name.split('.')[0]}-{parte or 'todo'}"


def bajar(x, carpeta, cuota):
    destino = ruta_de(x, carpeta)
    if destino.exists():
        return "ya estaba", 0
    parcial = destino.with_name(destino.name + ".parcial")
    limite, error = MAX_BYTES.get(destino.suffix, 0), ""
    # se pide solo el comienzo del archivo, para no gastarle ancho de banda a la fuente
    pide = CABECERA | ({"Range": f"bytes=0-{limite - 1}"} if limite else {})
    for intento in range(4):
        try:
            with requests.get(x["url"], headers=pide, timeout=60, stream=True) as r:
                if r.status_code in (404, 403, 410):
                    return f"error {r.status_code}", 0
                r.raise_for_status()
                if "text/html" in r.headers.get("content-type", ""):
                    return "error: pagina web", 0
                total = int(r.headers.get("content-length") or 0)
                if not limite and total > MAX_OTROS:
                    return "muy pesado", 0
                van = 0
                with open(parcial, "wb") as f:
                    for b in r.iter_content(1 << 15):
                        f.write(b)
                        van += len(b)
                        if limite and van >= limite:
                            break
            parcial.replace(destino)
            if x["fuente"] == "inaturalist":
                cuota.gastar(van)
            else:
                time.sleep(0.2)
            return "ok", van
        except (requests.RequestException, OSError) as e:
            error = f"error: {type(e).__name__}"
            time.sleep(4 * (intento + 1))
    return error, 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lista", type=Path, default=DATOS / "prueba_sonido.csv")
    ap.add_argument("--parte")
    ap.add_argument("--carpeta", type=Path, default=RAIZ / "data" / "mundo_sonido")
    ap.add_argument("--fuente", choices=list(HILOS), help="solo las de una fuente")
    ap.add_argument("--corto", action="store_true", help="para entrenar: menos segundos de cada una")
    args = ap.parse_args()
    if args.corto:
        MAX_BYTES.update({".mp3": 500_000, ".wav": 2_600_000})
    args.carpeta.mkdir(parents=True, exist_ok=True)
    marca = marca_fin(args.carpeta, args.lista, args.parte)
    marca.unlink(missing_ok=True)
    filas = [x for x in leer(args.lista) if (not args.parte or x["parte"] == args.parte) and (not args.fuente or x["fuente"] == args.fuente)]
    cuota, estados, bytes_, inicio = Cuota(POR_HORA), Counter(), 0, time.time()
    grupos = [ThreadPoolExecutor(HILOS[f]) for f in HILOS]
    tareas = [ex.submit(bajar, x, args.carpeta, cuota) for f, ex in zip(HILOS, grupos) for x in filas if x["fuente"] == f]
    for i, t in enumerate(as_completed(tareas), 1):
        estado, n = t.result()
        estados[estado] += 1
        bytes_ += n
        if i % 500 == 0 or i == len(tareas):
            print(f"{i}/{len(tareas)} en {(time.time() - inicio) / 60:.1f} min, {bytes_ / 1e9:.1f} GB {dict(estados)}", flush=True)
    if not args.fuente:
        marca.write_text("fin")                    # escuchar.py --esperar la busca
    print("SONIDOS LISTOS", flush=True)


if __name__ == "__main__":
    main()
