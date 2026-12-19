"""Baja una foto con licencia libre por cada una de las 23 aves, desde iNaturalist (con internet, una sola vez).

Deja app/fotos/<Genero_especie>.jpg (800 px) y app/fotos/fotos.csv con autor, licencia y enlace.
Son fotos para mostrar, no para entrenar. Uso: python app/bajar_fotos.py [--forzar]
"""
import argparse
import csv
import io
import sys
import time

import requests
from PIL import Image

import config
from especies import AVES

INAT = "https://api.inaturalist.org/v1"
LICENCIAS = {"cc0", "cc-by", "cc-by-sa", "cc-by-nc"}
OTROS_NOMBRES = {"Troglodytes aedon": ["Troglodytes musculus"], "Pyrocephalus rubinus": ["Pyrocephalus obscurus"]}
CABECERA = {"User-Agent": "pajaros-hackathon-app/0.1"}
LADO_MAXIMO = 800


def licencia_valida(codigo) -> bool:
    return isinstance(codigo, str) and codigo.lower() in LICENCIAS


def elegir_foto(observaciones: list) -> dict | None:
    for obs in observaciones:
        for foto in obs.get("photos") or []:
            if licencia_valida(foto.get("license_code")) and foto.get("url"):
                return {"url": foto["url"].replace("square", "large"),
                        "autor": foto.get("attribution", ""),
                        "licencia": foto["license_code"].lower(),
                        "pagina": obs.get("uri", "")}
    return None


def _pedir(ruta: str, params: dict) -> dict:
    for intento in range(3):
        try:
            r = requests.get(f"{INAT}{ruta}", params=params, headers=CABECERA, timeout=30)
            r.raise_for_status()
            return r.json()
        except requests.RequestException:
            time.sleep(2 * (intento + 1))
    return {}


def _lugar_colombia() -> int | None:
    resultados = _pedir("/places/autocomplete", {"q": "Colombia"}).get("results") or []
    return resultados[0]["id"] if resultados else None


def _buscar(nombre: str, lugar: int | None) -> dict | None:
    params = {"taxon_name": nombre, "photos": "true", "quality_grade": "research",
              "photo_license": ",".join(sorted(LICENCIAS)), "order_by": "votes", "per_page": 10}
    if lugar:
        params["place_id"] = lugar
    return elegir_foto(_pedir("/observations", params).get("results") or [])


def _guardar(url: str, destino) -> bool:
    try:
        r = requests.get(url, headers=CABECERA, timeout=60)
        r.raise_for_status()
        im = Image.open(io.BytesIO(r.content)).convert("RGB")
    except (requests.RequestException, OSError):
        return False
    im.thumbnail((LADO_MAXIMO, LADO_MAXIMO))
    im.save(destino, "JPEG", quality=88)
    return True


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--forzar", action="store_true", help="volver a bajar las que ya están")
    args = ap.parse_args(argv)

    config.FOTOS.mkdir(parents=True, exist_ok=True)
    csv_ruta = config.FOTOS / "fotos.csv"
    previas = {}
    if csv_ruta.exists():
        with open(csv_ruta, encoding="utf-8", newline="") as f:
            previas = {r["especie"]: r for r in csv.DictReader(f)}

    lugar = _lugar_colombia()
    filas, faltan = [], []
    for especie in AVES:
        archivo = especie.replace(" ", "_") + ".jpg"
        destino = config.FOTOS / archivo
        if especie in previas and destino.exists() and not args.forzar:
            filas.append(previas[especie])
            continue
        elegida = None
        for nombre in [especie, *OTROS_NOMBRES.get(especie, [])]:
            elegida = _buscar(nombre, lugar) or (_buscar(nombre, None) if lugar else None)
            time.sleep(1)
            if elegida:
                break
        if elegida and _guardar(elegida["url"], destino):
            filas.append({"especie": especie, "archivo": archivo, "autor": elegida["autor"],
                          "licencia": elegida["licencia"], "url": elegida["pagina"]})
            print(f"ok     {especie}", flush=True)
        else:
            faltan.append(especie)
            print(f"sin foto {especie}", flush=True)

    with open(csv_ruta, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["especie", "archivo", "autor", "licencia", "url"])
        w.writeheader()
        w.writerows(filas)
    print(f"\n{len(filas)} fotos, {len(faltan)} sin foto: {', '.join(faltan) or 'ninguna'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
