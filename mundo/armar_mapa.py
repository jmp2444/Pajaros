"""Arma nuestro mapa de donde vive cada ave con los conteos de mundo/listar_fotos.py.

Cada celda es de 1 grado (unos 110 km). Para cada especie: que tan seguro es que este ahi, entre 0 y 1, segun
cuantas veces la vieron en la celda y en las ocho vecinas. Una sola observacion ya cuenta, pero vale menos.
Sirve para las aves que el modelo geografico no conoce. Solo usa observaciones anteriores al 1 de marzo de 2026.

Uso: python mundo/armar_mapa.py   -> mundo/calculos/mapa_propio.npz
"""
import numpy as np
import pyarrow.parquet as pq

from comun import CALCULOS, aves, mapa

VECINAS = 0.35            # cuanto pesa lo visto en la celda de al lado
MEDIO = 2.0               # con esta cantidad de observaciones la seguridad llega a 63 %


def main():
    t = pq.read_table(CALCULOS / "lugares.parquet").to_pandas()
    t = t.groupby(["especie", "celda"], as_index=False).n.sum()
    e, c, n = t.especie.to_numpy(np.int64), t.celda.to_numpy(np.int64), t.n.to_numpy(np.float64)
    fila, col = c // 360, c % 360
    llaves, pesos = [], []
    for df in (-1, 0, 1):
        for dc in (-1, 0, 1):
            f = fila + df
            ok = (f >= 0) & (f < 180)
            llaves.append((f[ok] * 360 + (col[ok] + dc) % 360) * len(aves()) + e[ok])
            pesos.append(n[ok] * (1.0 if df == dc == 0 else VECINAS))
    ll, inv = np.unique(np.concatenate(llaves), return_inverse=True)
    total = np.bincount(inv, np.concatenate(pesos))
    valor = (1 - np.exp(-total / MEDIO)).astype(np.float32)
    celda, especie = ll // len(aves()), (ll % len(aves())).astype(np.int32)
    inicio = np.searchsorted(celda, np.arange(180 * 360 + 1))
    np.savez_compressed(CALCULOS / "mapa_propio.npz", inicio=inicio.astype(np.int64), especie=especie, valor=valor)
    geo = set(mapa("geo")[1].tolist())
    nuevas = set(e.tolist()) - geo
    print(f"{len(t)} pares de especie y celda, {len(set(e.tolist()))} especies; "
          f"{len(nuevas)} que el modelo geografico no conoce")


if __name__ == "__main__":
    main()
