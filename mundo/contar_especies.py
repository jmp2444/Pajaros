"""Cuantas especies del mundo reconoce, contadas una por una con los resultados de los examenes.

  la conoce      tiene salida propia en el modelo: puede llegar a decirla
  probada        habia al menos una grabacion o una foto suya en los examenes, de alguien que no entreno con esa especie
  una vez        la reconocio de primera al menos una vez, con el lugar puesto
  casi siempre   la reconocio de primera en la mitad de sus pruebas o mas

Uso: python mundo/contar_especies.py      -> mundo/resultados/especies.csv y la cuenta en pantalla
"""
import json

import numpy as np
import pyarrow.parquet as pq

from calibrar import RESULTADOS
from comun import CALCULOS, aves, escribir
from decidir import cabeza_foto, conoce
from medidas import en_colombia


def de_colombia():
    """Las especies con dos observaciones o mas en iNaturalist en celdas de un grado cuyo centro cae en Colombia."""
    t = pq.read_table(CALCULOS / "lugares.parquet").to_pandas()
    c = np.unique(t.celda.to_numpy(np.int64))
    c = c[en_colombia(c // 360 - 90 + 0.5, c % 360 - 180 + 0.5)]
    n = t[t.celda.isin(c)].groupby("especie").n.sum()
    return set(n.index[n >= 2].tolist())


def examenes():
    """{canto o foto: {especie: [pruebas, aciertos]}}. La foto es la del computador si ya se midio; si no, la de la pagina."""
    sale = {"canto": {}, "foto": {}}
    canto = json.loads((RESULTADOS / "sonido.json").read_text(encoding="utf-8"))
    foto = json.loads(next(p for n in ("foto_grande", "foto") if (p := RESULTADOS / f"{n}.json").exists()).read_text(encoding="utf-8"))
    partes = [("canto", canto["parejo"]), ("canto", canto["comunes"]), ("foto", foto), ("foto", foto["raras"])]
    for tipo, r in partes:
        for e, (n, bien, _) in r["por_especie"].items():
            x = sale[tipo].setdefault(int(e), [0, 0])
            x[0] += n
            x[1] += bien
    return sale


def main():
    lista, r, colombia = aves(), examenes(), de_colombia()
    canto = conoce("birdnet") | conoce("perch")
    foto = np.zeros(len(lista), bool)
    foto[cabeza_foto()["especies"]] = True
    filas = []
    for i, x in enumerate(lista):
        c, f = r["canto"].get(i, [0, 0]), r["foto"].get(i, [0, 0])
        filas.append({"especie": x["nombre_cientifico"], "nombre": x["nombre_es"], "extinta": x["extinta"], "colombia": int(i in colombia),
                      "conoce_canto": int(canto[i]), "conoce_foto": int(foto[i]), "canto_pruebas": c[0], "canto_aciertos": c[1],
                      "foto_pruebas": f[0], "foto_aciertos": f[1]})
    escribir(RESULTADOS / "especies.csv", filas)
    todo = {}
    for nombre, grupo in (("mundo", filas), ("Colombia", [x for x in filas if x["colombia"]])):
        cuenta = {"especies": len(grupo), "vivas": sum(x["extinta"] == "0" for x in grupo)}
        for tipo in ("canto", "foto", "canto o foto"):
            t = [q for q in ("canto", "foto") if q in tipo]
            suma = lambda f: sum(any(f(x[f"{q}_pruebas"], x[f"{q}_aciertos"]) for q in t) for x in grupo)
            cuenta[tipo] = {"la conoce": sum(any(x[f"conoce_{q}"] for q in t) for x in grupo), "probada": suma(lambda n, b: n > 0),
                            "una vez": suma(lambda n, b: b > 0), "casi siempre": suma(lambda n, b: n > 0 and 2 * b >= n)}
            print(f"{nombre}, {tipo}: " + ", ".join(f"{k} {v} ({v / len(grupo):.0%})" for k, v in cuenta[tipo].items()))
        todo[nombre] = cuenta
        print(f"{nombre}: {cuenta['especies']} especies, {cuenta['vivas']} vivas")
    (RESULTADOS / "especies.json").write_text(json.dumps(todo, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
