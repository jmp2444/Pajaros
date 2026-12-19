"""Modelo extra de 50 aves: muestra que el metodo crece. No toca el modelo principal.

Trabaja en data50/ con su propio manifiesto, trozos y reparto. Respeta el reparto del
modelo principal: quien valida o examina alla, aca tampoco entrena. Asi se puede partir
de los pesos del modelo principal sin hacer trampa.

  python src/extra50.py                            baja los cantos y arma el reparto
  set PAJAROS_DATOS=data50                         (en bash: export PAJAROS_DATOS=data50)
  python src/datos.py --trozos 4
  python src/entrenar.py --nombre X50 --partir-de runs/R6-b0-mas-datos/mejor.pt --epocas 8
"""
import csv
import random
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from itertools import zip_longest

from datos import RAIZ
from descargar import CAMPOS, bajar, elegir, personas

NUEVAS = {
    "Pitangus sulphuratus": "bichofué", "Turdus ignobilis": "mirla embarradora",
    "Sicalis flaveola": "canario coronado", "Columbina talpacoti": "tortolita rojiza",
    "Crotophaga ani": "garrapatero", "Piaya cayana": "cuco ardilla",
    "Megascops choliba": "currucutú", "Gallinula galeata": "polla gris",
    "Podilymbus podiceps": "zambullidor", "Elaenia flavogaster": "elaenia copetona",
    "Sayornis nigricans": "atrapamoscas cuidapuentes", "Mecocerculus leucophrys": "tiranuelo gorgiblanco",
    "Setophaga fusca": "reinita gorginaranja", "Cardellina canadensis": "reinita de Canadá",
    "Myioborus ornatus": "abanico cariblanco", "Myiothlypis nigrocristata": "arañero cabecinegro",
    "Henicorhina leucophrys": "cucarachero pechigrís", "Atlapetes pallidinucha": "atlapetes nuquipálido",
    "Atlapetes latinuchus": "atlapetes nuquirrufo", "Colibri cyanotus": "colibrí verdemar",
    "Patagioenas fasciata": "paloma collareja", "Cyanocorax yncas": "carriquí de montaña",
    "Milvago chimachima": "pigua", "Ramphocelus dimidiatus": "toche pico de plata",
    "Aulacorhynchus albivitta": "tucancito esmeralda", "Synallaxis azarae": "chamicero piscuís",
    "Pheucticus aureoventris": "picogordo pechinegro",
}
SALIDA = RAIZ / "data50"


def leer(ruta):
    with open(ruta, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def main():
    SALIDA.mkdir(exist_ok=True)
    base = [f for f in leer(RAIZ / "data" / "manifiesto.csv")]
    calle = set()
    for n in ("calle.csv", "calle_desconocidas.csv"):
        for x in leer(RAIZ / "data" / n):
            calle |= personas(x["autor"])
    with ThreadPoolExecutor(4) as ex:
        listas = list(ex.map(lambda e: elegir(e, [e], "entrena", 100, (), calle, 15), NUEVAS))
    for e, l in zip(NUEVAS, listas):
        print(f"{e:<28}{len(l):>4} grabaciones, {len({f['autor'] for f in l}):>3} autores", flush=True)
    nuevas = [f for tanda in zip_longest(*listas) for f in tanda if f]
    with open(SALIDA / "manifiesto.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        w.writeheader()
        w.writerows(base + nuevas)

    # autores ya repartidos se quedan donde estaban; los nuevos, 70/15/15 cuidando cada ave
    lado = {x["autor"]: x["parte"] for x in leer(RAIZ / "data" / "trozos.csv")
            if x["parte"] != "desconocida" and x["especie"] != "sin_ave"}
    por_autor = {}
    for f in nuevas:
        por_autor.setdefault(f["autor"], Counter())[f["especie"]] += 1
    libres = sorted(set(por_autor) - set(lado))
    total = Counter(f["especie"] for f in nuevas)
    mejor, costo_mejor = None, float("inf")
    for semilla in range(3000):
        azar = random.Random(semilla)
        prueba = {a: azar.choices(("entrena", "valida", "examen"), (70, 15, 15))[0] for a in libres}
        c = {"valida": Counter(), "examen": Counter()}
        for a, l in {**{a: lado[a] for a in por_autor if a in lado}, **prueba}.items():
            if l != "entrena":
                c[l].update(por_autor[a])
        costo = sum((x[e] / total[e] - 0.15) ** 2 for x in c.values() for e in total)
        if costo < costo_mejor:
            mejor, costo_mejor = prueba, costo
    with open(SALIDA / "reparto.csv", "w", newline="", encoding="utf-8") as f:
        csv.writer(f, lineterminator="\n").writerows([["autor", "parte"], *sorted({**lado, **mejor}.items())])

    inicio, estados = time.time(), Counter()
    with ThreadPoolExecutor(8) as ex:
        tareas = [ex.submit(bajar, f) for f in nuevas]
        for i, t in enumerate(as_completed(tareas), 1):
            estados[t.result()[1].split(":")[0]] += 1
            if i % 100 == 0 or i == len(nuevas):
                print(f"{i}/{len(nuevas)} en {(time.time() - inicio) / 60:.1f} min {dict(estados)}", flush=True)
    print("DESCARGA 50 LISTA", flush=True)


if __name__ == "__main__":
    main()
