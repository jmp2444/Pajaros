"""El modelo de la hackathon y este, con las mismas grabaciones de campo de Bogota (data/calle.csv: 394 audios de iNaturalist, de 76 personas).

Es una referencia, no un examen limpio: casi todas son de antes de abril de 2026, y las redes de partida (BirdNET+ y Perch 2) pudieron
oirlas al entrenarse. No cuentan las que estan en alguna lista con que se entreno, se escogio o se calibro este modelo.

El de la hackathon escoge entre 23 aves y este entre 11.131. Por eso se cuenta de dos maneras: entre todas, que es como contesta la app, y
entre las mismas 23. Los dos escogen siempre un ave: no se cuentan los rechazos, ni la salida "sin ave" del primero. "En Bogota" es con el
lugar puesto en la ciudad y sin fecha, porque la lista no la trae: vale la mejor semana del ano. Las que duran menos de medio segundo
este no las contesta: cuentan como error suyo, y las del otro modelo valen lo que contesto.

Uso: python mundo/medir_bogota.py       (una vez, al final, con todo congelado). Deja mundo/resultados/bogota.json
"""
import json
from collections import Counter
from pathlib import Path

import numpy as np

from calibrar import guardar_resultado
from comun import DATOS, RAIZ, ArchivoMalo, abrir_audio, aves, energia, leer, partir, ventanas
from decidir import con_lugar, juntar, oir_ventanas
from medidas import intervalo
from motor import MAX_AUDIO, MotorSonido

VIEJO = RAIZ / "runs" / "evaluacion" / "calle" / "R6-b0-mas-datos" / "predicciones.csv"
SITIO = 4.65, -74.08
SE_LLAMA = {"Troglodytes aedon": "Troglodytes musculus"}          # AviList separo el cucarachero de Suramerica


def las_que_van():
    """(las que cuentan, todas): sin las que este modelo uso para entrenar, escoger o calibrar."""
    usadas = {x["id"] for t in ("prueba_sonido", "comunes_sonido", "nuevas_sonido", "escuela_sonido") for x in leer(DATOS / f"{t}.csv")}
    todas = leer(RAIZ / "data" / "calle.csv")
    return [x for x in todas if f"IN{Path(x['archivo']).stem}" not in usadas], todas


def main():
    numero = {x["nombre_cientifico"]: i for i, x in enumerate(aves())}
    las23 = [x["nombre_cientifico"] for x in leer(RAIZ / "especies.csv") if x["en_el_modelo"] == "sí" and x["nombre_cientifico"] != "sin_ave"]
    col = np.array([numero[SE_LLAMA.get(n, n)] for n in las23])
    filas, todas = las_que_van()
    viejo = {x["archivo"]: x for x in leer(VIEJO)}
    m = MotorSonido()
    g = np.fmax.reduce([m.lugar(([SITIO], f"2026-{mes:02}-{dia:02}")) for mes in range(1, 13) for dia in (4, 11, 18, 25)])
    real, quien = np.array([las23.index(x["especie"]) for x in filas]), [x["autor"] for x in filas]
    dice = {k: np.zeros((len(filas), 2), bool) for k in ("hackathon", "entre_23", "entre_todas", "entre_todas_en_bogota")}      # primera; entre tres
    cortas = 0
    for i, x in enumerate(filas):
        van = [("hackathon", np.array([float(viejo[x["archivo"]][n]) for n in las23]), real[i])]
        try:
            y = abrir_audio(RAIZ / x["archivo"], MAX_AUDIO)
            tramos, ini = ventanas(y, maximo=m.c["ventanas"])
            todos, de = partir(y)
            fuerte = energia(todos)[[int(np.abs(de - t).argmin()) for t in ini]]
            s = juntar(oir_ventanas(m.oido.para_decidir(tramos)), m.c["filo"], fuerte, m.c["volumen"])
            van += [("entre_23", s[col], real[i]), ("entre_todas", s, col[real[i]]), ("entre_todas_en_bogota", con_lugar(s, g, m.c), col[real[i]])]
        except ArchivoMalo:
            cortas += 1
        for k, p, es in van:
            orden = np.argsort(-p)[:3]
            dice[k][i] = orden[0] == es, es in orden
        if (i + 1) % 100 == 0:
            print(f"{i + 1}/{len(filas)}", flush=True)
    sale = {"grabaciones": len(filas), "personas": len(set(quien)), "especies": len(set(real.tolist())), "quitadas": len(todas) - len(filas),
            "cortas": cortas, "de_una_persona": max(Counter(quien).values())}
    for k, a in dice.items():
        por = [a[real == e, 0].mean() for e in np.unique(real)]
        sale[k] = {"top1": a[:, 0].mean(), "top3": a[:, 1].mean(), "por_especie": float(np.mean(por)), "ic95": intervalo(a[:, 0], quien)}
        print(f"{k:<22} acierta {sale[k]['top1']:.1%} ({sale[k]['ic95'][0]:.1%} a {sale[k]['ic95'][1]:.1%})   entre tres {sale[k]['top3']:.1%}   "
              f"por especie {sale[k]['por_especie']:.1%}")
    guardar_resultado("bogota", sale)
    print(json.dumps({k: v for k, v in sale.items() if not isinstance(v, dict)}))


if __name__ == "__main__":
    main()
