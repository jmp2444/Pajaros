"""Calibra y mide la respuesta de foto, con la misma cuenta que usa la app (mundo/decidir.py).

  python mundo/medir_foto.py completo               los dos ojos (BioCLIP 2.5 y Bio-DINO), en este computador
  python mundo/medir_foto.py navegador              solo el ojo liviano
  python mundo/medir_foto.py completo --final       el EXAMEN: una sola vez, con todo congelado

Las fotos de ajuste y de examen son de personas distintas y se tomaron desde marzo de 2026. Las que no son aves salen
de COCO y de otros grupos de iNaturalist. Escribe el bloque foto_<nombre> de mundo/calibracion.json; el examen deja
mundo/resultados/foto_<nombre>.json.
"""
import argparse
import json
from collections import defaultdict

import numpy as np

from bajar_fotos import leer_lista
from comun import CALCULOS, DATOS, aves
from decidir import RUTA, S, con_lugar, es_ave, puntaje_foto, puntaje_ojo, seguridad, senales_foto
from lugar import Lugar
from medidas import REGIONES, como_fotografia_la_gente, intervalo, linea, medidas
from medir_sonido import RESULTADOS, ajustar_es_ave, calibracion_ok, temperatura, umbrales

OJOS = {"completo": ("grande", "mediano"), "navegador": ("mediano",)}


def vistas(lista, ojos, parte):
    """({ojo: vectores}, filas) de las fotos que ya vieron todos los ojos pedidos."""
    fila = {int(x["foto"]): x for x in leer_lista(DATOS / f"{lista}.csv.gz", parte)}
    por = {}
    for o in ojos:
        por[o] = {}
        for p in sorted((CALCULOS / lista / o).glob(f"{parte}-*.npz")):
            with np.load(p) as z:
                por[o] |= {int(f): v for f, v in zip(z["foto"], z["vector"]) if int(f) in fila}
    ids = [f for f in fila if all(f in por[o] for o in ojos)]
    return {o: np.stack([por[o][f] for f in ids]) for o in ojos}, [fila[f] for f in ids]


def pesos(v, real, peso):
    """Cuanto pesa cada ojo: lo que hace mas creible la respuesta correcta."""
    if len(v) == 1:
        return {o: 1.0 for o in v}
    a, b = v
    pa, pb = puntaje_ojo(v[a], a), puntaje_ojo(v[b], b)
    mejor = (9e9, None)
    for x in np.linspace(0, 1, 11):
        s = x * pa + (1 - x) * pb
        for t in (0.6, 0.8, 1.0, 1.3, 1.7):
            q = s / t
            m = q.max(1)
            e = np.average(m + np.log(np.exp(q - m[:, None]).sum(1)) - q[np.arange(len(q)), real], weights=peso)
            mejor = min(mejor, (float(e), round(float(x), 2)))
    return {a: mejor[1], b: round(1 - mejor[1], 2)}


def lugar_de_foto(s, g, real, peso):
    """Peso y piso del lugar por busqueda sencilla."""
    mejor = (9e9, None)
    for w in (0.3, 0.5, 0.7, 0.9, 1.1):
        for piso in (1e-5, 1e-4, 1e-3, 3e-3):
            for nada in (3e-3, 0.02, 0.1):
                q = con_lugar(s, g, {"lugar_peso": w, "lugar_piso": piso, "lugar_desconocida": nada})
                m = q.max(1)
                e = np.average(m + np.log(np.exp(q - m[:, None]).sum(1)) - q[np.arange(len(q)), real], weights=peso)
                mejor = min(mejor, (float(e), {"lugar_peso": w, "lugar_piso": piso, "lugar_desconocida": nada}), key=lambda x: x[0])
    return mejor[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("nombre", choices=list(OJOS))
    ap.add_argument("--final", action="store_true")
    args = ap.parse_args()
    parte, numero = "examen" if args.final else "ajuste", {x["nombre_cientifico"]: i for i, x in enumerate(aves())}
    v, filas = vistas("fotos_mundo", OJOS[args.nombre], parte)
    real = np.array([numero[x["especie"]] for x in filas])
    nv, nf = vistas("fotos_no_aves", OJOS[args.nombre], parte)
    gente = como_fotografia_la_gente(filas)
    igual = 1 / np.bincount(real, minlength=S)[real]
    igual /= igual.sum()
    peso = igual + gente
    la, lo = (np.array([float(x[k] or "nan") for x in filas]) for k in ("lat", "lon"))
    red, g = Lugar(), np.zeros((len(filas), S), np.float32)
    for i in range(0, len(filas), 500):
        g[i:i + 500] = red.probabilidad(la[i:i + 500], lo[i:i + 500], [x["fecha"] for x in filas[i:i + 500]])
    print(f"{args.nombre}, {parte}: {len(filas)} fotos, {len(set(real.tolist()))} especies, {len({x['persona'] for x in filas})} personas; "
          f"{len(nf)} fotos sin aves")
    if args.final:
        c = json.loads(RUTA.read_text(encoding="utf-8"))[f"foto_{args.nombre}"]
    else:
        c = {"peso": pesos(v, real, peso)}
    s = puntaje_foto(v, c)
    ns = puntaje_foto(nv, c)
    if not args.final:
        c |= lugar_de_foto(s, g, real, peso)
        c |= ajustar_es_ave(senales_foto(s, v), senales_foto(ns, nv))
    sale = {"parte": parte, "fotos": len(filas), "especies": len(set(real.tolist())), "personas": len({x["persona"] for x in filas})}
    for modo, q in (("sin_lugar", s), ("con_lugar", con_lugar(s, g, c))):
        if not args.final:
            c[modo] = {"temperatura": temperatura(q, real, peso)}
        p = seguridad(q, c[modo]["temperatura"])
        seguro, bien = p.max(1), p.argmax(1) == real
        if not args.final:
            c[modo]["umbral_ave"], c[modo]["umbral_quiza"] = umbrales(seguro, bien, peso)
        m = medidas(q, real, gente)
        pasa = seguro >= c[modo]["umbral_ave"]
        a, b = intervalo(bien, [x["persona"] for x in filas])
        m |= {"calibracion": calibracion_ok(seguro, bien, peso), "dice_ave_gente": np.average(pasa, weights=gente),
              "acierta_si_dice_ave_gente": np.average(bien[pasa], weights=gente[pasa]), "dice_ave_especie": np.average(pasa, weights=igual),
              "acierta_si_dice_ave_especie": np.average(bien[pasa], weights=igual[pasa]), "top1_ic95": [a, b]}
        print(linea(modo, m))
        print(f"    {json.dumps(c[modo])}  acierto simple {m['top1']:.1%} ({a:.1%} a {b:.1%})  error de calibracion {m['calibracion']:.3f}\n"
              f"    dice 'ave' en {m['dice_ave_gente']:.0%} de lo que fotografia la gente y acierta {m['acierta_si_dice_ave_gente']:.1%}; "
              f"por especie, en {m['dice_ave_especie']:.0%} y acierta {m['acierta_si_dice_ave_especie']:.1%}")
        if modo == "con_lugar":
            m["regiones"] = {}
            for r, f in REGIONES.items():
                t = f(la, lo)
                if t.sum() >= 30:
                    m["regiones"][r] = medidas(q[t], real[t], gente[t])
                    print("    " + linea(f"{r} (n {t.sum()})", m["regiones"][r]))
        sale[modo] = m
    si, no = es_ave(senales_foto(s, v), c), es_ave(senales_foto(ns, nv), c)
    seguro = seguridad(ns, c["sin_lugar"]["temperatura"]).max(1)
    sale["no_ave"], grupos = {"aves_rechazadas": float((si < c["umbral_no_ave"]).mean())}, defaultdict(lambda: defaultdict(int))
    for i, x in enumerate(nf):
        grupos[x["grupo"]]["no es un ave" if no[i] < c["umbral_no_ave"] else "ave" if seguro[i] >= c["sin_lugar"]["umbral_ave"] else
                           "quiza" if seguro[i] >= c["sin_lugar"]["umbral_quiza"] else "no la conozco"] += 1
    sale["no_ave"] |= {"grupos": grupos, "avisa": float((no < c["umbral_no_ave"]).mean())}
    print(f"  aves que rechaza por error: {sale['no_ave']['aves_rechazadas']:.1%}; fotos sin ave en que avisa: {sale['no_ave']['avisa']:.1%}")
    for k, d in grupos.items():
        print(f"    {k} (n {sum(d.values())}): {dict(d)}")
    if args.final:
        RESULTADOS.mkdir(exist_ok=True)
        (RESULTADOS / f"foto_{args.nombre}.json").write_text(json.dumps(sale, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    else:
        todo = json.loads(RUTA.read_text(encoding="utf-8")) if RUTA.exists() else {}
        todo[f"foto_{args.nombre}"] = c
        RUTA.write_text(json.dumps(todo, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
