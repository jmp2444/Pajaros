"""Saca del catalogo abierto de iNaturalist las fotos para entrenar, ajustar y examinar, y donde vive cada ave.

El ajuste y el examen solo usan fotos TOMADAS desde el 1 de marzo de 2026. El reparto es por PERSONA: quien esta en el
examen no entrena. La red de fotos (mundo/ojo.py) se publico el 31 de julio de 2026: el informe del examen cuenta aparte
las fotos tomadas desde agosto, que esa red no pudo ver de ninguna manera.

  python mundo/listar_fotos.py observaciones   recorre las observaciones (unos 3 minutos)
      -> calculos/obs.parquet      candidatas por especie
      -> calculos/lugares.parquet  cuantas veces se vio cada especie en cada celda de 1 grado y cada mes, antes del corte
  python mundo/listar_fotos.py fotos           les busca la foto y la licencia (unos 5 minutos)
  python mundo/listar_fotos.py sortear
      -> mundo/datos/fotos_mundo.csv.gz   entrena (hasta 16 por especie), ajuste y examen
      -> mundo/datos/fotos_extra.csv.gz   mas fotos de entrenamiento, de la 17 a la 100 de cada especie
  python mundo/listar_fotos.py raras
      -> mundo/datos/fotos_raras.csv.gz   segundo examen: hasta 3 fotos de las especies que el primero no alcanza a tocar.
         Aqui la persona puede entrenar con otras especies, pero con ninguna otra foto de esa (limpieza.sin_repetir)
  python mundo/listar_fotos.py unicas          va despues de listar_commons.py, y antes de contestar ningun examen
      -> mundo/datos/fotos_unicas.csv.gz  mas fotos de las especies que tienen menos de 12. De algunas vivas las unicas fotos libres son de
         alguien que el sorteo dejo en el examen o en el ajuste: esa persona sale de ahi y pasa a entrenar
      -> mundo/datos/pasan_a_entrenar.csv quienes son. Sus fotos de examen y de ajuste salen de fotos_mundo.csv.gz
"""
import argparse
import csv
import gzip
import time
from collections import Counter, defaultdict

import isal.igzip
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as cuenta
import pyarrow.csv as pc
import pyarrow.parquet as pq

from comun import BASE, CALCULOS, DATOS, aves, leer
from fotos import leer_lista

CATALOGO = BASE / "inat_catalogo"
CORTE = "2026-03-01"
LIBRES = {"CC0", "PD", "PDM", "CC-BY", "CC-BY-NC", "CC-BY-SA", "CC-BY-NC-SA"}
# cuantas observaciones guardar por especie antes de sortear
CANDIDATAS_ANTES, CANDIDATAS_DESPUES = 260, 160
ENTRENA, AJUSTE, EXAMEN = 16, 2, 3
EXTRA = 100               # tope de fotos por especie para el ojo del navegador, que es rapido de entrenar
SEMILLA = 42


def taxones():
    """id de iNaturalist (especie o subespecie) -> numero de especie en AviList."""
    de = {int(x["salida"]): int(x["avilist"]) for x in leer(DATOS / "etiquetas_inat.csv") if x["especie"]}
    sale = dict(de)
    with isal.igzip.open(CATALOGO / "taxa.csv.gz", "rt", encoding="utf-8") as f:
        for x in csv.DictReader(f, delimiter="\t"):
            if "/3/" in x["ancestry"] and float(x["rank_level"]) < 10:
                madre = next((int(a) for a in reversed(x["ancestry"].split("/")) if int(a) in de), None)
                if madre:
                    sale[int(x["taxon_id"])] = de[madre]
    return sale


def bloques(archivo, columnas, tipos):
    lector = pc.open_csv(isal.igzip.open(CATALOGO / archivo, "rb"), read_options=pc.ReadOptions(block_size=48 << 20),
                         parse_options=pc.ParseOptions(delimiter="\t", quote_char=False),
                         convert_options=pc.ConvertOptions(include_columns=columnas, column_types=tipos,
                                                           strings_can_be_null=True))
    yield from lector


HEXA = np.zeros(256, np.uint8)
for _i, _c in enumerate("0123456789abcdef"):
    HEXA[ord(_c)] = _i
CIFRAS = np.array([*range(8), *range(9, 13), *range(14, 18)])


def clave(col):
    """uuid -> 64 bits. Son aleatorios, asi que sirven a la vez de llave y de sorteo."""
    if isinstance(col, pa.ChunkedArray):
        col = col.combine_chunks()
    if not len(col):
        return np.zeros(0, np.uint64)
    largo = np.frombuffer(col.buffers()[1], np.int32)[col.offset:col.offset + len(col) + 1]
    letras = np.frombuffer(col.buffers()[2], np.uint8)[largo[0]:largo[-1]].reshape(len(col), 36)
    d = HEXA[letras[:, CIFRAS]]
    return ((d[:, ::2] << 4) | d[:, 1::2]).copy().view(">u8").ravel().astype(np.uint64)


def azar_de(llave):
    """El sorteo usa el propio uuid: siempre salen las mismas."""
    return (llave >> np.uint64(32)).astype(np.float64) / 2**32


def observaciones():
    tax = taxones()
    mayor = max(tax) + 1
    a_especie = np.full(mayor, -1, np.int32)
    for k, v in tax.items():
        a_especie[k] = v
    total = np.zeros(len(aves()))
    obs = {int(x["inat_id"]): int(x["observaciones"]) for x in leer(DATOS / "inat_taxones.csv")}
    for x in leer(DATOS / "etiquetas_inat.csv"):
        if x["especie"]:
            total[int(x["avilist"])] += obs[int(x["salida"])]
    p_antes = np.minimum(1, CANDIDATAS_ANTES / np.maximum(total * 0.6, 1))
    p_despues = np.minimum(1, CANDIDATAS_DESPUES / np.maximum(total * 0.08, 1))
    print(f"{len(tax)} taxones de aves", flush=True)

    partes, inicio, leidas, de_aves = [], time.time(), 0, 0
    llaves_lugar, cuantas_lugar = [], []
    corte = np.datetime64(CORTE).astype("datetime64[D]").astype(np.int32)

    def juntar():
        """Suma las celdas acumuladas, para que la memoria no crezca."""
        ll, inv = np.unique(np.concatenate(llaves_lugar), return_inverse=True)
        n = np.bincount(inv, np.concatenate(cuantas_lugar)).astype(np.int64)
        llaves_lugar[:], cuantas_lugar[:] = [ll], [n]

    columnas = ["observation_uuid", "observer_id", "latitude", "longitude", "taxon_id", "quality_grade", "observed_on"]
    tipos = {"observation_uuid": pa.string(), "observer_id": pa.int64(), "latitude": pa.float32(),
             "longitude": pa.float32(), "taxon_id": pa.int64(), "quality_grade": pa.string(), "observed_on": pa.date32()}
    for k, b in enumerate(bloques("observations.csv.gz", columnas, tipos), 1):
        leidas += len(b)
        t = b.column("taxon_id").fill_null(0).to_numpy(zero_copy_only=False)
        esp = np.where((t > 0) & (t < mayor), a_especie[np.clip(t, 0, mayor - 1)], -1)
        grado = cuenta.fill_null(cuenta.equal(b.column("quality_grade"), "research"), False)
        completa = cuenta.and_(cuenta.is_valid(b.column("observed_on")),
                               cuenta.and_(cuenta.is_valid(b.column("latitude")), cuenta.is_valid(b.column("longitude"))))
        buena = (esp >= 0) & cuenta.and_(grado, completa).to_numpy(zero_copy_only=False)
        if not buena.any():
            continue
        b, esp = b.filter(pa.array(buena)), esp[buena].astype(np.int64)
        de_aves += len(b)
        dia = b.column("observed_on").cast(pa.int32()).to_numpy()
        lat, lon = b.column("latitude").to_numpy(), b.column("longitude").to_numpy()
        celda = (np.clip(np.floor(lat) + 90, 0, 179) * 360 + np.clip(np.floor(lon) + 180, 0, 359)).astype(np.int64)
        mes = dia.astype("datetime64[D]").astype("datetime64[M]").astype(np.int64) % 12
        # llave: especie, celda y mes en un solo entero. Solo lo visto antes del corte: si contara lo nuevo,
        # las fotos y los cantos del examen se colarian en el mapa.
        u, c = np.unique((esp * 64800 * 12 + celda * 12 + mes)[dia < corte], return_counts=True)
        llaves_lugar.append(u)
        cuantas_lugar.append(c)
        ll, nueva = clave(b.column("observation_uuid")), dia >= corte
        queda = azar_de(ll) < np.where(nueva, p_despues[esp], p_antes[esp])
        if queda.any():
            partes.append(pa.table({
                "llave": ll[queda], "persona": b.column("observer_id").to_numpy()[queda],
                "especie": esp[queda].astype(np.int32), "lat": lat[queda], "lon": lon[queda],
                "fecha": dia[queda], "nueva": nueva[queda]}))
        if k % 100 == 0:
            juntar()
            print(f"{leidas / 1e6:.0f} M leidas, {de_aves / 1e6:.1f} M de aves, {(time.time() - inicio) / 60:.1f} min", flush=True)
    CALCULOS.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.concat_tables(partes), CALCULOS / "obs.parquet")
    juntar()
    ll, n = llaves_lugar[0], cuantas_lugar[0]
    pq.write_table(pa.table({"especie": (ll // (64800 * 12)).astype(np.int32), "celda": (ll // 12 % 64800).astype(np.int32),
                             "mes": (ll % 12).astype(np.int8), "n": n.astype(np.int32)}), CALCULOS / "lugares.parquet")
    print(f"LISTO: {leidas / 1e6:.0f} M observaciones, {de_aves / 1e6:.1f} M de aves de grado investigacion, "
          f"{sum(len(p) for p in partes)} candidatas, {len(ll)} combinaciones de especie, celda y mes")


def fotos():
    obs = pq.read_table(CALCULOS / "obs.parquet", columns=["llave", "especie"])
    llaves = np.sort(obs["llave"].to_numpy())
    cuantas = np.bincount(obs["especie"].to_numpy(), minlength=len(aves()))
    raras = np.sort(obs["llave"].to_numpy()[cuantas[obs["especie"].to_numpy()] < 40])
    columnas = ["photo_id", "observation_uuid", "extension", "license", "position"]
    tipos = {"photo_id": pa.int64(), "observation_uuid": pa.string(), "extension": pa.string(),
             "license": pa.string(), "position": pa.int32()}
    partes, inicio, leidas = [], time.time(), 0
    for k, b in enumerate(bloques("photos.csv.gz", columnas, tipos), 1):
        leidas += len(b)
        pos = b.column("position").fill_null(0).to_numpy(zero_copy_only=False)
        b = b.filter(pa.array(pos <= 3))
        pos = pos[pos <= 3]
        ll = clave(b.column("observation_uuid"))
        i = np.searchsorted(llaves, ll).clip(max=len(llaves) - 1)
        j = np.searchsorted(raras, ll).clip(max=max(len(raras) - 1, 0))
        # de las especies con pocas observaciones sirven tambien las otras fotos de la misma observacion
        ok = (llaves[i] == ll) & ((pos == 0) | (len(raras) > 0) & (raras[j] == ll))
        if ok.any():
            c = b.filter(pa.array(ok))
            partes.append(pa.table({"llave": ll[ok], "foto": c.column("photo_id"), "ext": c.column("extension"),
                                    "licencia": c.column("license"), "posicion": pos[ok]}))
        if k % 100 == 0:
            print(f"{leidas / 1e6:.0f} M fotos leidas, {sum(len(p) for p in partes)} encontradas, "
                  f"{(time.time() - inicio) / 60:.1f} min", flush=True)
    pq.write_table(pa.concat_tables(partes), CALCULOS / "fotos.parquet")
    print(f"LISTO: {sum(len(p) for p in partes)} fotos de {leidas / 1e6:.0f} M")


def sortear():
    azar = np.random.default_rng(SEMILLA)
    o, f = pq.read_table(CALCULOS / "obs.parquet").to_pandas(), pq.read_table(CALCULOS / "fotos.parquet").to_pandas()
    f = f[f.licencia.isin(LIBRES)]
    t = f.merge(o, on="llave")
    # cada persona cae siempre en la misma parte: 80 % entrena, 8 % ajuste, 12 % examen
    h = (t.persona.to_numpy(np.uint64) * np.uint64(0x9E3779B97F4A7C15) >> np.uint64(32)) % np.uint64(100)
    t["parte"] = np.where(h < 80, "entrena", np.where(h < 88, "ajuste", "examen"))
    t = t[(t.parte == "entrena") | t.nueva]
    t["azar"] = azar.random(len(t))
    t = t.sort_values(["especie", "parte", "posicion", "azar"])
    # primero una foto por persona; si no alcanza, la segunda de cada persona, y asi
    t["vuelta"] = t.groupby(["especie", "parte", "persona"]).cumcount()
    t = t.sort_values(["especie", "parte", "vuelta", "posicion", "azar"])
    t["puesto"] = t.groupby(["especie", "parte"]).cumcount()
    tope = t.parte.map({"entrena": EXTRA, "ajuste": AJUSTE, "examen": EXAMEN})
    t = t[t.puesto < tope]
    nombre = nombres(set(t.persona))
    base = (t.parte != "entrena") | (t.puesto < ENTRENA)
    for archivo, q in (("fotos_mundo", t[base]), ("fotos_extra", t[~base])):
        guardar_lista(DATOS / f"{archivo}.csv.gz", q.sort_values(["puesto", "azar"]), nombre)
        for p in q.parte.unique():
            c = Counter(q[q.parte == p].especie)
            print(f"{archivo} {p}: {sum(c.values())} fotos, {len(c)} especies, mediana {np.median(list(c.values())):.0f} "
                  f"por especie, {q[q.parte == p].persona.nunique()} personas", flush=True)


def raras():
    o, f = pq.read_table(CALCULOS / "obs.parquet"), pq.read_table(CALCULOS / "fotos.parquet")
    f = f.filter(cuenta.is_in(f["licencia"], pa.array(sorted(LIBRES)))).to_pandas()
    t = f.merge(o.filter(o["nueva"]).to_pandas(), on="llave")
    numero = {x["nombre_cientifico"]: i for i, x in enumerate(aves())}
    ya, usan = {numero[x["especie"]] for x in leer_lista(parte="examen")}, defaultdict(Counter)
    for x in leer_lista(parte="entrena") + leer_lista(DATOS / "fotos_extra.csv.gz", "entrena"):
        usan[numero[x["especie"]]][int(x["persona"])] += 1
    ajuste = {(numero[x["especie"]], int(x["persona"])) for x in leer_lista(parte="ajuste")}
    t = t[~t.especie.isin(ya)]
    t = t[[k not in ajuste for k in zip(t.especie, t.persona)]]
    t["azar"], elegidas = np.random.default_rng(SEMILLA).random(len(t)), []
    for e, q in t.sort_values(["posicion", "azar"]).groupby("especie", sort=True):
        # una foto por persona; primero quien menos aporta a esa especie, y que a la especie le queden de donde aprender
        q = q.drop_duplicates("persona")
        q = q.iloc[np.argsort([usan[e][p] for p in q.persona], kind="stable")]
        for n in range(min(EXAMEN, len(q)), 0, -1):
            if sum(usan[e].values()) - sum(usan[e][p] for p in q.persona[:n]) >= 3 * n:
                elegidas.append(q[:n].assign(puesto=range(n)))
                break
    t = pd.concat(elegidas).assign(parte="examen")
    guardar_lista(DATOS / "fotos_raras.csv.gz", t.sort_values(["puesto", "azar"]), nombres(set(t.persona)))
    print(f"fotos_raras: {len(t)} fotos de {t.especie.nunique()} especies y {t.persona.nunique()} personas; dejan de entrenar "
          f"{sum(usan[e][p] for e, p in set(zip(t.especie, t.persona)))} fotos de {sum(map(Counter.total, usan.values()))}")


def quienes_pasan(solo_de, prueban):
    """Las menos personas que alcanzan para que toda especie tenga de quien aprender. solo_de: {persona: especies sin fotos que ella si tiene};
    prueban: cuantas fotos suyas hay en el examen y en el ajuste. Primero quien cubre mas especies y, si empatan, quien menos fotos saca de alla."""
    faltan, pasan = set().union(*solo_de.values()), []
    while faltan:
        p = max(solo_de, key=lambda p: (len(solo_de[p] & faltan), -prueban[p], -p))
        pasan.append(p)
        faltan -= solo_de[p]
    return pasan


def unicas(menos_de=12, tope=15):
    from limpieza import cuales_limpias
    vivas, numero = np.array([x["extinta"] == "0" for x in aves()]), {x["nombre_cientifico"]: i for i, x in enumerate(aves())}
    commons = leer_lista(DATOS / "fotos_commons.csv.gz")
    hay = sum(np.bincount(cuales_limpias(x)[1], minlength=len(vivas)) for x in ("fotos_mundo", "fotos_extra", "fotos_commons"))
    o, f = pq.read_table(CALCULOS / "obs.parquet"), pq.read_table(CALCULOS / "fotos.parquet")
    o = o.filter(cuenta.is_in(o["especie"], pa.array(np.flatnonzero((hay < menos_de) & vivas).astype(np.int32)))).to_pandas()
    t = f.filter(cuenta.is_in(f["licencia"], pa.array(sorted(LIBRES)))).to_pandas().merge(o, on="llave")
    lista = leer_lista()
    prueban, donde = Counter(int(x["persona"]) for x in lista if x["parte"] != "entrena"), {int(x["persona"]): x for x in lista if x["parte"] != "entrena"}
    # las especies que se quedan sin ninguna foto si no se toca a los de las pruebas
    libres, solo_de = set(t[~t.persona.isin(prueban)].especie), defaultdict(set)
    for e, p in zip(t.especie, t.persona):
        if not hay[e] and e not in libres:
            solo_de[p].add(e)
    pasan = quienes_pasan(solo_de, prueban)                        # al volver a correrlo ya no estan en las pruebas: no pasa nadie mas
    if pasan:
        with open(DATOS / "pasan_a_entrenar.csv", "w", encoding="utf-8", newline="") as arch:
            w = csv.writer(arch)
            w.writerow(["persona", "autor", "estaba", "fotos", "especies_que_solo_tiene_ella"])
            for p in pasan:
                w.writerow([p, donde[p]["autor"], donde[p]["parte"], prueban[p], "; ".join(sorted(aves()[e]["nombre_cientifico"] for e in solo_de[p]))])
    # lo que ya esta en las otras listas o ya trajo Commons no se repite
    ya = {int(x["foto"]) for q in ("fotos_mundo", "fotos_extra", "fotos_raras") for x in leer_lista(DATOS / f"{q}.csv.gz")}
    de_commons = {(numero[x["especie"]], x["persona"], x["fecha"]) for x in commons}
    t = t[~t.persona.isin(set(prueban) - set(pasan)) & ~t.foto.isin(ya)]
    t = t[[(e, str(p), str(np.datetime64(int(d), "D"))) not in de_commons for e, p, d in zip(t.especie, t.persona, t.fecha)]]
    t["azar"] = np.random.default_rng(SEMILLA).random(len(t))
    t = t.sort_values(["especie", "posicion", "azar"])
    t["vuelta"] = t.groupby(["especie", "persona"]).cumcount()
    t = t.sort_values(["especie", "vuelta", "posicion", "azar"])
    t["puesto"] = t.groupby("especie").cumcount()
    t = t[t.puesto < tope].assign(parte="entrena")
    guardar_lista(DATOS / "fotos_unicas.csv.gz", t.sort_values(["puesto", "azar"]), nombres(set(t.persona)))
    if pasan:
        fuera = {str(p) for p in pasan}
        with gzip.open(DATOS / "fotos_mundo.csv.gz", "wt", encoding="utf-8", newline="") as arch:
            w = csv.DictWriter(arch, fieldnames=list(lista[0]))
            w.writeheader()
            w.writerows(x for x in lista if x["persona"] not in fuera)
    print(f"{len(pasan)} personas pasan a entrenar: salen {sum(prueban[p] for p in pasan if donde[p]['parte'] == 'examen')} fotos del examen y "
          f"{sum(prueban[p] for p in pasan if donde[p]['parte'] == 'ajuste')} del ajuste")
    print(f"fotos_unicas: {len(t)} fotos de {t.especie.nunique()} especies; {t[hay[t.especie] == 0].especie.nunique()} no tenian ninguna")


def nombres(personas):
    with isal.igzip.open(CATALOGO / "observers.csv.gz", "rt", encoding="utf-8") as arch:
        return {int(x["observer_id"]): x["name"] or x["login"] for x in csv.DictReader(arch, delimiter="\t") if int(x["observer_id"]) in personas}


def guardar_lista(ruta, t, nombre):
    """En orden de rondas (la primera foto de cada especie, luego la segunda...): si se corta, queda parejo."""
    lista = aves()
    with gzip.open(ruta, "wt", encoding="utf-8", newline="") as arch:
        w = csv.writer(arch)
        w.writerow(["parte", "especie", "foto", "ext", "persona", "autor", "licencia", "lat", "lon", "fecha"])
        for x in t.itertuples():
            w.writerow([x.parte, lista[x.especie]["nombre_cientifico"], x.foto, x.ext, x.persona,
                        nombre.get(x.persona, ""), x.licencia, round(x.lat, 3), round(x.lon, 3),
                        str(np.datetime64(int(x.fecha), "D"))])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("paso", choices=["observaciones", "fotos", "sortear", "raras", "unicas"])
    globals()[ap.parse_args().paso]()
