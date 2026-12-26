"""Arma los datos de la pagina mundial en web/publico/mundo/. Los modelos corren en el navegador.

Deja en web/publico/mundo/:
  especies.json       las 11.131 especies: nombres, familia, UICN y una foto con autor y licencia
  fichas/N.json       el resumen y el canto de cada especie, de a 256. La pagina baja solo el que necesita
  otras.json          como se llama en espanol lo que no es un ave: ranas, insectos, mamiferos, motores
  otras_completo.json lo mismo para lo que solo distingue el motor completo. El navegador lo pide si hace falta
  lugar.onnx, .json   el modelo de lugar de mundo/lugar.py en 16 bits y a que especie corresponde cada salida
  mapa.bin            nuestro mapa de avistamientos, que mundo/lugar.py junta con ese modelo
  calibracion.json    los numeros de la cuenta. Es una copia de mundo/calibracion.json, que escribe mundo/calibrar.py
  ort/                ONNX Runtime Web

El oido (oido.onnx.* y oido.json) lo arma mundo/armar_navegador.py. Despues de cambiarlo, se corre esto otra vez: le agrega a
oido.json todo lo que va con ese modelo y con ningun otro, para que nunca se use uno con los numeros de otro. Lo mismo con ojo.json.
  cuenta              su bloque de calibracion.json
  control             lo que debe dar con una entrada fija, para saber si la GPU de un equipo sirve
  lista               la huella de la lista de especies con la que se armo
  huellas             la de cada parte
Al final pone la huella de todos los archivos de la pagina en servicio.js. Si no se pone, quien ya la tenia sigue viendo la vieja.
Los nombres en espanol, los resumenes y los cantos salen de mundo/datos/fichas.csv (mundo/armar_fichas.py). Si no esta, quedan los
nombres de la lista maestra y nada de lo otro. El mapa sale de mundo/armar_mapa.py.

Uso: python web/construir_mundo.py            unos segundos
     python web/construir_mundo.py --huella   solo pone las huellas. Basta si se cambio un .js, el .html o el .css
     python web/construir_mundo.py --fotos    ademas busca en iNaturalist una foto libre para las especies
                                              cuya foto principal no se puede mostrar (unos 5 minutos)
"""
import argparse
import gzip
import hashlib
import html
import json
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import unicodedata
from collections import Counter
from pathlib import Path

import numpy as np
import onnx
import onnxruntime
import requests

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "mundo"))
from comun import CALCULOS, DATOS, leer, mapa  # noqa: E402
from liviano import a_fp16  # noqa: E402
from lugar import semana  # noqa: E402

ZENODO = RAIZ / "modelos_base" / "zenodo"
GEO = RAIZ / "modelos_base" / "geo" / "geomodel.onnx"
TAXONOMIA = ZENODO / "x_taxonomy" / "BirdNET+_Taxonomy_v0.5-Nov2026.csv"
PUB = RAIZ / "web" / "publico" / "mundo"
LIMITE = 25 * 2**20                 # Cloudflare no acepta archivos mas grandes
TROZO = 256                         # especies por archivo en fichas/
VERSION_ORT = "1.31.1"
ARCHIVOS_ORT = [
    "ort.wasm.min.mjs", "ort-wasm-simd-threaded.mjs", "ort-wasm-simd-threaded.wasm",                 # solo CPU
    "ort.jspi.min.mjs", "ort-wasm-simd-threaded.jspi.mjs", "ort-wasm-simd-threaded.jspi.wasm"]       # con WebGPU
# las fotos con todos los derechos reservados no se muestran
LICENCIAS = {"cc0": "CC0", "pd": "dominio público", "cc-by": "CC BY", "cc-by-nc": "CC BY-NC", "cc-by-sa": "CC BY-SA",
             "cc-by-nc-sa": "CC BY-NC-SA", "cc-by-nd": "CC BY-ND", "cc-by-nc-nd": "CC BY-NC-ND"}
CABECERA = {"User-Agent": "bird-song-student-project/0.2"}
# De donde sale cada resumen: lo que va antes del enlace, el enlace y la licencia
FUENTES = {"Wikipedia en español": ["Texto recortado de", "Wikipedia", "CC BY-SA 4.0"],
           "BirdNET+ (traducción de Wikipedia en inglés)": ["Traducción de BirdNET+ Taxonomy v0.5, de", "Wikipedia en inglés", "CC BY-SA 4.0"],
           "Wikidata": ["Dato de", "Wikidata", "CC0"]}

# Valores de arranque puestos a mano, sin medir. Solo se usan mientras mundo/calibracion.json no traiga ese bloque.
CORTES = {"temperatura": 1.0, "umbral_ave": 0.6, "umbral_quiza": 0.3}
LUGAR = {"lugar_peso": 1.0, "lugar_piso": 1e-4, "lugar_desconocida": 0.02}
CALIBRACION = {
    "sonido": {"ventanas": 12, **LUGAR, "ave_base": 0.0, "ave_pesos": {"mejor": 0.5, "otra": -0.5, "claro": 0.2},
               "umbral_no_ave": 0.1, "sin_lugar": CORTES, "con_lugar": CORTES},
    "foto": {**LUGAR, "ave_base": 0.0, "ave_pesos": {"ave": 1.0, "claro": 0.2},
             "umbral_no_ave": 0.1, "sin_lugar": CORTES, "con_lugar": CORTES},
}

# Lo que mas se cuela en una grabacion, dicho como lo diria la gente. Lo demas sale de la tabla de BirdNET.
COMUNES = {
    "Homo sapiens": "una persona", "Canis familiaris": "un perro", "Canis lupus": "un lobo", "Canis latrans": "un coyote",
    "Felis catus": "un gato", "Bos taurus": "una vaca", "Equus caballus": "un caballo", "Equus asinus": "un burro",
    "Ovis aries": "una oveja", "Capra hircus": "una cabra", "Sus scrofa": "un cerdo", "Rattus norvegicus": "una rata",
    "Sciurus granatensis": "una ardilla", "Alouatta seniculus": "un mono aullador",
    "Gun": "un golpe seco, como un disparo", "Chainsaw": "una motosierra", "Aircraft": "ruido, como el de un avión", "Engine": "un motor",
    "Explosion": "ruido fuerte, como una explosión", "Fire": "ruido, como el del fuego", "Fireworks": "ruido, como de pólvora",
    "Hammer": "golpes, como los de un martillo", "Music": "música", "People music": "música", "Sawing": "un serrucho", "Siren": "una sirena", "Train": "un tren",
}
GRUPOS = {"Amphibia": "una rana o un sapo", "Insecta": "un insecto, como un grillo o una chicharra", "Mammalia": "un mamífero",
          "Reptilia": "un reptil", "Actinopterygii": "un pez", "Arachnida": "una araña", "Chondrichthyes": "una raya o un tiburón",
          "Malacostraca": "un cangrejo", "Human": "una persona", "Music": "música"}
# El motor completo distingue muchos ruidos mas, con nombres en ingles. Se dicen por familia.
RUIDOS = {n: frase for frase, nombres in {
    "una persona": "Burping_and_eructation Chewing_and_mastication Child_speech_and_kid_speaking Chuckle_and_chortle Crying_and_sobbing "
                   "Female_singing Female_speech_and_woman_speaking Finger_snapping Hands Human_group_actions Male_singing "
                   "Male_speech_and_man_speaking Respiratory_sounds",
    "pasos": "Run Walk_and_footsteps",
    "música": "Acoustic_guitar Bass_drum Bass_guitar Bowed_string_instrument Brass_instrument Crash_cymbal Drum_kit Electric_guitar "
              "Keyboard_(musical) Mallet_percussion Marimba_and_xylophone Musical_instrument Plucked_string_instrument "
              "Rattle_(instrument) Scratching_(performance_technique) Snare_drum Strum Wind_instrument_and_woodwind_instrument",
    "un carro o una moto": "Accelerating_and_revving_and_vroom Bus Car Car_passing_by Engine_starting Idling Motor_vehicle_(road) Motorcycle "
                           "Race_car_and_auto_racing Traffic_noise_and_roadway_noise Truck Vehicle",
    "el pito de un carro": "Vehicle_horn_and_car_horn_and_honking", "una lancha": "Boat_and_Water_vehicle",
    "un tren": "Rail_transport Subway_and_metro_and_underground", "un avión": "Fixed-wing_aircraft_and_airplane",
    "lluvia": "Rain Raindrop", "un trueno": "Thunder Thunderstorm", "viento": "Wind Whoosh_and_swoosh_and_swish",
    "agua que corre": "Bathtub_(filling_or_washing) Boiling Drip Fill_(with_liquid) Gurgling Liquid Ocean Pour Sink_(filling_or_washing) "
                      "Splash_and_splatter Stream Toilet_flush Trickle_and_dribble Water Water_tap_and_faucet Waves_and_surf",
    "una campana o un timbre": "Alarm Bicycle_bell Chime Church_bell Doorbell Ringtone Telephone Wind_chime",
    "un perro": "Bark Growling", "un gato": "Hiss Meow Purr", "animales de finca": "Fowl Livestock_and_farm_animals_and_working_animals",
    "otro animal": "Animal Domestic_animals_and_pets",
}.items() for n in nombres.split()}


def guardar(nombre, datos):
    ruta = PUB / nombre
    ruta.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return ruta.stat().st_size


def agregar(nombre, **mas):
    guardar(nombre, json.loads((PUB / nombre).read_text(encoding="utf-8")) | mas)


def nombre_de(texto):
    """'Vencejo Collar Blanco' -> 'Vencejo collar blanco'. Despues de "de" quedan igual: suelen ser lugares o personas."""
    partes = re.sub(r"\s+", " ", texto.replace("\xad", "")).strip().split(" ")
    hasta = next((k for k, w in enumerate(partes) if k and w.lower() in ("de", "del")), len(partes))
    limpio = " ".join([partes[0], *(w.lower() for w in partes[1:hasta]), *partes[hasta:]])
    return limpio[:1].upper() + limpio[1:]


def plano(texto):
    """Sin tildes, mayusculas ni signos, para saber si dos nombres son el mismo."""
    return re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFD", texto).encode("ascii", "ignore").decode().lower()).strip()


def nombrar(aves, fichas):
    """Como se llama cada ave: el nombre que se usa en Colombia, si no el de SEO/BirdLife y si no el de la lista maestra.
    Los que sobran quedan como otros nombres: cada pais le dice distinto y la gente busca por el suyo."""
    for a in aves:
        x, unicos = fichas.get(a["nombre_cientifico"], {}), {}
        for n in (x.get("nombre_co"), x.get("nombre_es"), nombre_de(a["nombre_es"])):
            if n:
                unicos.setdefault(plano(n), n)
        a["nombre"], *a["otros"] = [*unicos.values()] or [""]
    return sum(bool(x["nombre_co"]) for x in fichas.values())


# ---------- fotos
def autor_de(texto):
    """'(c) Ana Ruiz, some rights reserved (CC BY), uploaded by Ana Ruiz' -> 'Ana Ruiz'. Viene en muchos idiomas."""
    t = re.sub(r"\s+", " ", html.unescape(html.unescape(texto))).strip()
    marca = re.search(r"[(（](?:CC |GFDL)[^)）]*[)）]", t) or re.search(r"\([^()]*\)$", t)
    if t.startswith("(c)") or marca:
        t = re.sub(r"^\(c\)\s*", "", t[:marca.start()] if marca else t)
        t = re.sub(r"\s*[,،，][^,،，]*$", "", t)              # quita el "algunos derechos reservados"
    else:                                                     # CC0: "no rights reserved, uploaded by Ana Ruiz"
        t = re.sub(r"^.*?(?:uploaded by|\bpor|\bvon|\bpar|yükleyen:|lähettänyt|על ידי)\s+", "", t)
    t = re.sub(r"\(?\[?(?:mailto:|https?://)\S*[^)]*\)?|^Creator:\s*|^no rights reserved$", "", t).strip(" ,.;")
    return t if len(t) <= 70 else t[:67].rstrip() + "..."


def foto_de(url, licencia, autor):
    """(id, extension, licencia, autor) de una foto de iNaturalist que se puede mostrar, o None."""
    m = re.fullmatch(r"https://inaturalist-open-data\.s3\.amazonaws\.com/photos/(\d+)/\w+\.(\w+)", url)
    return (int(m[1]), m[2], licencia, autor) if m and licencia in LICENCIAS else None


def fotos_libres(ids):
    """Para cada especie, la primera foto con licencia abierta de su ficha en iNaturalist."""
    sale, campos = {}, "(id:!t,taxon_photos:(photo:(id:!t,license_code:!t,attribution_name:!t,attribution:!t,url:!t)))"
    for i in range(0, len(ids), 30):
        for intento in range(6):
            r = requests.get(f"https://api.inaturalist.org/v2/taxa/{','.join(ids[i:i + 30])}", params={"fields": campos},
                             headers=CABECERA, timeout=90)
            if r.status_code != 429:
                break
            time.sleep(30 * (intento + 1))
        r.raise_for_status()
        for t in r.json()["results"]:
            for f in (x["photo"] for x in t.get("taxon_photos", [])):
                foto = foto_de(f.get("url") or "", f.get("license_code") or "",
                               f.get("attribution_name") or autor_de(f.get("attribution") or ""))
                if foto:
                    sale[str(t["id"])] = foto
                    break
        print(f"  fotos libres: {min(i + 30, len(ids))} de {len(ids)} especies revisadas, {len(sale)} encontradas", flush=True)
        time.sleep(3)                                         # iNaturalist pide no pasar de un pedido por segundo
    return sale


def anteriores():
    """Las fotos que ya tenia especies.json, por nombre cientifico."""
    ruta = PUB / "especies.json"
    if not ruta.exists():
        return {}
    d = json.loads(ruta.read_text(encoding="utf-8"))
    return {n: (d["foto"][i], d["extensiones"][d["ext"][i]], d["licencias"][d["lic"][i]][0], d["autores"][d["aut"][i]])
            for i, n in enumerate(d["n"]) if d["foto"][i]}


def especies(buscar, fichas):
    aves, inat = leer(DATOS / "especies_mundo.csv"), {x["inat_id"]: x for x in leer(DATOS / "inat_taxones.csv")}
    assert [int(a["indice"]) for a in aves] == list(range(len(aves)))
    de_colombia = nombrar(aves, fichas)
    fotos, faltan, antes = {}, [], anteriores()
    for i, a in enumerate(aves):
        x = inat.get(a["inat_id"], {})
        f = foto_de(x.get("foto_url", ""), x.get("foto_licencia", ""), autor_de(x.get("foto_autor", "")))
        f = f or antes.get(a["nombre_cientifico"])
        if f:
            fotos[i] = f
        elif a["inat_id"]:
            faltan.append((i, a["inat_id"]))
    if buscar and faltan:
        libres = fotos_libres([t for _, t in faltan])
        fotos |= {i: libres[t] for i, t in faltan if t in libres}

    def indice(valores):
        """Lista sin repetidos y la posicion de cada valor: el archivo pesa mucho menos."""
        unicos = [v for v, _ in Counter(valores).most_common()]
        donde = {v: k for k, v in enumerate(unicos)}
        return unicos, [donde[v] for v in valores]

    vacia = (0, "jpg", "cc0", "")
    filas = [fotos.get(i, vacia) for i in range(len(aves))]
    familias, f = indice([a["familia"] for a in aves])
    uicn, u = indice([a["uicn"] or "NE" for a in aves])
    extensiones, ext = indice([x[1] for x in filas])
    licencias, lic = indice([x[2] for x in filas])
    autores, aut = indice([x[3] for x in filas])
    peso = guardar("especies.json", {
        "fuente": "AviList 2025, CC BY 4.0", "n": [a["nombre_cientifico"] for a in aves], "es": [a["nombre"] for a in aves],
        "otros": ["|".join(a["otros"]) for a in aves],
        "en": [a["nombre_en"] for a in aves], "familias": familias, "f": f, "categorias": uicn, "u": u,
        "extintas": [i for i, a in enumerate(aves) if a["extinta"] != "0"], "trozo": TROZO, "fuentes": list(FUENTES.values()),
        "foto": [x[0] for x in filas], "extensiones": extensiones, "ext": ext,
        "licencias": [[x, LICENCIAS[x]] for x in licencias], "lic": lic, "autores": autores, "aut": aut})
    print(f"especies.json: {len(aves)} especies, {sum(bool(a['nombre']) for a in aves)} con nombre en espanol ({de_colombia} con el de Colombia), "
          f"{len(fotos)} con foto libre, {peso / 1e6:.1f} MB")
    return aves


# ---------- fichas
def trozos(aves, fichas):
    """El resumen y el canto de cada especie, en el orden de la lista maestra. Lo que no tiene fuente no va."""
    destino, filas, orden = PUB / "fichas", [], list(FUENTES)
    for x in (fichas.get(a["nombre_cientifico"], {}) for a in aves):
        fila = {}
        if x.get("resumen_es"):
            assert x["fuente_resumen"] in FUENTES, f"falta decir en FUENTES como se da el credito de {x['fuente_resumen']!r}"
            fila |= {"texto": x["resumen_es"], "fuente": orden.index(x["fuente_resumen"]), "enlace": x["resumen_url"]}
        if x.get("canto_url"):
            fila["canto"] = {c: x[f"canto_{c}"] for c in ("url", "pagina", "autor", "licencia", "tipo")}
        enlaces = [fila.get("enlace"), *(fila.get("canto", {}).get(c) for c in ("url", "pagina"))]
        assert all(u is None or u.startswith("https://") for u in enlaces), f"enlace raro en {x['nombre_cientifico']}: {enlaces}"
        filas.append(fila)
    destino.mkdir(exist_ok=True)
    pesos = [guardar(f"fichas/{k // TROZO}.json", filas[k:k + TROZO]) for k in range(0, len(filas), TROZO)]
    for p in destino.glob("*.json"):
        if int(p.stem) >= len(pesos):
            p.unlink()
    print(f"fichas/: {sum('texto' in f for f in filas)} resumenes y {sum('canto' in f for f in filas)} cantos en {len(pesos)} archivos "
          f"de {max(pesos) / 1e3:.0f} kB o menos")


# ---------- lo que no es un ave
def otras(nombres, tabla, destino):
    generos = {n.split()[0]: x["taxon_group"] for n, x in tabla.items() if x["taxon_group"] in GRUPOS}
    sale = {}
    for n in nombres:
        x = tabla.get(n, {})
        propio = next((x[c] for c in ("common_name_es", "common_name_es_EC", "common_name_es_MX", "common_name_es_ES")
                       if x.get(c) and x[c].lower() not in (n.lower(), x.get("common_name_en", "").lower())), "")
        if n in COMUNES:
            sale[n] = [COMUNES[n]]
        elif n in RUIDOS or x.get("taxon_group") in ("Human", "Music"):
            sale[n] = [RUIDOS.get(n) or GRUPOS[x["taxon_group"]]]
        elif grupo := GRUPOS.get(x.get("taxon_group") or generos.get(n.split()[0])):
            propio = nombre_de(propio)
            sale[n] = [grupo, propio[:1].lower() + propio[1:]]
        elif re.fullmatch(r"[A-Z][a-z]+( '?[a-z-]+'?)+", n):
            sale[n] = ["otro animal", ""]
        else:
            sale[n] = ["un ruido de la casa o de la calle"]
    peso = guardar(destino, sale)
    print(f"{destino}: {len(sale)} sonidos que no son aves, {sum(len(v) == 1 or bool(v[1]) for v in sale.values())} con "
          f"nombre propio en espanol, {peso / 1e3:.0f} kB. {dict(Counter(v[0] for v in sale.values()).most_common(4))}")


# ---------- lugar
def mapa_propio():
    """Nuestro mapa (mundo/armar_mapa.py), para que la pagina haga la misma cuenta que mundo/lugar.py. Va entero porque si la
    pagina pidiera solo un pedazo se sabria donde esta la persona. Va comprimido con gzip y trae, seguidos:
      cuantas especies hay en cada cuadro de 1 grado, 180 filas desde el polo sur por 360 columnas (16 bits)
      cada especie, como el salto desde la anterior del mismo cuadro: todos los bytes bajos y luego todos los altos
      que tan probable es verla ahi, de 0 a 255"""
    with np.load(CALCULOS / "mapa_propio.npz") as z:
        inicio, especie, valor = z["inicio"], z["especie"].astype(np.int64), z["valor"]
    cuantas = np.diff(inicio)
    primera = inicio[:-1][cuantas > 0]
    salto = np.diff(especie, prepend=0)
    salto[primera] = especie[primera]
    assert len(cuantas) == 180 * 360 and cuantas.max() < 2**16 and salto.min() >= 0
    print(f"mapa.bin: {len(set(especie.tolist()))} especies en {len(primera)} cuadros de 1 grado")
    return gzip.compress(b"".join([
        cuantas.astype("<u2").tobytes(), (salto & 255).astype(np.uint8).tobytes(), (salto >> 8).astype(np.uint8).tobytes(),
        np.round(valor * 255).astype(np.uint8).tobytes()]), 9, mtime=0)


def lugar(aves):
    """El modelo y el cruce de mundo/lugar.py, con los pesos en 16 bits."""
    red = a_fp16(onnx.load(GEO))
    entra, sale = red.graph.input[0].name, red.graph.output[0].name
    clases, (salidas, especies) = np.full(red.graph.output[0].type.tensor_type.shape.dim[1].dim_value, -1), mapa("geo")
    clases[salidas] = especies
    modelo, propio = red.SerializeToString(), mapa_propio()
    (PUB / "lugar.onnx").write_bytes(modelo)
    (PUB / "mapa.bin").write_bytes(propio)
    # red: hasta donde va el modelo cuando se juntan las partes. Lo que sigue es el mapa
    guardar("lugar.json", {"partes": ["lugar.onnx", "mapa.bin"], "bytes": len(modelo) + len(propio), "red": len(modelo),
                           "entrada": entra, "salida": sale, "clases": clases.tolist()})
    s = onnxruntime.InferenceSession(modelo, providers=["CPUExecutionProvider"])
    p = s.run(None, {entra: np.array([[4.71, -74.07, semana("2026-12-24")]], np.float32)})[0][0]
    mejores = [aves[clases[k]]["nombre"] for k in np.argsort(-p) if clases[k] >= 0][:8]
    print(f"lugar.onnx: {len(modelo) / 1e6:.1f} MB, {len(set(especies.tolist()))} especies. mapa.bin: {len(propio) / 1e6:.1f} MB")
    print(f"  Bogota en diciembre: {', '.join(mejores)}")


# ---------- control
def sonido_fijo(n):
    """Un silbido que sube y un ruido suave. La pagina arma el mismo sonido con la misma cuenta."""
    t = np.arange(n) / 32000
    ruido, s = np.empty(n), 12345
    for i in range(n):
        s = (s * 1103515245 + 12345) & 0xFFFFFFFF
        ruido[i] = (s >> 16) / 32768 - 1
    y = 0.45 * np.sin(2 * np.pi * (2000 * t + 300 * t * t)) * (0.5 - 0.5 * np.cos(2 * np.pi * 3 * t)) + 0.02 * ruido
    return y.astype(np.float32)[None]


def foto_fija(lado):
    """Ondas de color de -1 a 1, sin ninguna foto de por medio."""
    y, x = np.mgrid[0:lado, 0:lado] / lado
    return np.stack([np.sin(2 * np.pi * (a * x + b * y)) for a, b in ((3, 1), (1, 4), (5, 2))]).astype(np.float32)[None]


def control(cual):
    """Lo que da el modelo en la CPU de este equipo con una entrada fija."""
    ruta = PUB / f"{cual}.json"
    (PUB / f"{cual}_control.json").unlink(missing_ok=True)        # antes iba aparte
    if not ruta.exists():
        return None
    d = json.loads(ruta.read_text(encoding="utf-8"))
    b = b"".join((PUB / p).read_bytes() for p in d["partes"])
    assert len(b) == d["bytes"], f"{cual}: las partes suman {len(b)} y el json dice {d['bytes']}"
    o = onnxruntime.SessionOptions()
    o.intra_op_num_threads = 2
    s = onnxruntime.InferenceSession(b, o, providers=["CPUExecutionProvider"])
    x = sonido_fijo(d["muestras"]) if cual == "oido" else foto_fija(d["lado"])
    sal = s.run(["logits"], {s.get_inputs()[0].name: x})[0][0]
    k = sorted({*np.linspace(0, len(sal) - 1, 40).astype(int).tolist(), *np.argsort(-sal)[:10].tolist()})
    agregar(ruta.name, control={"salidas": k, "logits": [round(float(sal[i]), 4) for i in k]})
    print(f"{cual}: {len(b) / 1e6:.1f} MB en {len(d['partes'])} partes, {len(d['especies'])} especies")
    return d


# ---------- la cuenta
def calibracion():
    ruta = RAIZ / "mundo" / "calibracion.json"
    medida = json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}
    faltan = [k for k in CALIBRACION if k not in medida]
    for bloque, cual in (("sonido", "oido"), ("foto", "ojo")):
        if bloque in medida and (PUB / f"{cual}.json").exists():
            va, medido = json.loads((PUB / f"{cual}.json").read_text(encoding="utf-8")).get("cabeza"), medida[bloque].get("cabeza")
            assert va == medido, f"{cual}.json lleva la cabeza {va} y la calibracion es de {medido}: falta armar el modelo de la pagina o calibrar"
    # para que la pagina cuente que tan seguido acierta: el examen, con cada especie pesando igual y con el lugar puesto
    examen = {k: RAIZ / "mundo" / "resultados" / f"{k}.json" for k in ("sonido", "foto")}
    if all(p.exists() for p in examen.values()):
        r = {k: json.loads(p.read_text(encoding="utf-8")) for k, p in examen.items()}
        medida["examen"] = {k: round(x.get("parejo", x)["con_lugar"]["por_especie"], 3) for k, x in r.items()}
        cuenta = RAIZ / "mundo" / "resultados" / "especies.json"      # y cuantas especies distintas ha acertado: mundo/contar_especies.py
        if cuenta.exists():
            medida["examen"]["especies"] = json.loads(cuenta.read_text(encoding="utf-8"))["mundo"]["canto o foto, pagina"]["una vez"]
    todo = CALIBRACION | medida | ({"provisional": faltan} if faltan else {})
    guardar("calibracion.json", todo)
    for bloque, cual in (("sonido", "oido"), ("foto", "ojo")):
        if (PUB / f"{cual}.json").exists():
            agregar(f"{cual}.json", cuenta=todo[bloque])
    print(f"OJO: calibracion.json queda con valores de arranque, sin medir, en: {', '.join(faltan)}" if faltan
          else "calibracion.json: la de mundo/calibracion.json")


# ---------- ONNX Runtime
def ort():
    destino = PUB / "ort"
    marca = destino / "version.json"
    if not (marca.exists() and json.loads(marca.read_text())["version"] == VERSION_ORT and all((destino / n).exists() for n in ARCHIVOS_ORT)):
        destino.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as t:
            npm = shutil.which("npm.cmd") or shutil.which("npm")
            subprocess.run([npm, "pack", f"onnxruntime-web@{VERSION_ORT}"], cwd=t, check=True, capture_output=True)
            with tarfile.open(next(Path(t).glob("*.tgz"))) as z:
                for n in ARCHIVOS_ORT:
                    (destino / n).write_bytes(z.extractfile(f"package/dist/{n}").read())
    pesos = {n: (destino / n).stat().st_size for n in ARCHIVOS_ORT}
    marca.write_text(json.dumps({"version": VERSION_ORT, "archivos": pesos}))
    print(f"ort/: ONNX Runtime Web {VERSION_ORT}, {sum(pesos.values()) / 1e6:.0f} MB")


# ---------- huellas
def huella(b):
    """La misma cuenta de trabajador.js, que con ella sabe si un archivo llego bien y si es el que va."""
    return hashlib.sha256(b).hexdigest()[:12]


def de_la_pagina():
    """Lo que servicio.js guarda junto: los archivos que tienen que estar y los que quiza no."""
    return [json.loads(f"[{x}]") for x in re.findall(r"const (?:PAGINA|QUIZA) = \[(.*?)\]", (PUB / "servicio.js").read_text(encoding="utf-8"), re.S)]


def sellos():
    """Como debe quedar cada archivo que lleva huellas: {nombre: contenido}."""
    sale = {}

    def lee(nombre):
        return sale[nombre] if nombre in sale else (PUB / nombre).read_bytes()

    def sumar(nombre, **mas):
        sale[nombre] = json.dumps(json.loads(lee(nombre)) | mas, ensure_ascii=False, separators=(",", ":")).encode()

    def poner(nombre, constante, valor):
        sale[nombre], veces = re.subn(rf'(const {constante} = ")[^"]*'.encode(), rf"\g<1>{valor}".encode(), lee(nombre))
        assert veces == 1, f"{nombre}: no encuentro {constante}"

    lista = huella("\n".join(json.loads(lee("especies.json"))["n"]).encode())
    poner("trabajador.js", "LISTA", lista)
    for nombre in ("oido.json", "ojo.json", "lugar.json"):
        if (PUB / nombre).exists():
            sumar(nombre, lista=lista, huellas=[huella(lee(p)) for p in json.loads(lee(nombre))["partes"]])
    sumar("ort/version.json", huellas={n: huella(lee(f"ort/{n}")) for n in ARCHIVOS_ORT if n.endswith(".wasm")})
    # la de la pagina va de ultima, porque cuenta tambien lo de arriba. Con los saltos de linea parejos: git los cambia en Windows
    pagina, quiza = de_la_pagina()
    nombres = ["index.html" if n == "./" else n for n in pagina] + [n for n in quiza if (PUB / n).exists()]
    poner("servicio.js", "CAJA", "quien-canta-pagina-" + huella(" ".join(n + huella(lee(n).replace(b"\r\n", b"\n")) for n in nombres).encode()))
    return sale


def sellar():
    for nombre, b in sellos().items():
        if (PUB / nombre).read_bytes() != b:
            (PUB / nombre).write_bytes(b)
            print(f"{nombre}: huella nueva")
    for cual in ("oido", "ojo"):
        ruta = PUB / f"{cual}.json"
        faltan = {"control", "cuenta"} - json.loads(ruta.read_text(encoding="utf-8")).keys() if ruta.exists() else ()
        if faltan:
            print(f"OJO: a {ruta.name} le falta {' y '.join(sorted(faltan))}. Corre esto completo, sin --huella")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fotos", action="store_true", help="busca en iNaturalist las fotos libres que falten")
    ap.add_argument("--huella", action="store_true", help="solo pone las huellas, sin rehacer los datos")
    args = ap.parse_args()
    if args.huella:
        return sellar()
    PUB.mkdir(parents=True, exist_ok=True)
    fichas = {x["nombre_cientifico"]: x for x in leer(DATOS / "fichas.csv")} if (DATOS / "fichas.csv").exists() else {}
    aves = especies(args.fotos, fichas)
    trozos(aves, fichas)
    lugar(aves)
    oido = control("oido")
    if oido:
        otras(oido["otras"], {x["scientific_name"]: x for x in leer(ZENODO / "labels.csv")}, "otras.json")
        todas = [x["etiqueta"] for x in leer(DATOS / "etiquetas_birdnet_fuente.csv") if x["ave"] != "1"]
        otras(sorted({*todas} - {*oido["otras"]}), {x["scientific_name"]: x for x in leer(TAXONOMIA)}, "otras_completo.json")
    else:
        print("falta oido.json: corre antes mundo/armar_navegador.py")
    if not control("ojo"):
        print("ojo.json todavia no esta: la pagina dira que la foto llega pronto")
    calibracion()
    shutil.copy(ZENODO / "MODEL_LICENSE.txt", PUB / "licencia_birdnet.txt")
    ort()
    sellar()
    archivos = [p for p in PUB.rglob("*") if p.is_file()]
    pesados = [f"{p.relative_to(PUB)} {p.stat().st_size / 2**20:.1f} MB" for p in archivos if p.stat().st_size > LIMITE]
    assert not pesados, f"Cloudflare no acepta archivos de mas de 25 MB: {pesados}"
    mayor = max(archivos, key=lambda p: p.stat().st_size)
    print(f"listo: {len(archivos)} archivos, {sum(p.stat().st_size for p in archivos) / 1e6:.0f} MB. "
          f"El mas pesado es {mayor.name}, {mayor.stat().st_size / 2**20:.1f} de 25 MB")


if __name__ == "__main__":
    main()
