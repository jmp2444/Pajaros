"""Calibra y mide la respuesta de sonido, con la misma cuenta que usa la app (mundo/decidir.py).

  python mundo/medir_sonido.py completo                calibra con las personas de ajuste que no entrenaron
  python mundo/medir_sonido.py doble
  python mundo/medir_sonido.py doble --final           el EXAMEN: una sola vez, con todo congelado

Calibrar es fijar la temperatura (que "80 %" signifique acertar 8 de cada 10), los cortes de "ave", "quiza" y
"no la conozco", y la senal de "eso no es un ave", que se ajusta con ranas, insectos, mamiferos y ruidos de casa.
Escribe el bloque sonido_<nombre> de mundo/calibracion.json. El examen deja mundo/resultados/sonido_<nombre>.json.
"""
import argparse
import json
from collections import defaultdict

import numpy as np

from comun import CALCULOS, DATOS, RAIZ, leer
from decidir import RUTA, S, VENTANAS, cabeza, con_lugar, es_ave, juntar, log_softmax, oir_ventanas, otra_cosa, seguridad, senales
from entrenar_oido import NUM, fecha_util
from limpieza import para_validar
from lugar import Lugar
from medidas import REGIONES, como_graba_la_gente, intervalo, linea, medidas, por_especie

RESULTADOS = RAIZ / "mundo" / "resultados"


def ventanas_guardadas(lista, modelo, ids):
    """{id: {logits, vector, no_ave}} de lo que dejo mundo/escuchar.py."""
    quiero, sale = set(ids), {}
    for p in sorted((CALCULOS / lista / modelo).glob("0*.npz")):
        with np.load(p) as z:
            if "vector" not in z:
                continue
            q, x = z["id"], {k: z[k] for k in ("logits", "vector", "no_ave") if k in z}
        corte = np.flatnonzero(np.r_[True, q[1:] != q[:-1], True])
        for a, b in zip(corte[:-1], corte[1:]):
            if q[a] in quiero:
                sale[str(q[a])] = {k: v[a:b] for k, v in x.items()}
    return sale


def puntuar(nombre, lista, filas):
    """(filas que sirvieron, puntaje sin lugar (n, especies), senal de que suena a otra cosa)."""
    modelos = cabeza(nombre)["vectores"]
    v = {m: ventanas_guardadas(lista, m, [x["id"] for x in filas]) for m in modelos}
    filas = [x for x in filas if all(x["id"] in v[m] for m in modelos)]
    s, otra = np.zeros((len(filas), S), np.float32), np.zeros(len(filas))
    for i, x in enumerate(filas):
        t = {m: v[m][x["id"]] for m in modelos}
        s[i] = juntar(oir_ventanas(nombre, {m: q.get("logits") for m, q in t.items()}, {m: q["vector"] for m, q in t.items()}))
        otra[i] = otra_cosa(nombre, t)
    return filas, s, otra


def lugares(filas):
    g = np.full((len(filas), S), np.nan, np.float32)
    la, lo = (np.array([float(x[k] or "nan") for x in filas]) for k in ("lat", "lon"))
    ok, red = np.flatnonzero(~np.isnan(la) & ~np.isnan(lo)), Lugar()
    for i in range(0, len(ok), 500):
        k = ok[i:i + 500]
        g[k] = red.probabilidad(la[k], lo[k], [fecha_util(filas[j]["fecha"]) for j in k])
    return g, la, lo


def temperatura(s, real, peso):
    """La que hace mas creible la respuesta correcta."""
    mejor = (9e9, 1.0)
    for t in np.geomspace(0.6, 3.0, 40):
        e = -np.average(log_softmax(s / t)[np.arange(len(s)), real], weights=peso)
        mejor = min(mejor, (e, float(t)))
    return round(mejor[1], 3)


def umbrales(seguro, bien, peso):
    """"ave": el corte mas bajo que deja 90 % de aciertos. "quiza": desde donde acierta al menos 4 de cada 10."""
    k = np.argsort(-seguro)
    acum = np.cumsum((bien * peso)[k]) / np.cumsum(peso[k])
    sirve = np.flatnonzero(acum >= 0.90)
    ave = float(seguro[k][sirve[-1]]) if len(sirve) else 0.9
    quiza, tramos = 0.15, np.linspace(0.02, ave, 20)
    for a, b in zip(tramos[:-1], tramos[1:]):
        t = (seguro >= a) & (seguro < b)
        if t.sum() > 25 and np.average(bien[t], weights=peso[t]) >= 0.4:
            quiza = float(a)
            break
    return round(ave, 3), round(quiza, 3)


def ajustar_es_ave(si, no, perder=0.02):
    """Regresion logistica de tres senales. El corte deja pasar el 98 % de las aves de ajuste."""
    from sklearn.linear_model import LogisticRegression
    x = np.concatenate([np.stack(list(si.values()), 1), np.stack(list(no.values()), 1)])
    y = np.r_[np.ones(len(si["mejor"])), np.zeros(len(no["mejor"]))]
    m = LogisticRegression(class_weight="balanced", C=1.0, max_iter=1000).fit(x, y)
    c = {"ave_base": round(float(m.intercept_[0]), 4), "ave_pesos": {k: round(float(w), 4) for k, w in zip(si, m.coef_[0])}}
    c["umbral_no_ave"] = round(float(np.quantile(es_ave(si, c), perder)), 4)
    return c


def calibracion_ok(seguro, bien, peso):
    """Error de calibracion: distancia media entre lo que dice y lo que acierta, en 10 grupos."""
    k = np.minimum((seguro * 10).astype(int), 9)
    return sum(peso[k == j].sum() * abs(np.average(bien[k == j], weights=peso[k == j]) - np.average(seguro[k == j], weights=peso[k == j]))
               for j in range(10) if (k == j).any()) / peso.sum()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("nombre", choices=["completo", "doble", "navegador"])
    ap.add_argument("--final", action="store_true")
    args = ap.parse_args()
    parte = "examen" if args.final else "ajuste"
    filas = [x for x in leer(DATOS / "prueba_sonido.csv") if x["parte"] == parte and (args.final or para_validar(x["autor"]))]
    filas, s, otra = puntuar(args.nombre, "prueba_sonido_12", filas)
    real = np.array([NUM[x["especie"]] for x in filas])
    g, la, lo = lugares(filas)
    gente = como_graba_la_gente(filas)
    igual = 1 / np.bincount(real, minlength=S)[real]
    igual /= igual.sum()
    peso = igual + gente
    ruido = {}
    for lista in ("prueba_no_aves", "prueba_ruido"):
        f = [x for x in leer(DATOS / f"{lista}.csv") if x["parte"] == parte]
        if (CALCULOS / lista / "birdnet").exists():
            ruido[lista] = puntuar(args.nombre, lista, f)
    print(f"{args.nombre}, {parte}: {len(filas)} grabaciones, {len(set(real.tolist()))} especies, {len({x['autor'] for x in filas})} personas; "
          f"no aves: { {k: len(v[0]) for k, v in ruido.items()} }")
    numeros = cabeza(args.nombre)
    if args.final:
        c = json.loads(RUTA.read_text(encoding="utf-8"))[f"sonido_{args.nombre}"]
    else:
        c = {"ventanas": VENTANAS} | {k: numeros[k] for k in ("lugar_peso", "lugar_piso", "lugar_desconocida")}
        si = senales(s, otra)
        if ruido:
            c |= ajustar_es_ave(si, {k: np.concatenate([senales(r[1], r[2])[k] for r in ruido.values()]) for k in si})
    sale = {"parte": parte, "grabaciones": len(filas), "especies": len(set(real.tolist())), "personas": len({x["autor"] for x in filas})}
    for modo, q in (("sin_lugar", s), ("con_lugar", con_lugar(s, g, c))):
        if not args.final:
            c[modo] = {"temperatura": temperatura(q, real, peso)}
        p = seguridad(q, c[modo]["temperatura"])
        seguro, bien = p.max(1), p.argmax(1) == real
        if not args.final:
            c[modo]["umbral_ave"], c[modo]["umbral_quiza"] = umbrales(seguro, bien, peso)
        m = medidas(q, real, gente)
        pasa = seguro >= c[modo]["umbral_ave"]
        a, b = intervalo(bien, [x["autor"] for x in filas])
        m |= {"calibracion": calibracion_ok(seguro, bien, peso), "dice_ave_gente": np.average(pasa, weights=gente),
              "acierta_si_dice_ave_gente": np.average(bien[pasa], weights=gente[pasa]), "dice_ave_especie": np.average(pasa, weights=igual),
              "acierta_si_dice_ave_especie": np.average(bien[pasa], weights=igual[pasa]), "top1_ic95": [a, b]}
        print(linea(modo, m))
        print(f"    {json.dumps(c[modo])}  acierto simple {m['top1']:.1%} ({a:.1%} a {b:.1%})  error de calibracion {m['calibracion']:.3f}\n"
              f"    dice 'ave' en {m['dice_ave_gente']:.0%} de lo que graba la gente y acierta {m['acierta_si_dice_ave_gente']:.1%}; "
              f"por especie, en {m['dice_ave_especie']:.0%} y acierta {m['acierta_si_dice_ave_especie']:.1%}")
        if modo == "con_lugar":
            sale["por_especie"] = por_especie(q, real)
            m["regiones"] = {}
            for r, f in REGIONES.items():
                t = f(la, lo)
                if t.sum() >= 30:
                    m["regiones"][r] = medidas(q[t], real[t], gente[t])
                    print("    " + linea(f"{r} (n {t.sum()})", m["regiones"][r]))
        sale[modo] = m
    if ruido and "ave_base" in c:
        si = es_ave(senales(s, otra), c)
        sale["no_ave"] = {"aves_rechazadas": float((si < c["umbral_no_ave"]).mean())}
        print(f"  aves que rechaza por error: {sale['no_ave']['aves_rechazadas']:.1%}")
        for lista, (f, sr, o) in ruido.items():
            r = es_ave(senales(sr, o), c)
            p = seguridad(sr, c["sin_lugar"]["temperatura"]).max(1)
            dice = defaultdict(int)
            for i in range(len(f)):
                dice["no es un ave" if r[i] < c["umbral_no_ave"] else "ave" if p[i] >= c["sin_lugar"]["umbral_ave"] else
                     "quiza" if p[i] >= c["sin_lugar"]["umbral_quiza"] else "no la conozco"] += 1
            sale["no_ave"][lista] = {"n": len(f), **dice}
            print(f"  {lista} (n {len(f)}): {dict(dice)}")
    if args.final:
        RESULTADOS.mkdir(exist_ok=True)
        (RESULTADOS / f"sonido_{args.nombre}.json").write_text(json.dumps(sale, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    else:
        todo = json.loads(RUTA.read_text(encoding="utf-8")) if RUTA.exists() else {}
        todo[f"sonido_{args.nombre}"] = c
        RUTA.write_text(json.dumps(todo, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
