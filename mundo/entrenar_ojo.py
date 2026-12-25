"""Entrena la cabeza propia de cada ojo: de vector de foto a las especies de la lista. Corre en CPU en minutos.

La red base queda congelada. Se escoge todo con las fotos de "ajuste", que son de otras personas y se tomaron
despues de publicarse los modelos base. El examen no se toca aqui.

  python mundo/entrenar_ojo.py --ojo mediano
  python mundo/entrenar_ojo.py --ojo grande --textos       arranca desde los nombres (BioCLIP entiende texto)

Deja mundo/calculos/cabeza_<ojo>.npz con: w, b, especies (columna -> numero de especie), w_ave y b_ave (si hay un ave
o no) y la historia.
"""
import argparse
import json
import time

import numpy as np
import torch
import torch.nn.functional as F

from bajar_fotos import leer_lista
from comun import BASE, CALCULOS, DATOS, aves
from limpieza import limpiar

LISTAS = ("fotos_mundo", "fotos_extra")


def vectores(ojo, parte, listas=LISTAS):
    """(vectores fp16, especie, id de foto) de todas las fotos ya vistas de esa parte."""
    numero = {x["nombre_cientifico"]: i for i, x in enumerate(aves())}
    v, y, ids = [], [], []
    examen = leer_lista(parte="examen") if parte != "examen" else []
    for lista in listas:
        ruta = DATOS / f"{lista}.csv.gz"
        carpeta = CALCULOS / lista / ojo
        if not ruta.exists() or not carpeta.exists():
            continue
        de = {int(x["foto"]): numero[x["especie"]] for x in limpiar(leer_lista(ruta, parte), examen)}
        for p in sorted(carpeta.glob(f"{parte}-*.npz")):
            with np.load(p) as z:
                sirve = np.array([int(f) in de for f in z["foto"]], bool)
                if sirve.any():
                    v.append(z["vector"][sirve].astype(np.float16))
                    ids.append(z["foto"][sirve])
                    y.append(np.array([de[int(f)] for f in ids[-1]], np.int64))
    v, y, ids = np.concatenate(v), np.concatenate(y), np.concatenate(ids)
    _, uno = np.unique(ids, return_index=True)          # una foto repetida en dos lotes cuenta una vez
    return v[uno], y[uno], ids[uno]


def no_aves(ojo, parte):
    """Vectores de fotos donde no hay ningun ave: COCO y otros grupos de iNaturalist."""
    v = [np.load(p)["vector"] for p in sorted((CALCULOS / "fotos_no_aves" / ojo).glob(f"{parte}-*.npz"))]
    return np.concatenate([x for x in v if x.shape[1] > 1]).astype(np.float32) if v else None


def cabeza_ave(x, xa, ojo, norma):
    """(w, b) de una recta que separa ave de no ave. Las aves que mas se parecen a otra cosa pesan igual que las faciles."""
    n, na = no_aves(ojo, "entrena"), no_aves(ojo, "ajuste")
    if n is None:
        return {}
    n = norma(torch.from_numpy(n))
    k = torch.randperm(len(x))[:4 * len(n)]
    z, y = torch.cat([x[k], n]), torch.cat([torch.ones(len(k)), torch.zeros(len(n))])
    peso = torch.where(y > 0, 0.5 / len(k), 0.5 / len(n))
    w, b = torch.zeros(x.shape[1], requires_grad=True), torch.zeros(1, requires_grad=True)
    opt = torch.optim.LBFGS([w, b], max_iter=200, line_search_fn="strong_wolfe")

    def paso():
        opt.zero_grad()
        e = (peso * F.binary_cross_entropy_with_logits(z @ w + b, y, reduction="none")).sum() + 2e-5 * w.pow(2).sum()
        e.backward()
        return e
    opt.step(paso)
    w, b = w.detach(), b.detach()
    if na is not None:
        si, no = xa @ w + b, norma(torch.from_numpy(na)) @ w + b
        corte = si.quantile(0.02)
        print(f"ave o no ave: dejando pasar el 98 % de las aves de ajuste, rechaza {(no < corte).float().mean():.1%} de {len(no)} fotos sin ave", flush=True)
    return {"w_ave": w.numpy(), "b_ave": b.numpy()}


class Norma(torch.nn.Module):
    """Cada mitad del vector (resumen y promedio) se lleva a largo 1 por separado."""

    def __init__(self, partes):
        super().__init__()
        self.partes = partes

    def forward(self, x):
        return torch.cat([F.normalize(p, dim=1) for p in x.chunk(self.partes, 1)], 1) / self.partes ** 0.5


PARTES = {"grande": 1, "mediano": 2, "chico": 2}


def acierto(logits, y):
    o = logits.topk(5, 1).indices
    a1, a5 = (o[:, 0] == y).float(), (o == y[:, None]).any(1).float()
    e, inv = torch.unique(y, return_inverse=True)
    por = torch.zeros(len(e)).index_add_(0, inv, a1) / torch.bincount(inv)
    return a1.mean().item(), a5.mean().item(), por.mean().item()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ojo", required=True, choices=list(PARTES))
    ap.add_argument("--textos", action="store_true")
    ap.add_argument("--vueltas", type=int, default=30)
    ap.add_argument("--lote", type=int, default=2048)
    ap.add_argument("--paso", type=float, default=2e-3)
    ap.add_argument("--decae", type=float, default=1e-4)
    ap.add_argument("--escala", type=float, default=40.0)
    ap.add_argument("--suave", type=float, default=0.1)
    ap.add_argument("--mezcla", type=float, default=0.2)
    ap.add_argument("--hilos", type=int, default=8)
    ap.add_argument("--salida", default="")
    args = ap.parse_args()
    torch.set_num_threads(args.hilos)
    torch.manual_seed(42)
    norma = Norma(PARTES[args.ojo])
    v, y, _ = vectores(args.ojo, "entrena")
    va, ya, _ = vectores(args.ojo, "ajuste")
    x, xa = norma(torch.from_numpy(v).float()), norma(torch.from_numpy(va).float())
    S = len(aves())
    textos = None
    if args.textos:
        t = torch.from_numpy(np.load(BASE / "bioclip25" / "textos.npy")).float()
        textos = F.normalize(t.mean(1), dim=1)
    hay = np.bincount(y, minlength=S)
    especies = np.arange(S) if textos is not None else np.flatnonzero(hay)
    col = np.full(S, -1)
    col[especies] = np.arange(len(especies))
    y, ya0 = torch.from_numpy(col[y]), torch.from_numpy(ya)
    ya_col = torch.from_numpy(np.where(col[ya] >= 0, col[ya], len(especies)))
    print(f"{args.ojo}: {len(x)} fotos de {(hay > 0).sum()} especies para entrenar, {len(xa)} de {len(set(ya0.tolist()))} para ajustar", flush=True)

    # arranque: el promedio de las fotos de cada especie, y el nombre si el ojo entiende texto
    prom = torch.zeros(len(especies), x.shape[1]).index_add_(0, y, x)
    n = torch.from_numpy(hay[especies]).float()[:, None]
    prom = F.normalize(prom, dim=1)
    if textos is not None:
        a1, a5, pe = acierto(xa @ textos.T, ya_col)
        print(f"solo por el nombre, sin entrenar: top-1 {a1:.1%}  top-5 {a5:.1%}  por especie {pe:.1%}", flush=True)
        # con pocas fotos manda el nombre; con muchas, las fotos
        prom = F.normalize((n * prom * 0.25 + textos[especies]) / (n * 0.25 + 1), dim=1)
    a1, a5, pe = acierto(xa @ prom.T, ya_col)
    print(f"promedio de fotos, sin entrenar: top-1 {a1:.1%}  top-5 {a5:.1%}  por especie {pe:.1%}", flush=True)

    w = torch.nn.Parameter(prom.clone())
    b = torch.nn.Parameter(torch.zeros(len(especies)))
    esc = torch.nn.Parameter(torch.tensor(np.log(args.escala), dtype=torch.float32))
    opt = torch.optim.AdamW([{"params": [w], "weight_decay": args.decae}, {"params": [b, esc], "weight_decay": 0.0}], lr=args.paso)
    pasos = args.vueltas * (len(x) // args.lote)
    plan = torch.optim.lr_scheduler.OneCycleLR(opt, [args.paso, args.paso], total_steps=pasos, pct_start=0.1)
    mejor, inicio, historia = (0, None), time.time(), []
    for vuelta in range(1, args.vueltas + 1):
        orden, suma = torch.randperm(len(x)), 0.0
        for i in range(0, len(x) - args.lote + 1, args.lote):
            k = orden[i:i + args.lote]
            xb, yb = x[k], y[k]
            if args.mezcla:
                lam = float(np.random.beta(args.mezcla, args.mezcla))
                otro = torch.randperm(len(k))
                xb = norma(lam * xb + (1 - lam) * xb[otro])
            s = esc.exp() * xb @ w.T + b
            perdida = F.cross_entropy(s, yb, label_smoothing=args.suave)
            if args.mezcla:
                perdida = lam * perdida + (1 - lam) * F.cross_entropy(s, yb[otro], label_smoothing=args.suave)
            opt.zero_grad(set_to_none=True)
            perdida.backward()
            opt.step()
            plan.step()
            suma += perdida.item()
        with torch.no_grad():
            a1, a5, pe = acierto(esc.exp() * xa @ w.T + b, ya_col)
        historia.append([vuelta, round(a1, 4), round(a5, 4), round(pe, 4)])
        if pe > mejor[0]:
            mejor = (pe, ((esc.exp() * w).detach().clone(), b.detach().clone(), vuelta))
        if vuelta % 3 == 0 or vuelta == args.vueltas:
            print(f"vuelta {vuelta}: perdida {suma / max(len(x) // args.lote, 1):.3f}  top-1 {a1:.1%}  top-5 {a5:.1%}  "
                  f"por especie {pe:.1%}  escala {esc.exp().item():.0f}  {time.time() - inicio:.0f} s", flush=True)
    w, b, vuelta = mejor[1]
    np.savez(CALCULOS / f"cabeza_{args.ojo}{args.salida}.npz", w=w.numpy().astype(np.float32), b=b.numpy().astype(np.float32),
             especies=especies, fotos=hay[especies], historia=json.dumps(historia), ajustes=json.dumps(vars(args)),
             **cabeza_ave(x, xa, args.ojo, norma))
    print(f"LISTA la cabeza de {args.ojo}: {len(especies)} especies, mejor vuelta {vuelta}, por especie {mejor[0]:.1%} en ajuste")


if __name__ == "__main__":
    main()
