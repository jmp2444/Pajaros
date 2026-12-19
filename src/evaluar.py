"""Mide los modelos: top-1, top-3, F1 macro, intervalos, matriz de confusion y "no la conozco".

  python src/evaluar.py                      validacion, se puede correr las veces que haga falta
  python src/evaluar.py --parte examen --final     UNA SOLA VEZ, con el modelo congelado
  python src/evaluar.py --parte calle --final      UNA SOLA VEZ, usa data/calle.csv

Por defecto mide todas las corridas terminadas de runs/. Para una sola: --corridas R1-ajuste-ruido

Reglas de la medicion:
- Una respuesta por grabacion: se promedian sus trozos de 5 s.
- Las cifras son solo de aves. El ruido (sin_ave) se reporta aparte porque es mas facil.
- El umbral de "no la conozco" se escoge con validacion y nunca se ajusta con el examen.

Deja en runs/evaluacion/<parte>/: resumen.csv y resumen.md, y por cada corrida
predicciones.csv, por_especie.csv, confusion.png y cobertura.png.
"""
import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch
from sklearn.metrics import confusion_matrix, f1_score, roc_auc_score

from audio import Mel, cargar, cortar
from datos import DATOS, RAIZ, SIN_AVE
from entrenar import crear_red, leer_indice, por_grabacion, predecir_trozos

ACEPTA = 0.90      # el umbral deja pasar el 90 % de las aves conocidas de validacion
REMUESTREOS = 1000


def abrir(ruta, dev):
    d = torch.load(ruta, map_location="cpu", weights_only=True)
    red = crear_red(d["red"], len(d["especies"]), desde_cero=True)
    red.load_state_dict(d["pesos"])
    return red.eval().to(dev), d["especies"]


def datos_de(parte, filas, trozos):
    """Devuelve (trozos int16, grabacion de cada trozo, especie de cada trozo)."""
    if parte != "calle":
        f = [x for x in filas if x["parte"] == parte]
        return trozos[[int(x["idx"]) for x in f]], [x["grabacion"] for x in f], [x["especie"] for x in f]
    t, g, e = [], [], []
    with open(DATOS / "calle.csv", encoding="utf-8-sig") as arch:
        for x in csv.DictReader(arch):
            try:
                p = cortar(cargar(RAIZ / x["archivo"]), 6)
            except Exception as error:  # noqa: BLE001
                print(f"  fuera {x['archivo']}: {error!r}"[:140])
                continue
            p = p / np.maximum(np.abs(p).max(1, keepdims=True), 1e-6) * 0.9
            t.append((p * 32767).astype(np.int16))
            g += [x["archivo"]] * len(p)
            e += [x["especie"].strip()] * len(p)
    return np.concatenate(t), g, e


def predecir_todo(red, mel, trozos, grab, especie, especies, dev):
    """Probabilidades por grabacion. real = -1 si la especie no esta en el modelo."""
    logits = predecir_trozos(red, mel, trozos, np.arange(len(trozos)), dev, False)  # fp32: fp16 se desborda en B2
    y = np.array([especies.index(x) if x in especies else -1 for x in especie])
    return por_grabacion(logits.softmax(1).numpy(), grab, y)


def medidas(prob, real):
    orden = np.argsort(-prob, 1)
    presentes = sorted(set(real))
    return {"top1": float((orden[:, 0] == real).mean()),
            "top3": float((orden[:, :3] == real[:, None]).any(1).mean()),
            "f1": float(f1_score(real, orden[:, 0], average="macro", labels=presentes, zero_division=0))}


def intervalos(prob, real, semilla=42, autores=None):
    """Intervalo del 95 %: se repite la medida sorteando grabaciones con reemplazo.

    Con autores se sortean personas completas. En la calle una sola persona aporta casi la
    mitad de los audios, y sortear grabaciones daria un intervalo mas estrecho de lo real.
    """
    azar = np.random.default_rng(semilla)
    if autores is not None:
        grupos = [np.flatnonzero(autores == a) for a in sorted(set(autores))]
    m = []
    for _ in range(REMUESTREOS):
        if autores is None:
            i = azar.integers(0, len(real), len(real))
        else:
            i = np.concatenate([grupos[g] for g in azar.integers(0, len(grupos), len(grupos))])
        m.append(list(medidas(prob[i], real[i]).values()))
    bajo, alto = np.percentile(m, [2.5, 97.5], axis=0)
    return dict(zip(("top1", "top3", "f1"), zip(bajo.tolist(), alto.tolist())))


def confianza(prob, especies):
    """Que tan seguro esta de que es un ave de la lista. Si gana el ruido, cero."""
    c = prob.max(1).copy()
    if SIN_AVE in especies:
        c[prob.argmax(1) == especies.index(SIN_AVE)] = 0
    return c


def dibujar_confusion(real, pred, especies, salida, titulo):
    usadas = sorted(set(real) | set(pred))
    cm = confusion_matrix(real, pred, labels=usadas)
    nombres = [especies[i] for i in usadas]
    fig, ax = plt.subplots(figsize=(11, 10))
    ax.imshow(cm / np.maximum(cm.sum(1, keepdims=True), 1), cmap="Greens", vmin=0, vmax=1)
    for i in range(len(usadas)):
        for j in range(len(usadas)):
            if cm[i, j]:
                ax.text(j, i, cm[i, j], ha="center", va="center", fontsize=8,
                        color="white" if cm[i, j] > cm[i].sum() * 0.6 else "black")
    ax.set_xticks(range(len(usadas)), nombres, rotation=60, ha="right", fontsize=8, style="italic")
    ax.set_yticks(range(len(usadas)), nombres, fontsize=8, style="italic")
    ax.set(xlabel="El modelo dijo", ylabel="Era", title=titulo)
    fig.tight_layout()
    fig.savefig(salida, dpi=140)
    plt.close(fig)


def dibujar_cobertura(conf, acierto, umbral, salida, titulo):
    orden = np.argsort(-conf, kind="stable")
    n = np.arange(1, len(conf) + 1)
    fig, ax = plt.subplots(figsize=(6.5, 4))
    ax.plot(n / len(conf), np.cumsum(acierto[orden]) / n)
    ax.axvline((conf >= umbral).mean(), ls="--", color="gray", label="umbral elegido")
    ax.set(xlabel="Parte de los cantos que se atreve a responder", ylabel="Acierto en esos",
           ylim=(0, 1.02), xlim=(0, 1), title=titulo)
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(salida, dpi=140)
    plt.close(fig)


def escribir_csv(ruta, filas):
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)


def evaluar(corrida, parte, filas, trozos, prueba, dev, mel):
    red, especies = abrir(RAIZ / "runs" / corrida / "mejor.pt", dev)
    salida = RAIZ / "runs" / "evaluacion" / parte / corrida
    salida.mkdir(parents=True, exist_ok=True)

    def correr(datos):
        return predecir_todo(red, mel, *datos, especies, dev)

    # umbral: siempre con las aves de validacion
    ids, prob, real = correr(prueba if parte == "valida" else datos_de("valida", filas, trozos))
    ruido = especies.index(SIN_AVE)
    conf_val = confianza(prob[real != ruido], especies)
    umbral = float(np.quantile(conf_val, 1 - ACEPTA))
    if parte != "valida":
        ids, prob, real = correr(prueba)
        fuera = sorted({e for e in prueba[2] if e not in especies})
        if fuera:
            print(f"  no estan en el modelo y no cuentan: {', '.join(fuera)}")

    ave = (real != ruido) & (real >= 0)
    p, r = prob[ave], real[ave]
    pred, conf = p.argmax(1), confianza(p, especies)
    autores = None
    if parte == "calle":
        with open(DATOS / "calle.csv", encoding="utf-8-sig") as arch:
            de = {x["archivo"]: x["autor"] for x in csv.DictReader(arch)}
        autores = np.array([de[i] for i in np.array(ids)[ave]])
    m, ic = medidas(p, r), intervalos(p, r, autores=autores)
    responde = conf >= umbral
    res = {"corrida": corrida, "aves_n": len(r)}
    if autores is not None:
        # sin que una persona pese de mas: cada autor vale lo mismo
        res["top1_por_autor"] = round(float(np.mean([(p.argmax(1) == r)[autores == a].mean()
                                                     for a in sorted(set(autores))])), 4)
    for k in ("top1", "top3", "f1"):
        res |= {k: round(m[k], 4), f"{k}_min": round(ic[k][0], 4), f"{k}_max": round(ic[k][1], 4)}
    res |= {"umbral": round(umbral, 4), "responde": round(float(responde.mean()), 4),
            "acierto_si_responde": round(float((pred == r)[responde].mean()), 4) if responde.any() else ""}
    es_ruido = real == ruido
    res["ruido_detectado"] = round(float((prob[es_ruido].argmax(1) == ruido).mean()), 4) if es_ruido.any() else ""
    res |= {"desconocidas_n": "", "desconocidas_rechazadas": "", "auroc_desconocidas": ""}
    if parte == "examen":
        _, pd, _ = correr(datos_de("desconocida", filas, trozos))
        cd = confianza(pd, especies)
        res |= {"desconocidas_n": len(cd), "desconocidas_rechazadas": round(float((cd < umbral).mean()), 4),
                "auroc_desconocidas": round(float(roc_auc_score(
                    np.r_[np.ones(len(conf)), np.zeros(len(cd))], np.r_[conf, cd])), 4)}

    f1s = f1_score(r, pred, average=None, labels=sorted(set(r)), zero_division=0)
    por_especie = []
    for c, f in zip(sorted(set(r)), f1s):
        malas = pred[(r == c) & (pred != c)]
        por_especie.append({"especie": especies[c], "n": int((r == c).sum()),
                            "aciertos": int(((r == c) & (pred == c)).sum()), "f1": round(float(f), 3),
                            "la_confunde_con": especies[np.bincount(malas).argmax()] if len(malas) else ""})
    escribir_csv(salida / "por_especie.csv", sorted(por_especie, key=lambda x: x["f1"]))
    escribir_csv(salida / "predicciones.csv", [
        {"archivo": i, "especie_real": especies[a], **{e: round(float(v), 5) for e, v in zip(especies, q)}}
        for i, a, q in zip(np.array(ids)[ave], r, p)])
    dibujar_confusion(r, pred, especies, salida / "confusion.png", f"{corrida} · {parte} · {len(r)} grabaciones")
    dibujar_cobertura(conf, pred == r, umbral, salida / "cobertura.png", f"{corrida} · {parte}")
    (salida / "umbral.json").write_text(json.dumps({"umbral": umbral, "acepta_en_validacion": ACEPTA}), encoding="utf-8")
    return res


def pct(x):
    return f"{x:.1%}".replace(".", ",").replace("%", " %") if x != "" else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--parte", choices=["valida", "examen", "calle"], default="valida")
    ap.add_argument("--corridas", nargs="*")
    ap.add_argument("--final", action="store_true", help="confirma que el modelo ya esta congelado")
    ap.add_argument("--cpu", action="store_true", help="no usar la GPU (por si esta entrenando)")
    args = ap.parse_args()

    base = RAIZ / "runs" / "evaluacion" / args.parte
    if args.parte != "valida":
        if not args.final:
            raise SystemExit("El examen y la calle se miran UNA sola vez, con el modelo congelado. "
                             "Si ya es la hora, agrega --final.")
        if (base / "resumen.csv").exists():
            raise SystemExit(f"Ya se corrio: {base / 'resumen.csv'}. No se repite.")

    dev = "cuda" if torch.cuda.is_available() and not args.cpu else "cpu"
    corridas = args.corridas or sorted(p.parent.name for p in (RAIZ / "runs").glob("R*/mejor.pt"))
    filas = leer_indice()
    trozos = np.load(DATOS / "trozos.npy", mmap_mode="r")
    prueba = datos_de(args.parte, filas, trozos)
    mel = Mel().to(dev)
    tabla = []
    for c in corridas:
        print(f"midiendo {c} en {args.parte}", flush=True)
        tabla.append(evaluar(c, args.parte, filas, trozos, prueba, dev, mel))
    tabla.sort(key=lambda x: -x["f1"])
    escribir_csv(base / "resumen.csv", tabla)

    lineas = [f"# Resultados en {args.parte}", "",
              "Solo aves, una respuesta por grabación. Entre paréntesis, el intervalo del 95 %"
              + (", sorteando por autor." if args.parte == "calle" else "."), "",
              "| Modelo | Aves | Top-1 | Top-3 | F1 macro | Responde | Acierto si responde |",
              "|---|---|---|---|---|---|---|"]
    for x in tabla:
        celdas = [f"{pct(x[k])} ({pct(x[k + '_min'])} a {pct(x[k + '_max'])})" for k in ("top1", "top3")]
        f1 = f"{x['f1']:.3f} ({x['f1_min']:.3f} a {x['f1_max']:.3f})".replace(".", ",")
        lineas.append(f"| {x['corrida']} | {x['aves_n']} | {celdas[0]} | {celdas[1]} | {f1} | "
                      f"{pct(x['responde'])} | {pct(x['acierto_si_responde'])} |")
    if args.parte == "calle":
        lineas += ["", "**Cada autor vale lo mismo** (top-1): "
                   + "; ".join(f"{x['corrida']} {pct(x['top1_por_autor'])}" for x in tabla) + "."]
    if args.parte == "examen":
        lineas += ["", "**No la conozco** (aves que nunca se entrenaron):", "",
                   "| Modelo | Grabaciones | Rechaza | AUROC |", "|---|---|---|---|"]
        lineas += [f"| {x['corrida']} | {x['desconocidas_n']} | {pct(x['desconocidas_rechazadas'])} | "
                   f"{x['auroc_desconocidas']:.3f} |".replace(".", ",") for x in tabla]
    (base / "resumen.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print("\n".join(lineas))


if __name__ == "__main__":
    main()
