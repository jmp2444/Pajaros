"""Prepara ESC-50 (ruidos de casa, calle, clima, personas y animales) para probar que el modelo sepa callarse.

Saca los audios de data/ruido/esc50.zip y arma mundo/datos/prueba_ruido.csv con la misma forma que las demas
listas. Quedan por fuera las cuatro clases que si son aves o suenan a ellas: gallo, gallina, cuervo y pajaros.
Partes por bloque de ESC-50: 1 a 3 ajuste, 4 y 5 examen. Licencia CC BY-NC, Karol J. Piczak.

Uso: python mundo/listar_ruido.py
"""
import csv
import io
import zipfile
from collections import Counter

from comun import DATOS, RAIZ, escribir
from listar_sonido import CAMPOS

AVES = {"rooster", "hen", "crow", "chirping_birds"}


def main():
    destino, filas = RAIZ / "data" / "mundo_sonido", []
    destino.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(RAIZ / "data" / "ruido" / "esc50.zip") as z:
        meta = next(n for n in z.namelist() if n.endswith("meta/esc50.csv"))
        audio = {n.rsplit("/", 1)[-1]: n for n in z.namelist() if n.endswith(".wav")}
        for x in csv.DictReader(io.TextIOWrapper(z.open(meta), encoding="utf-8")):
            if x["category"] in AVES:
                continue
            n = f"ESC{x['filename'][:-4]}"
            if not (destino / f"{n}.wav").exists():
                (destino / f"{n}.wav").write_bytes(z.read(audio[x["filename"]]))
            filas.append({"parte": "ajuste" if int(x["fold"]) <= 3 else "examen", "especie": x["category"], "id": n,
                          "fuente": "esc-50", "especie_fuente": x["category"], "autor": f"freesound {x['src_file']}", "tipo": "ruido",
                          "licencia": "CC BY-NC", "url": f"https://github.com/karolpiczak/ESC-50/raw/master/audio/{x['filename']}"})
    escribir(DATOS / "prueba_ruido.csv", filas, ["parte", "especie", *CAMPOS])
    print(len(filas), dict(Counter(x["parte"] for x in filas)), len({x["especie"] for x in filas}), "clases")


if __name__ == "__main__":
    main()
