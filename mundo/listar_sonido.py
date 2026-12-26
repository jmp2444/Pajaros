"""Lista los cantos para medir el modelo mundial con grabaciones que los modelos base no pudieron oir.

BirdNET 3.0.1 oyo datos hasta el 17 de marzo de 2026 (Macaulay), el 12 de enero (iNaturalist) y el 6 de
enero (Xeno-canto). Perch 2 es de agosto de 2025. Aqui solo entran grabaciones HECHAS desde el 1 de abril de 2026.

Fuentes: Xeno-canto por GBIF y iNaturalist (grado de investigacion), las dos con licencia Creative Commons.
Reparto por AUTOR, no por grabacion: cada persona queda en "ajuste" o en "examen", nunca en los dos.
Ajuste sirve para escoger y calibrar. El examen se mira una sola vez.

  python mundo/listar_sonido.py xeno     -> mundo/datos/crudo/xeno.csv   (1 minuto)
  python mundo/listar_sonido.py inat     -> mundo/datos/crudo/inat.csv   (unos 15 minutos)
  python mundo/listar_sonido.py sortear  -> mundo/datos/prueba_sonido.csv
"""
import argparse
import csv
import hashlib
import random
import re
import time
import unicodedata
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

DATOS = Path(__file__).resolve().parent / "datos"
CRUDO = DATOS / "crudo"
CABECERA = {"User-Agent": "bird-song-student-project/0.2"}
DESDE, HASTA = "2026-04-01", "2026-12-31"
XENO = "b1047888-ae52-4179-9dd5-5448ea342a24"
LICENCIAS = "cc0,cc-by,cc-by-nc,cc-by-sa,cc-by-nc-sa"
CAMPOS = ["id", "fuente", "especie_fuente", "inat_taxon", "autor", "fecha", "lat", "lon", "pais", "segundos",
          "tipo", "fondo", "licencia", "url", "pagina"]
POR_ESPECIE = 3          # grabaciones por especie en cada parte
SEMILLA = 42


def pedir(url, params, intentos=6):
    for k in range(intentos):
        try:
            r = requests.get(url, params=params, headers=CABECERA, timeout=90)
            if r.status_code == 429:
                time.sleep(20 * (k + 1))
                continue
            r.raise_for_status()
            return r.json()
        except requests.RequestException:
            if k == intentos - 1:
                raise
            time.sleep(4 * (k + 1))


def guardar(ruta, filas, campos=CAMPOS):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos, extrasaction="ignore")
        w.writeheader()
        w.writerows(filas)


def persona(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


def xeno():
    base = {"datasetKey": XENO, "mediaType": "Sound", "eventDate": f"{DESDE},{HASTA}", "limit": 300}
    url = "https://api.gbif.org/v1/occurrence/search"
    total = pedir(url, base | {"limit": 0})["count"]

    def pagina(i):
        filas = []
        for f in pedir(url, base | {"offset": i})["results"]:
            son = next((m for m in f.get("media", []) if m.get("type") == "Sound" and m.get("identifier")), None)
            if not son or not f.get("species"):
                continue
            seg = re.match(r"(\d+)\s*s", son.get("description") or "")
            filas.append({
                "id": f"XC{f.get('catalogNumber', '').removeprefix('XC')}", "fuente": "xeno-canto",
                "especie_fuente": f["species"], "inat_taxon": "",
                "autor": (f.get("recordedBy") or son.get("creator") or "").strip(),
                "fecha": (f.get("eventDate") or "")[:10], "lat": f.get("decimalLatitude", ""),
                "lon": f.get("decimalLongitude", ""), "pais": f.get("countryCode", ""),
                "segundos": seg.group(1) if seg else "", "tipo": f.get("behavior", ""),
                "fondo": (f.get("associatedTaxa") or "").removeprefix("has background sounds: "),
                "licencia": son.get("license", ""), "url": son["identifier"],
                "pagina": son.get("references") or f.get("references", "")})
        return filas

    filas, inicio = [], time.time()
    with ThreadPoolExecutor(6) as ex:
        for k, t in enumerate(ex.map(pagina, range(0, total, 300)), 1):
            filas += t
            if k % 20 == 0:
                print(f"{len(filas)} de {total} en {time.time() - inicio:.0f} s", flush=True)
    unicas = list({x["id"]: x for x in filas}.values())
    guardar(CRUDO / "xeno.csv", unicas)
    print(f"xeno-canto: {total} en GBIF, {len(unicas)} con sonido, {len({x['especie_fuente'] for x in unicas})} especies")


def inat():
    ultimo, filas, inicio = 0, [], time.time()
    campos = ("(id:!t,observed_on:!t,location:!t,obscured:!t,taxon:(id:!t,name:!t,rank:!t),user:(id:!t,login:!t),"
              "sounds:(id:!t,file_url:!t,license_code:!t,attribution:!t))")
    while True:
        d = pedir("https://api.inaturalist.org/v2/observations", {
            "iconic_taxa": "Aves", "sounds": "true", "quality_grade": "research", "sound_license": LICENCIAS,
            "d1": DESDE, "d2": HASTA, "per_page": 200, "order_by": "id", "order": "asc", "id_above": ultimo,
            "fields": campos})
        if not d["results"]:
            break
        for o in d["results"]:
            son = next((s for s in o.get("sounds", []) if s.get("file_url") and s.get("license_code")), None)
            if not son or o["taxon"]["rank"] not in ("species", "subspecies"):
                continue
            lat, lon = (o.get("location") or ",").split(",")[:2]
            filas.append({
                "id": f"IN{son['id']}", "fuente": "inaturalist",
                "especie_fuente": " ".join(o["taxon"]["name"].split()[:2]),
                "inat_taxon": o["taxon"]["id"], "autor": o["user"]["login"], "fecha": o.get("observed_on", ""),
                "lat": lat, "lon": lon, "pais": "", "segundos": "", "tipo": "", "fondo": "",
                "licencia": son["license_code"], "url": son["file_url"],
                "pagina": f"https://www.inaturalist.org/observations/{o['id']}"})
        ultimo = d["results"][-1]["id"]
        if len(filas) // 200 % 25 == 0:
            print(f"{len(filas)} en {(time.time() - inicio) / 60:.1f} min, quedan {d['total_results']}", flush=True)
            guardar(CRUDO / "inat.csv", filas)
        time.sleep(0.6)
    guardar(CRUDO / "inat.csv", filas)
    print(f"LISTO inaturalist: {len(filas)} cantos, {len({x['especie_fuente'] for x in filas})} especies")


def parte_de(autor):
    """La mitad de las personas va a ajuste y la otra a examen, siempre igual para la misma persona."""
    return "ajuste" if hashlib.sha256(f"sonido-{persona(autor)}".encode()).digest()[0] % 2 else "examen"


def leer(ruta):
    with open(ruta, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def sortear():
    from lista_maestra import AviList
    avi = AviList(DATOS.parent.parent / "modelos_base" / "avilist" / "avilist_2025.rda")
    nombres = [e["Scientific_name"] for e in avi.especies]
    pareja = {}
    for t in ("birdnet_fuente", "geo", "perch", "inat"):
        pareja |= {x["etiqueta"]: x["especie"] for x in leer(DATOS / f"etiquetas_{t}.csv") if x["especie"]}

    def especie_de(n):
        if n not in pareja:
            i, _ = avi.buscar(n)
            pareja[n] = nombres[i] if i >= 0 else ""
        return pareja[n]

    # las grabaciones que ya uso el proyecto no vuelven a entrar
    usados = {persona(x["autor"]) + x["fecha"] for x in leer(DATOS.parent.parent / "data" / "manifiesto.csv")}
    grupos, fuera, sin_pareja, vistos = defaultdict(list), Counter(), Counter(), set()
    for x in leer(CRUDO / "xeno.csv") + leer(CRUDO / "inat.csv"):
        n = x["especie_fuente"]
        especie = especie_de(n)
        seg = int(x["segundos"] or 0)
        if not especie:
            fuera["especie sin pareja en AviList"] += 1
            sin_pareja[n] += 1
        elif not x["autor"] or not x["fecha"] >= DESDE:
            fuera["sin autor o sin fecha"] += 1
        elif x["segundos"] and not 3 <= seg <= 600:
            fuera["muy corta o muy larga"] += 1
        elif persona(x["autor"]) + x["fecha"] in usados:
            fuera["ya usada en el proyecto"] += 1
        elif (clave := (especie, persona(x["autor"]), x["fecha"], x["lat"][:6], x["lon"][:6])) in vistos:
            fuera["misma persona, dia, sitio y especie"] += 1
        else:
            vistos.add(clave)
            grupos[especie, parte_de(x["autor"])].append(x | {"especie": especie})
    azar, elegidas = random.Random(SEMILLA), []
    for (especie, parte), filas in sorted(grupos.items()):
        azar.shuffle(filas)
        por_autor, quedan = Counter(), []
        for x in filas:                       # primero una por persona; si no alcanza, se repite persona
            por_autor[x["autor"]] += 1
            quedan.append((por_autor[x["autor"]], len(quedan), x))
        elegidas += [x | {"parte": parte} for _, _, x in sorted(quedan, key=lambda t: t[:2])[:POR_ESPECIE]]
    guardar(DATOS / "prueba_sonido.csv", elegidas, ["parte", "especie", *CAMPOS])
    print("fuera:", dict(fuera), "| sin pareja:", sin_pareja.most_common(8))
    for p in ("ajuste", "examen"):
        f = [x for x in elegidas if x["parte"] == p]
        print(f"{p}: {len(f)} cantos, {len({x['especie'] for x in f})} especies, "
              f"{len({x['autor'] for x in f})} autores, {dict(Counter(x['fuente'] for x in f))}")
    print("especies en total:", len({x["especie"] for x in elegidas}))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("paso", choices=["xeno", "inat", "sortear"])
    globals()[ap.parse_args().paso]()
