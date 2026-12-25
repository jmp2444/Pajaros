"""Mide el oido mundial y ajusta como se mezclan los modelos con el lugar.

  python mundo/medir_sonido.py                          ajuste: busca los pesos y muestra como queda
  python mundo/medir_sonido.py --parte examen --final   UNA sola vez, con todo congelado

Una respuesta por grabacion; la correcta es la especie que anoto quien grabo. Se dan dos cifras, porque dicen
cosas distintas:
  por especie       cada especie pesa igual, tenga una o tres grabaciones. Castiga fallar en las raras.
  como graba la gente   cada especie pesa lo que pesa entre todas las grabaciones subidas en esas fechas.
"""
import argparse
import json
from collections import Counter
from functools import lru_cache

import numpy as np
import torch

from comun import CALCULOS, DATOS, aves, leer
from decidir import conoce, mezclar, resumir
from lugar import Lugar

CANDIDATAS = 150
REGIONES = {"Colombia": lambda la, lo: (la > -4.3) & (la < 12.6) & (lo > -79.1) & (lo < -66.8),
            "Suramerica": lambda la, lo: (la < 12.6) & (lo > -82) & (lo < -34),
            "Norteamerica": lambda la, lo: (la >= 12.6) & (lo < -50),
            "Europa": lambda la, lo: (la > 35) & (lo > -25) & (lo < 45),
            "Africa": lambda la, lo: (la <= 35) & (lo > -20) & (lo < 52),
            "Asia": lambda la, lo: (la > -11) & (lo >= 60) & (lo < 150),
            "Oceania": lambda la, lo: (la <= -11) & (lo > 110)}


@lru_cache(maxsize=1)
def numero():
    return {x["nombre_cientifico"]: i for i, x in enumerate(aves())}


def cargar(lista, modelo, ids):
    """Un renglon por grabacion: lo que dice el modelo de cada especie, y cuanto suena a algo que no es un ave."""
    pos = {r: i for i, r in enumerate(ids)}
    sale = np.full((len(ids), len(aves())), np.nan, np.float16)
    otro = np.full(len(ids), np.nan, np.float32)
    for p in sorted((CALCULOS / lista / modelo).glob("0*.npz")):
        with np.load(p) as z:
            if "logits" not in z:
                continue
            quien, x, na = z["id"], z["logits"].astype(np.float32), z["no_ave"].astype(np.float32)
        corte = np.flatnonzero(np.r_[True, quien[1:] != quien[:-1], True])
        for a, b in zip(corte[:-1], corte[1:]):
            i = pos.get(quien[a])
            if i is not None:
                sale[i] = resumir(modelo, x[a:b])
                otro[i] = np.mean(na[a:b] - x[a:b].max(1))
    return sale, otro


def preparar(lista, parte, modelos=("birdnet", "perch")):
    filas = [x for x in leer(DATOS / f"{lista}.csv") if x["parte"] == parte]
    ids = [x["id"] for x in filas]
    datos, listo = {}, np.ones(len(ids), bool)
    for m in modelos:
        if (CALCULOS / lista / m).exists():
            datos[m] = cargar(lista, m, ids)
            listo &= ~np.isnan(datos[m][0][:, 0])
    filas = [x for x, l in zip(filas, listo) if l]
    partes = {m: d[0][listo] for m, d in datos.items()}
    otro = {m: d[1][listo] for m, d in datos.items()}
    lat = np.array([float(x["lat"] or "nan") for x in filas])
    lon = np.array([float(x["lon"] or "nan") for x in filas])
    g = np.full((len(filas), len(aves())), np.nan, np.float16)
    ok, lugar = np.flatnonzero(~np.isnan(lat) & ~np.isnan(lon)), Lugar()
    for i in range(0, len(ok), 500):
        k = ok[i:i + 500]
        g[k] = lugar.probabilidad(lat[k], lon[k], [filas[j]["fecha"] for j in k])
    return filas, partes, otro, g, lat, lon


def como_graba_la_gente(filas):
    """Peso de cada grabacion para que la muestra se parezca a todo lo que se subio en esas fechas."""
    todas = Counter()
    pareja = {x["especie_fuente"]: x["especie"] for x in leer(DATOS / "prueba_sonido.csv")}
    for f in ("xeno", "inat"):
        for x in leer(DATOS / "crudo" / f"{f}.csv"):
            if x["especie_fuente"] in pareja:
                todas[pareja[x["especie_fuente"]]] += 1
    aqui = Counter(x["especie"] for x in filas)
    w = np.array([todas[x["especie"]] / aqui[x["especie"]] for x in filas], float)
    return w / w.sum()


def medidas(puntaje, real, peso):
    orden = np.argpartition(-puntaje, 5, 1)[:, :5]
    orden = np.take_along_axis(orden, np.argsort(-np.take_along_axis(puntaje, orden, 1), 1), 1)
    a1, a5 = orden[:, 0] == real, (orden == real[:, None]).any(1)
    e, inv = np.unique(real, return_inverse=True)
    por, por5 = np.bincount(inv, a1) / np.bincount(inv), np.bincount(inv, a5) / np.bincount(inv)
    return {"n": len(real), "especies": len(e), "top1": a1.mean(), "top5": a5.mean(), "por_especie": por.mean(),
            "por_especie5": por5.mean(), "gente": (a1 * peso).sum() / peso.sum(), "gente5": (a5 * peso).sum() / peso.sum(),
            "con_acierto": int((por > 0).sum()), "con_mayoria": int((por > 0.5).sum())}


def linea(nombre, m):
    return (f"{nombre:<30} por especie {m['por_especie']:6.1%} (top-5 {m['por_especie5']:.1%})   como graba la gente "
            f"{m['gente']:6.1%} (top-5 {m['gente5']:.1%})   acierta alguna vez {m['con_acierto']} de {m['especies']} especies")


def candidatas(partes, g, real):
    """Las especies con alguna opcion en cada grabacion: alcanza para calcular la torta sin usar las 11.131."""
    listas = [np.argpartition(-v, CANDIDATAS, 1)[:, :CANDIDATAS] for v in partes.values()]
    if g is not None:
        cerca = np.log(np.maximum(np.nan_to_num(g.astype(np.float32), nan=0.01), 1e-4))
        listas += [np.argpartition(-(v.astype(np.float32) + cerca), CANDIDATAS, 1)[:, :CANDIDATAS] for v in partes.values()]
    k = np.concatenate([real[:, None], *listas], 1)
    rep = np.ones_like(k, bool)                      # una especie repetida no puede contar dos veces en la torta
    for i in range(len(k)):
        rep[i, np.unique(k[i], return_index=True)[1]] = False
    return k, rep


def buscar_pesos(partes, g, real, peso, pasos=400):
    """Minimiza el error de la torta (entropia cruzada) moviendo los pesos. Devuelve el bloque de calibracion."""
    k, rep = candidatas(partes, g, real)
    v = {m: torch.from_numpy(np.take_along_axis(x, k, 1).astype(np.float32)) for m, x in partes.items()}
    sabe = {m: torch.from_numpy(conoce(m)[k]) for m in partes}
    par = {f"peso_{m}": torch.tensor(np.log(0.7 if m == "birdnet" else 0.4), dtype=torch.float32) for m in partes}
    par |= {f"neutro_{m}": torch.tensor(-6.0) for m in partes}
    if g is not None:
        gg = torch.from_numpy(np.take_along_axis(g, k, 1).astype(np.float32))
        nada, gg = torch.isnan(gg), torch.nan_to_num(gg, nan=1.0)
        par |= {"lugar_peso": torch.tensor(0.0), "lugar_piso": torch.tensor(np.log(1e-3), dtype=torch.float32),
                "lugar_desconocida": torch.tensor(np.log(0.02), dtype=torch.float32)}
    for p in par.values():
        p.requires_grad_(True)
    w, tapa = torch.from_numpy(peso / peso.sum()).float(), torch.from_numpy(rep)
    opt = torch.optim.Adam(par.values(), lr=0.05)
    for _ in range(pasos):
        s = 0
        for m in v:
            s = s + par[f"peso_{m}"].exp() * torch.where(sabe[m], v[m], par[f"neutro_{m}"])
        if g is not None:
            lg = torch.where(nada, par["lugar_desconocida"], torch.log(torch.maximum(gg, par["lugar_piso"].exp())))
            s = s + par["lugar_peso"].exp() * lg
        s = s.masked_fill(tapa, -1e9)
        perdida = (w * (torch.logsumexp(s, 1) - s[:, 0])).sum()
        opt.zero_grad()
        perdida.backward()
        opt.step()
    c = {"pesos": {m: round(par[f"peso_{m}"].exp().item(), 4) for m in partes},
         "neutro": {m: round(par[f"neutro_{m}"].item(), 3) for m in partes}}
    if g is not None:
        c |= {"lugar_peso": round(par["lugar_peso"].exp().item(), 4), "lugar_piso": float(f"{par['lugar_piso'].exp().item():.3g}"),
              "lugar_desconocida": float(f"{par['lugar_desconocida'].exp().item():.3g}")}
    return c, perdida.item()


def puntuar(partes, g, c, trozo=500):
    n = len(next(iter(partes.values())))
    return np.concatenate([mezclar({m: v[i:i + trozo].astype(np.float32) for m, v in partes.items() if m in c["pesos"]},
                                   None if g is None else g[i:i + trozo].astype(np.float32), c).astype(np.float32)
                           for i in range(0, n, trozo)])


def umbrales(seguro, bien, peso):
    """El corte de "ave": el mas bajo con 90 % de aciertos entre lo que pasa. El de "quiza": desde donde acierta 4 de 10."""
    k = np.argsort(-seguro)
    acum = np.cumsum((bien * peso)[k]) / np.cumsum(peso[k])
    sirve = np.flatnonzero(acum >= 0.90)
    ave = float(seguro[k][sirve[-1]]) if len(sirve) else 0.9
    quiza, tramos = 0.1, np.linspace(0.02, ave, 25)
    for a, b in zip(tramos[:-1], tramos[1:]):
        t = (seguro >= a) & (seguro < b)
        if t.sum() > 30 and np.average(bien[t], weights=peso[t]) >= 0.4:
            quiza = float(a)
            break
    return round(ave, 3), round(quiza, 3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lista", default="prueba_sonido")
    ap.add_argument("--parte", default="ajuste", choices=["ajuste", "examen"])
    ap.add_argument("--final", action="store_true")
    args = ap.parse_args()
    if args.parte == "examen" and not args.final:
        raise SystemExit("El examen se mira UNA sola vez, con todo congelado. Si ya es la hora, agrega --final.")
    torch.set_num_threads(6)
    filas, partes, otro, g, lat, lon = preparar(args.lista, args.parte)
    real = np.array([numero()[x["especie"]] for x in filas])
    gente = como_graba_la_gente(filas)
    igual = 1 / np.bincount(real, minlength=len(aves()))[real]
    print(f"{args.parte}: {len(filas)} grabaciones, {len(set(real.tolist()))} especies, {len({x['autor'] for x in filas})} "
          f"personas, con lugar {np.mean(~np.isnan(lat)):.0%}")
    for m in partes:
        print(f"  {m} conoce la especie en {conoce(m)[real].mean():.1%} de las grabaciones")
    for m, v in partes.items():
        print(linea(f"{m} solo, sin lugar", medidas(v.astype(np.float32), real, gente)), flush=True)
    # el peso con que se ajusta: mitad cada especie igual, mitad como graba la gente
    peso = igual / igual.sum() + gente / gente.sum()
    for nombre, cuales in (("completo", tuple(partes)), ("navegador", ("birdnet",))):
        q = {m: partes[m] for m in cuales}
        for lugar, gg in (("sin_lugar", None), ("con_lugar", g)):
            c, e = buscar_pesos(q, gg, real, peso)
            s = puntuar(q, gg, c)
            p = np.exp(s - s.max(1, keepdims=True))
            seguro, bien = 1 / p.sum(1), s.argmax(1) == real
            c["umbral_ave"], c["umbral_quiza"] = umbrales(seguro, bien, peso)
            pasa = seguro >= c["umbral_ave"]
            print(linea(f"{nombre}, {lugar}", medidas(s, real, gente)))
            print(f"    error {e:.3f} {json.dumps(c)}\n    dice 'ave' en {np.average(pasa, weights=gente):.0%} de lo que graba la gente y acierta "
                  f"{np.average(bien[pasa], weights=gente[pasa]):.1%}; por especie dice 'ave' en {np.average(pasa, weights=igual):.0%} y acierta "
                  f"{np.average(bien[pasa], weights=igual[pasa]):.1%}", flush=True)
            if nombre == "completo" and lugar == "con_lugar":
                for r, f in REGIONES.items():
                    t = f(lat, lon)
                    if t.sum() > 40:
                        print("   ", linea(f"{r} (n {t.sum()})", medidas(s[t], real[t], gente[t])))


if __name__ == "__main__":
    main()
