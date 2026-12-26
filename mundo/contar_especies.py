"""Cuantas especies del mundo reconoce, contadas una por una con los resultados de los examenes.

  la conoce      tiene salida propia en el modelo y la aprendio con cantos o con fotos: puede llegar a decirla
  probada        habia al menos una grabacion o una foto suya en los examenes, de alguien que no entreno con esa especie
  una vez        la reconocio de primera al menos una vez, con el lugar puesto
  la mitad       la reconocio de primera en la mitad de sus pruebas o mas, juntando las de canto y las de foto
  sin lugar      las mismas dos cuentas, sin decirle donde ni cuando
  una o dos pruebas   las que tuvieron tan pocas que "una vez" y "la mitad" son lo mismo

"pagina" y "computador" oyen igual; se distinguen por la foto: el computador usa ademas el ojo grande.

Uso: python mundo/contar_especies.py      -> mundo/resultados/especies.csv, especies.json y la cuenta en pantalla
"""
import json

import numpy as np
import pyarrow.parquet as pq

from calibrar import RESULTADOS
from comun import CALCULOS, aves, escribir
from decidir import CABEZAS_FOTO, cabeza_foto, conoce
from medidas import en_colombia

FOTOS = {"foto": "mediano", "foto_grande": "grande"}            # resultado -> ojo
GRUPOS = {"canto": ("canto",), "foto, pagina": ("foto",), "foto, computador": ("foto_grande",),
          "canto o foto, pagina": ("canto", "foto"), "canto o foto, computador": ("canto", "foto_grande")}


def de_colombia():
    """Las especies con dos observaciones o mas en iNaturalist en celdas de un grado cuyo centro cae en Colombia."""
    t = pq.read_table(CALCULOS / "lugares.parquet").to_pandas()
    c = np.unique(t.celda.to_numpy(np.int64))
    c = c[en_colombia(c // 360 - 90 + 0.5, c % 360 - 180 + 0.5)]
    n = t[t.celda.isin(c)].groupby("especie").n.sum()
    return set(n.index[n >= 2].tolist())


def examenes():
    """{canto, foto o foto_grande: {especie: [pruebas, aciertos, aciertos sin lugar]}}, con los dos examenes de cada cosa sumados."""
    sale = {}
    for tipo, nombre, otro in (("canto", "sonido", "comunes"), *((f, f, "raras") for f in FOTOS)):
        ruta = RESULTADOS / f"{nombre}.json"
        if not ruta.exists():
            continue
        r, sale[tipo] = json.loads(ruta.read_text(encoding="utf-8")), {}
        for parte in (r.get("parejo", r), r[otro]):
            for e, (n, bien, _) in parte["por_especie"].items():
                x = sale[tipo].setdefault(int(e), [0, 0, 0])
                x[0] += n
                x[1] += bien
                x[2] += parte["por_especie_sin_lugar"][e][1]
    return sale


def las_que_conoce():
    """{canto, foto o foto_grande: un si o no por especie}"""
    sale = {"canto": conoce("birdnet") | conoce("perch")}
    for tipo, ojo in FOTOS.items():
        if CABEZAS_FOTO[ojo].exists():
            c, sale[tipo] = cabeza_foto(ojo), np.zeros(len(aves()), bool)
            sale[tipo][c["especies"][c["fotos"] > 0]] = True      # las que solo se saben por su nombre no cuentan
    return sale


def contar(filas, tipos):
    """La cuenta de un grupo de especies. tipos: con que se reconocen; basta con uno."""
    n, bien, sin = (np.array([sum(x[f"{t}_{que}"] for t in tipos) for x in filas]) for que in ("pruebas", "aciertos", "aciertos_sin_lugar"))
    return {"la conoce": sum(any(x[f"conoce_{t}"] for t in tipos) for x in filas), "probada": int((n > 0).sum()),
            "una vez": int((bien > 0).sum()), "la mitad": int(((n > 0) & (2 * bien >= n)).sum()),
            "una vez, sin lugar": int((sin > 0).sum()), "la mitad, sin lugar": int(((n > 0) & (2 * sin >= n)).sum()), "una o dos pruebas": int(((n > 0) & (n <= 2)).sum())}


def main():
    r, sabe, colombia = examenes(), las_que_conoce(), de_colombia()
    filas = []
    for i, x in enumerate(aves()):
        fila = {"especie": x["nombre_cientifico"], "nombre": x["nombre_es"], "extinta": x["extinta"], "colombia": int(i in colombia)}
        for t in r:
            n, bien, sin = r[t].get(i, [0, 0, 0])
            fila |= {f"conoce_{t}": int(sabe[t][i]), f"{t}_pruebas": n, f"{t}_aciertos": bien, f"{t}_aciertos_sin_lugar": sin}
        filas.append(fila)
    escribir(RESULTADOS / "especies.csv", filas)
    todo = {}
    for nombre, grupo in (("mundo", filas), ("Colombia", [x for x in filas if x["colombia"]])):
        todo[nombre] = {"especies": len(grupo), "vivas": sum(x["extinta"] == "0" for x in grupo)}
        print(f"{nombre}: {todo[nombre]['especies']} especies, {todo[nombre]['vivas']} vivas")
        for k, tipos in GRUPOS.items():
            if all(t in r for t in tipos):
                c = todo[nombre][k] = contar([x for x in grupo if x["extinta"] == "0"], tipos)
                print(f"  {k}: " + ", ".join(f"{q} {v} ({v / todo[nombre]['vivas']:.0%})" for q, v in c.items()))
    (RESULTADOS / "especies.json").write_text(json.dumps(todo, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
