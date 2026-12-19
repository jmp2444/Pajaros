"""Prueba de la calle: audios de iNaturalist grabados en Bogota. Solo para probar, nunca para entrenar.

1. Busca en iNaturalist las observaciones de Bogota (place_id 28784) con sonido y grado de
   investigacion de cada ave de especies.csv, incluidas las 3 que nunca se entrenan.
2. Deja solo los sonidos con licencia Creative Commons.
3. Quita los que coinciden en autor y fecha con data/manifiesto.csv: pueden ser la misma
   grabacion subida a Xeno-canto, y entonces la prueba saldria inflada.
4. Baja cada audio y lo pasa a WAV mono de 32 kHz con ffmpeg, en data/calle/<especie>/.
5. Escribe data/calle.csv: archivo, especie, autor, licencia, url (la de la observacion,
   para el credito). Lo quitado se cuenta en data/calle_quitados.csv, con el motivo.

Se puede volver a correr: no baja otra vez lo que ya esta.

Con --desconocidas hace lo mismo con aves de Bogota que NO estan en el modelo (OTRAS_BOGOTA) y
escribe data/calle_desconocidas.csv: sirven para medir el "no la conozco" en la calle.

Uso: python src/calle.py [--solo-contar] [--desconocidas]
"""
import argparse
import csv
import subprocess
import time
import unicodedata
from collections import Counter
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "data"
INAT = "https://api.inaturalist.org/v1"
BOGOTA = 28784
CABECERA = {"User-Agent": "bird-song-student-project/0.1"}
CAMPOS = ["archivo", "especie", "autor", "licencia", "url"]

# Aves de Bogota que no estan en el modelo y tienen 10 o mas audios de calle (medido el 19 dic)
OTRAS_BOGOTA = ["Rupornis magnirostris", "Buteo platypterus", "Systellura longirostris",
                "Chrysomus icterocephalus", "Contopus virens", "Sturnella magna", "Grallaria ruficapilla"]

# nombre en nuestros archivos -> nombres con los que aparece en iNaturalist
ALIAS = {
    "Troglodytes aedon": ["Troglodytes aedon", "Troglodytes musculus"],
    "Pyrocephalus rubinus": ["Pyrocephalus rubinus", "Pyrocephalus obscurus"],
}


def pedir(ruta, params):
    for intento in range(4):
        try:
            r = requests.get(f"{INAT}/{ruta}", params=params, headers=CABECERA, timeout=60)
            r.raise_for_status()
            time.sleep(1)  # iNaturalist pide no pasar de una consulta por segundo
            return r.json()
        except requests.RequestException:
            if intento == 3:
                raise
            time.sleep(3 * (intento + 1))
    raise RuntimeError("no deberia llegar aqui")


def normal(texto):
    """Minusculas, sin tildes ni espacios: para comparar nombres de autor entre fuentes."""
    t = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode()
    return "".join(c for c in t.lower() if c.isalnum())


def especies():
    with open(RAIZ / "especies.csv", encoding="utf-8") as f:
        return [e["nombre_cientifico"] for e in csv.DictReader(f) if e["nombre_cientifico"] != "sin_ave"]


def taxon_id(nombre):
    for t in pedir("taxa", {"q": nombre, "rank": "species", "per_page": 10})["results"]:
        if t["name"] == nombre:
            return t["id"]
    return None


def sonidos(nombre):
    """Todas las observaciones de Bogota con sonido y grado de investigacion de un taxon."""
    tid = taxon_id(nombre)
    if tid is None:
        print(f"  {nombre}: no esta en iNaturalist con ese nombre")
        return []
    salida, pagina = [], 1
    while True:
        r = pedir("observations", {"taxon_id": tid, "place_id": BOGOTA, "sounds": "true",
                                   "quality_grade": "research", "per_page": 200, "page": pagina})
        salida += r["results"]
        if pagina * 200 >= r["total_results"]:
            return salida
        pagina += 1


def ya_en_xeno_canto():
    """(autor, fecha) de cada grabacion del manifiesto, con el autor normalizado."""
    with open(DATOS / "manifiesto.csv", encoding="utf-8") as f:
        return {(normal(m["autor"]), m["fecha"]) for m in csv.DictReader(f)}


def a_wav(url, destino):
    if destino.exists():
        return True
    destino.parent.mkdir(parents=True, exist_ok=True)
    crudo = destino.with_suffix(".crudo")
    try:
        r = requests.get(url, headers=CABECERA, timeout=120)
        r.raise_for_status()
        crudo.write_bytes(r.content)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(crudo), "-ac", "1", "-ar", "32000",
                        str(destino)], check=True)
        return True
    except (requests.RequestException, subprocess.CalledProcessError) as e:
        print(f"  no se pudo bajar {url}: {e}")
        destino.unlink(missing_ok=True)
        return False
    finally:
        crudo.unlink(missing_ok=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--solo-contar", action="store_true", help="no baja audios, solo cuenta")
    ap.add_argument("--desconocidas", action="store_true", help="aves de Bogota que no estan en el modelo")
    args = ap.parse_args()
    lista = OTRAS_BOGOTA if args.desconocidas else especies()
    salida = "calle_desconocidas" if args.desconocidas else "calle"

    xc = ya_en_xeno_canto()
    filas, quitados, vistos = [], [], set()
    for especie in lista:
        for nombre in ALIAS.get(especie, [especie]):
            for o in sonidos(nombre):
                u = o.get("user") or {}
                autor = u.get("name") or u.get("login") or ""
                fecha = o.get("observed_on") or ""
                url_obs = f"https://www.inaturalist.org/observations/{o['id']}"
                for s in o.get("sounds", []):
                    base = {"especie": especie, "autor": autor, "url": url_obs}
                    if s["id"] in vistos:
                        continue
                    vistos.add(s["id"])
                    if not s.get("license_code"):
                        quitados.append({**base, "motivo": "sin licencia libre"})
                    elif {(normal(u.get("name")), fecha), (normal(u.get("login")), fecha)} & xc:
                        quitados.append({**base, "motivo": "mismo autor y fecha que en Xeno-canto"})
                    elif not s.get("file_url"):
                        quitados.append({**base, "motivo": "sin archivo"})
                    else:
                        filas.append({**base, "licencia": s["license_code"], "_audio": s["file_url"],
                                      "archivo": f"data/{salida}/{especie.replace(' ', '_')}/{s['id']}.wav"})
        n = sum(f["especie"] == especie for f in filas)
        print(f"{especie:<26}{n:>4} audios")

    if not args.solo_contar:
        filas = [f for f in filas if a_wav(f["_audio"], RAIZ / f["archivo"])]

    with open(DATOS / f"{salida}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS, extrasaction="ignore")
        w.writeheader()
        w.writerows(filas)
    with open(DATOS / f"{salida}_quitados.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["especie", "autor", "url", "motivo"])
        w.writeheader()
        w.writerows(quitados)
    print(f"\n{len(filas)} audios en data/{salida}.csv; quitados: {dict(Counter(q['motivo'] for q in quitados))}")


if __name__ == "__main__":
    main()
