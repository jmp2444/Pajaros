"""Cantos de ejemplo de otros continentes para la pagina: de cada grabacion, los veinte segundos que suenan mas fuerte.

Son de personas que validan: ni entrenaron ni estan en el examen. Solo especies sin amenaza (la pagina no ofrece cantos que
sirvan para atraer a una que la tenga) y licencias que dejan recortar. Se escogieron porque suenan claro y son aves conocidas:
no son una muestra al azar ni dicen que tan seguido acierta.

Uso: python mundo/armar_cantos.py --candidatos      las que el oido acierta con seguridad y sin saber el lugar
     python mundo/armar_cantos.py                   deja web/publico/mundo/cantos/*.mp3 y cantos.json
"""
import argparse
import json
from collections import Counter

import av
import numpy as np

from comun import DATOS, RAIZ, SR, abrir_audio, aves, energia, leer, partir
from limpieza import sin_derivadas

DESTINO, CARPETA, SEGUNDOS = RAIZ / "web" / "publico" / "mundo" / "cantos", RAIZ / "data" / "mundo_sonido", 20
# (de donde es, lista, grabacion)
CANTOS = [("Europa", "prueba_sonido", "IN1858590"), ("África", "prueba_sonido", "XC1173512"), ("Asia", "prueba_sonido", "IN2146852"),
          ("Oceanía", "prueba_sonido", "IN2153358"), ("Norteamérica", "prueba_sonido", "IN2022117")]


def deja_recortar(licencia):
    return bool(licencia) and not sin_derivadas(licencia)


def enlace(licencia):
    """iNaturalist da el codigo (cc-by-nc) y Xeno-canto, la direccion."""
    if licencia.startswith("http"):
        return licencia.replace("http://", "https://")
    return "https://creativecommons.org/" + ("publicdomain/zero/1.0/" if licencia == "cc0" else f"licenses/{licencia[3:]}/4.0/")


def candidatos():
    from calibrar import leer_calibracion
    from decidir import con_lugar, seguridad
    from entrenar_oido import VALIDA
    from medidas import continente
    from medir_sonido import Oidas, las_de, lugares
    lista, c = aves(), leer_calibracion("sonido")
    observada = {x["inat_id"]: int(x["observaciones"]) for x in leer(DATOS / "inat_taxones.csv")}
    ave = {x["nombre_cientifico"]: x for x in lista}
    fama = lambda e: observada.get(ave[e]["inat_id"], 0)
    for tabla, parte, carpeta in VALIDA:
        todas = las_de(tabla, parte)
        veces = Counter(x["id"] for x in todas)            # con dos especies anotadas no se sabe cual suena
        f = [x for x in todas if veces[x["id"]] == 1 and deja_recortar(x["licencia"]) and x["lat"] and ave[x["especie"]]["uicn"] in ("LC", "NT") and fama(x["especie"]) > 3000]
        o = Oidas(tabla, carpeta, f)
        s, g = o.puntajes()[0], lugares(o.filas)
        sin, con = seguridad(s, c["sin_lugar"]["temperatura"]), seguridad(con_lugar(s, g, c), c["con_lugar"]["temperatura"])
        donde = continente([float(x["lat"]) for x in o.filas], [float(x["lon"]) for x in o.filas])
        for i, x in enumerate(o.filas):
            e = o.real[i]
            if sin[i].argmax() == e and sin[i, e] > 0.9:
                print(donde[i], fama(x["especie"]), x["especie"], lista[e]["nombre_es"], tabla, x["id"], x["licencia"], f"{sin[i, e]:.2f} {con[i, e]:.2f}", x["autor"], sep=" | ")


def lo_mas_fuerte(y):
    """Los SEGUNDOS seguidos donde mas suena lo que hay entre 1 y 10 kHz, con una entrada y una salida suaves."""
    n = SEGUNDOS * SR
    if len(y) > n:
        tramos, ini = partir(y)
        e, medio = energia(tramos), ini + 2.5
        cortes = np.arange(0, len(y) / SR - SEGUNDOS + 0.01, 1.0)
        a = int(cortes[np.argmax([e[(medio >= c) & (medio <= c + SEGUNDOS)].sum() for c in cortes])] * SR)
        y = y[a:a + n]
    y, suave = y / max(np.abs(y).max(), 1e-6) * 0.9, np.minimum(1, np.arange(len(y)) / (0.05 * SR))
    return (y * suave * suave[::-1]).astype(np.float32)


def a_mp3(y, ruta, por_segundo=96000):
    with av.open(str(ruta), "w") as salida:
        pista = salida.add_stream("libmp3lame", rate=SR, layout="mono", bit_rate=por_segundo)
        cuadro = av.AudioFrame.from_ndarray(y[None], "fltp", "mono")
        cuadro.sample_rate = SR
        cambia = av.AudioResampler(pista.codec_context.format or "fltp", "mono", SR, pista.codec_context.frame_size or 1152)
        for q in [*cambia.resample(cuadro), *cambia.resample(None)]:
            salida.mux(pista.encode(q))
        salida.mux(pista.encode(None))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidatos", action="store_true")
    if ap.parse_args().candidatos:
        return candidatos()
    from bajar_sonidos import ruta_de
    from entrenar_oido import las_que_validan
    ave, sale = {x["nombre_cientifico"]: x for x in aves()}, []
    valida = {x["id"]: x for x in las_que_validan()}
    DESTINO.mkdir(exist_ok=True)
    for p in DESTINO.glob("*.mp3"):
        p.unlink()
    for lugar, _, cual in CANTOS:
        x = valida[cual]
        assert deja_recortar(x["licencia"]) and ave[x["especie"]]["uicn"] in ("LC", "NT"), x
        a_mp3(lo_mas_fuerte(abrir_audio(ruta_de(x, CARPETA))), DESTINO / f"{cual}.mp3")
        sale.append({"lugar": lugar, "archivo": f"{cual}.mp3", "especie": x["especie"], "autor": x["autor"], "licencia": enlace(x["licencia"]), "id": cual, "url": x["pagina"]})
        print(lugar, x["especie"], ave[x["especie"]]["nombre_es"], x["autor"], x["licencia"], (DESTINO / f"{cual}.mp3").stat().st_size)
    (DESTINO / "cantos.json").write_text(json.dumps(sale, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
