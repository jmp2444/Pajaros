"""Baja de iNaturalist la lista de todas las aves: id, nombre cientifico, nombre en espanol e ingles.

Son unas 11.400 especies en 58 paginas de 200, a un pedido por segundo (lo que pide iNaturalist).
Se hacen dos vueltas: una con el nombre en espanol general y otra con el que se usa en Colombia.
Deja mundo/datos/inat_taxones.csv. Se puede volver a correr: siempre baja la lista completa.

Uso: python mundo/inat_taxones.py
"""
import csv
import time
from pathlib import Path

import requests

SALIDA = Path(__file__).resolve().parent / "datos" / "inat_taxones.csv"
API = "https://api.inaturalist.org/v1/taxa"
CABECERA = {"User-Agent": "bird-song-student-project/0.2"}
COLOMBIA = 7196      # lugar de iNaturalist
CAMPOS = ["inat_id", "nombre_cientifico", "nombre_es", "nombre_co", "nombre_en", "extinta", "observaciones",
          "foto_url", "foto_licencia", "foto_autor"]


def pedir(params):
    for intento in range(5):
        try:
            r = requests.get(API, params=params, headers=CABECERA, timeout=60)
            r.raise_for_status()
            return r.json()
        except requests.RequestException:
            if intento == 4:
                raise
            time.sleep(5 * (intento + 1))


def recorrer(**extra):
    desde = 0
    while True:
        # id_above en vez de page: iNaturalist corta las paginas en 10.000 resultados
        d = pedir({"taxon_id": 3, "rank": "species", "is_active": "true", "per_page": 200,
                   "order_by": "id", "order": "asc", "id_above": desde, "locale": "es", **extra})
        if not d["results"]:
            return
        yield from d["results"]
        desde = d["results"][-1]["id"]
        time.sleep(1)


def main():
    colombia = {t["id"]: t.get("preferred_common_name") or "" for t in recorrer(preferred_place_id=COLOMBIA)}
    print(f"{len(colombia)} nombres de Colombia", flush=True)
    filas = []
    for t in recorrer():
        f = t.get("default_photo") or {}
        filas.append({
            "inat_id": t["id"], "nombre_cientifico": t["name"],
            "nombre_es": t.get("preferred_common_name") or "", "nombre_co": colombia.get(t["id"], ""),
            "nombre_en": t.get("english_common_name") or "",
            "extinta": int(bool(t.get("extinct"))), "observaciones": t.get("observations_count", 0),
            "foto_url": f.get("medium_url") or "", "foto_licencia": f.get("license_code") or "",
            "foto_autor": f.get("attribution") or ""})
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    with open(SALIDA, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        w.writeheader()
        w.writerows(filas)
    print(f"LISTO {len(filas)} -> {SALIDA}")


if __name__ == "__main__":
    main()
