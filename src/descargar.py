"""Baja cantos de Xeno-canto usando el catalogo abierto de GBIF (no pide clave).

1. Arma data/manifiesto.csv: que grabaciones usar, con autor, licencia y enlace.
   Primero Colombia, despues Suramerica, despues el resto. Maximo 12 por autor,
   para que ningun grabador domine una especie.
2. Baja los audios a data/audio/<especie>/. Va rotando entre especies: si se corta,
   lo que haya queda balanceado. Se puede volver a correr y sigue donde iba.

3. Con --ampliar suma audios solo para entrenar: conserva los que ya estan y no acepta
   autores que aparezcan en validacion, examen o en la prueba de la calle.

Uso: python src/descargar.py [--max 80] [--prueba] [--ampliar]
"""
import argparse
import csv
import re
import time
import unicodedata
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from itertools import zip_longest
from pathlib import Path
from urllib.parse import urlsplit

import requests

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "data"
GBIF = "https://api.gbif.org/v1/occurrence/search"
XENO_CANTO_AVES = "b1047888-ae52-4179-9dd5-5448ea342a24"
CABECERA = {"User-Agent": "bird-song-student-project/0.1"}
CAMPOS = ["id", "especie", "grupo", "autor", "fecha", "pais", "segundos", "tipo", "licencia", "url", "archivo"]

# nombre en nuestros archivos -> nombres con los que aparece en la fuente
ESPECIES = {n: [n] for n in [
    "Turdus fuscater", "Zonotrichia capensis", "Zenaida auriculata", "Colibri coruscans",
    "Columba livia", "Troglodytes aedon", "Tyrannus melancholicus", "Molothrus bonariensis",
    "Orochelidon murina", "Spinus psaltria", "Diglossa humeralis", "Diglossa sittoides",
    "Mimus gilvus", "Pyrocephalus rubinus", "Vanellus chilensis", "Thraupis episcopus",
    "Synallaxis subpudica", "Elaenia frantzii", "Piranga rubra", "Spinus spinescens",
    # propuestas por Luis Angel: toche, tingua bogotana y cucarachero de pantano
    "Icterus chrysater", "Rallus semiplumbeus", "Cistothorus apolinari",
]}
ESPECIES["Pyrocephalus rubinus"].append("Pyrocephalus obscurus")
# Nunca se entrenan: sirven para medir el "no la conozco"
DESCONOCIDAS = ["Momotus aequatorialis", "Ortalis columbiana", "Ramphastos ambiguus"]

MAX_POR_AUTOR = 12
MIN_S, MAX_S = 3, 180
# Solo se baja el comienzo: alcanza para varios trozos de 5 s y evita WAV de 50 MB
MAX_BYTES = {".mp3": 2_000_000}
MAX_BYTES_OTROS = 5_000_000


def pedir(params):
    for intento in range(4):
        try:
            r = requests.get(GBIF, params=params, headers=CABECERA, timeout=60)
            r.raise_for_status()
            return r.json()
        except requests.RequestException:
            if intento == 3:
                raise
            time.sleep(2 * (intento + 1))


def buscar(nombre, filtro):
    """Todas las fichas con sonido de una especie (hasta 900)."""
    fichas, inicio = [], 0
    while inicio < 900:
        d = pedir({"datasetKey": XENO_CANTO_AVES, "scientificName": nombre,
                   "mediaType": "Sound", "limit": 300, "offset": inicio, **filtro})
        fichas += d["results"]
        inicio += 300
        if d["endOfRecords"]:
            break
    return fichas


def personas(texto):
    """Nombres sueltos, sin tildes ni signos: "Ana Ruiz & Li Wu" -> {"anaruiz", "liwu"}."""
    t = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower()
    partes = re.split(r"[,;&/|]|\band\b|\by\b|\bwith\b", t)
    return {re.sub(r"[^a-z0-9]", "", p) for p in partes} - {""}


def leer(nombre):
    ruta = DATOS / nombre
    if not ruta.exists():
        return []
    with open(ruta, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def vedados():
    """Autores de las pruebas: ninguno puede entrar al entrenamiento."""
    fuera = set()
    for x in leer("reparto.csv"):
        if x["parte"] != "entrena":
            fuera |= personas(x["autor"])
    for x in leer("calle.csv") + leer("calle_desconocidas.csv"):
        fuera |= personas(x["autor"])
    return fuera


def elegir(especie, nombres, grupo, tope, previas=(), fuera=frozenset(), por_persona=MAX_POR_AUTOR):
    filas = list(previas)
    vistos, por_autor = {f["id"] for f in filas}, Counter(f["autor"] for f in filas)
    for filtro in ({"country": "CO"}, {"continent": "SOUTH_AMERICA"}, {}):
        for nombre in nombres:
            if len(filas) >= tope:
                return filas
            for f in buscar(nombre, filtro):
                rid = f.get("catalogNumber")
                son = next((m for m in f.get("media", [])
                            if m.get("type") == "Sound" and m.get("identifier")), None)
                if not rid or rid in vistos or not son:
                    continue
                seg = re.match(r"(\d+)\s*s", son.get("description") or "")
                seg = int(seg.group(1)) if seg else 0
                autor = (f.get("recordedBy") or son.get("creator") or "").strip()
                if not MIN_S <= seg <= MAX_S or not autor or por_autor[autor] >= por_persona:
                    continue
                if personas(autor) & fuera:
                    continue
                vistos.add(rid)
                por_autor[autor] += 1
                ext = Path(urlsplit(son["identifier"]).path).suffix.lower() or ".mp3"
                filas.append({
                    "id": rid, "especie": especie, "grupo": grupo, "autor": autor,
                    "fecha": (f.get("eventDate") or "")[:10],
                    "pais": f.get("country", ""), "segundos": seg, "tipo": f.get("behavior", ""),
                    "licencia": son.get("license", ""), "url": son["identifier"],
                    "archivo": f"data/audio/{especie.replace(' ', '_')}/{rid}{ext}",
                })
                if len(filas) >= tope:
                    return filas
    return filas


def bajar(fila):
    destino = RAIZ / fila["archivo"]
    if destino.exists():
        return fila, "ya estaba"
    destino.parent.mkdir(parents=True, exist_ok=True)
    parcial = destino.with_name(destino.name + ".parcial")
    error = ""
    for intento in range(3):
        try:
            with requests.get(fila["url"], headers=CABECERA, timeout=60, stream=True) as r:
                r.raise_for_status()
                if "text/html" in r.headers.get("content-type", ""):
                    return fila, "error: llego una pagina web, no un audio"
                limite, bajado = MAX_BYTES.get(destino.suffix, MAX_BYTES_OTROS), 0
                # WAV de calidad muy alta: lo que haga falta para tener 20 s
                total = int(r.headers.get("content-length") or 0)
                limite = max(limite, int(total * min(1, 20 / fila["segundos"])))
                with open(parcial, "wb") as f:
                    for bloque in r.iter_content(1 << 16):
                        f.write(bloque)
                        bajado += len(bloque)
                        if bajado >= limite:
                            break
            parcial.replace(destino)
            time.sleep(0.3)
            return fila, "ok"
        except (requests.RequestException, OSError) as e:
            error = type(e).__name__ + " " + str(getattr(getattr(e, "response", None), "status_code", ""))
            time.sleep(3 * (intento + 1))
    return fila, "error: " + error


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=80, help="grabaciones por especie")
    ap.add_argument("--hilos", type=int, default=4)
    ap.add_argument("--prueba", action="store_true", help="1 audio por especie, sin escribir el manifiesto")
    ap.add_argument("--ampliar", action="store_true", help="suma audios nuevos, solo para entrenar")
    args = ap.parse_args()

    tope, tope_desc = (1, 1) if args.prueba else (args.max, 30)
    trabajos = [(e, n, "entrena", tope) for e, n in ESPECIES.items()]
    trabajos += [(e, [e], "desconocida", tope_desc) for e in DESCONOCIDAS]
    if args.ampliar:
        antes, fuera = leer("manifiesto.csv"), vedados()
        trabajos = [(e, n, g, t if g == "entrena" else 0, [f for f in antes if f["especie"] == e], fuera, 25)
                    for e, n, g, t in trabajos]
    with ThreadPoolExecutor(4) as ex:
        listas = list(ex.map(lambda t: elegir(*t), trabajos))
    for (especie, *_), filas in zip(trabajos, listas):
        print(f"{especie:<26}{len(filas):>4} grabaciones, {len({f['autor'] for f in filas}):>3} autores", flush=True)
    filas = [f for tanda in zip_longest(*listas) for f in tanda if f]

    if not args.prueba:
        DATOS.mkdir(exist_ok=True)
        with open(DATOS / "manifiesto.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=CAMPOS)
            w.writeheader()
            w.writerows(filas)

    inicio, estados = time.time(), Counter()
    with ThreadPoolExecutor(args.hilos) as ex:
        tareas = [ex.submit(bajar, f) for f in filas]
        for i, t in enumerate(as_completed(tareas), 1):
            fila, estado = t.result()
            estados[estado.split(":")[0]] += 1
            if estado.startswith("error"):
                print(f"  {fila['id']} {fila['especie']}: {estado}", flush=True)
            if i % 50 == 0 or i == len(filas):
                print(f"{i}/{len(filas)} en {(time.time() - inicio) / 60:.1f} min {dict(estados)}", flush=True)


if __name__ == "__main__":
    main()
