"""Que tan probable es encontrar cada ave en un sitio y una semana del ano.

Junta dos fuentes:
  - el modelo geografico de BirdNET (Apache 2.0), que conoce 10.395 aves de la lista y la epoca del ano
  - nuestro mapa: cuantas veces se vio cada especie en cada celda de 1 grado, contado sobre los millones de
    observaciones abiertas de iNaturalist (mundo/listar_fotos.py). Cubre las aves que el otro no conoce.

  from lugar import Lugar
  p = Lugar().probabilidad([4.71], [-74.07], ["2026-12-24"])     -> (1, 11131), entre 0 y 1
"""
from datetime import date

import numpy as np
import onnxruntime as ort

from comun import BASE, CALCULOS, a_especies, aves, mapa


def semana(fecha):
    """Semana de BirdNET: 48 al ano, 4 por mes."""
    d = date.fromisoformat(str(fecha)[:10])
    return (d.month - 1) * 4 + min((d.day - 1) // 7, 3) + 1


class Lugar:
    def __init__(self, propio=True):
        o = ort.SessionOptions()
        o.log_severity_level = 3
        o.intra_op_num_threads = 2
        self.red = ort.InferenceSession(str(BASE / "geo" / "geomodel.onnx"), o, providers=["CPUExecutionProvider"])
        self.entrada = self.red.get_inputs()[0].name
        self.conoce = np.zeros(len(aves()), bool)
        self.conoce[mapa("geo")[1]] = True
        ruta = CALCULOS / "mapa_propio.npz"
        self.propio = np.load(ruta) if propio and ruta.exists() else None

    def modelo(self, lat, lon, fechas):
        x = np.stack([np.asarray(lat, np.float32), np.asarray(lon, np.float32),
                      np.array([semana(f) for f in fechas], np.float32)], 1)
        partes = [a_especies(self.red.run(None, {self.entrada: x[i:i + 256]})[0], "geo", 0.0) for i in range(0, len(x), 256)]
        return np.concatenate(partes)

    def probabilidad(self, lat, lon, fechas):
        p = self.modelo(lat, lon, fechas)
        if self.propio is None:
            p[:, ~self.conoce] = np.nan          # el modelo no opina: quien lo use decide que hacer
            return p
        nuestro = self._mapa(np.asarray(lat, float), np.asarray(lon, float))
        p[:, ~self.conoce] = nuestro[:, ~self.conoce]
        return np.maximum(p, nuestro * 0.5)

    def _mapa(self, lat, lon):
        """Probabilidad segun nuestro mapa: celdas guardadas por especie en forma dispersa."""
        z = self.propio
        fila = np.clip(np.floor(lat) + 90, 0, 179).astype(int)
        col = np.clip(np.floor(lon) + 180, 0, 359).astype(int)
        sale = np.zeros((len(lat), len(aves())), np.float32)
        ini, esp, val = z["inicio"], z["especie"], z["valor"]
        for i, c in enumerate(fila * 360 + col):
            sale[i, esp[ini[c]:ini[c + 1]]] = val[ini[c]:ini[c + 1]]
        return sale
