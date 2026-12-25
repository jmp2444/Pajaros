"""Entrena la cabeza de fotos: del vector de una foto (mundo/ojo.py) a las especies de la lista.

La red base queda congelada. Primero una formula cerrada (LDA en dos niveles): el promedio de las fotos de cada especie,
acercado al de su genero cuando tiene pocas, pesando menos lo que varia entre fotos de una misma ave (la pose, la luz,
el fondo) y mas lo que separa una especie de otra. Despues unas vueltas de ajuste fino desde ese punto, y se queda con
la mezcla de los dos que mas acierta.
Se escoge con las fotos de "ajuste", que son de otras personas. El examen no se toca aqui.

  .venv-dml/Scripts/python mundo/entrenar_ojo.py
  .venv-dml/Scripts/python mundo/entrenar_ojo.py --cuantas 50000 --salida _prueba      cuanto ayuda cada foto mas

Con .venv-dml usa la tarjeta grafica; con .venv, la CPU.
Deja mundo/calculos/ojo.npz con: w, b, especies (columna -> numero de especie), w_ave y b_ave (si hay un ave o no) y la
historia.
"""
import argparse
import json
import time

import numpy as np
import torch
import torch.nn.functional as F

from comun import CALCULOS, DATOS, aves
from fotos import leer_lista
from limpieza import limpiar
from ojo import NOMBRE, normalizar
from tarjeta import Adam, esperar, tarjeta

LISTAS = ("fotos_mundo", "fotos_extra")


def vectores(parte, campo="vector", listas=LISTAS):
    """(vectores normalizados en 16 bits, especie, id de foto) de todas las fotos ya vistas de esa parte.
    campo: "vector", la foto entera; "recorte", el recorte del ave."""
    numero = {x["nombre_cientifico"]: i for i, x in enumerate(aves())}
    v, y, ids, ya = [], [], [], set()
    # lo que entrena no puede parecerse a nada del examen ni de ajuste; lo de ajuste, a nada del examen
    aparte = [x for p in {"entrena": ("examen", "ajuste"), "ajuste": ("examen",)}.get(parte, ()) for x in leer_lista(parte=p)]
    for lista in listas:
        ruta, carpeta = DATOS / f"{lista}.csv.gz", CALCULOS / lista / NOMBRE
        if not ruta.exists() or not carpeta.exists():
            continue
        de = {int(x["foto"]): numero[x["especie"]] for x in limpiar(leer_lista(ruta, parte), aparte)}
        for p in sorted(carpeta.glob(f"{parte}-*.npz")):
            with np.load(p) as z:
                k = [i for i, f in enumerate(z["foto"].tolist()) if f in de and f not in ya] if campo in z else []
                if k:
                    ids += z["foto"][k].tolist()
                    y += [de[f] for f in ids[-len(k):]]
                    v.append(normalizar(z[campo][k]).astype(np.float16))
                    ya |= set(ids[-len(k):])
    return torch.from_numpy(np.concatenate(v)), np.array(y, np.int64), np.array(ids, np.int64)


def no_aves(parte):
    """Vectores de fotos donde no hay ningun ave: COCO y otros grupos de iNaturalist."""
    v = [np.load(p)["vector"] for p in sorted((CALCULOS / "fotos_no_aves" / NOMBRE).glob(f"{parte}-*.npz"))]
    return torch.from_numpy(normalizar(np.concatenate(v))) if v else None


def cabeza_ave(x, xa):
    """(w, b) de una recta que separa ave de no ave. Las aves y lo demas pesan igual."""
    n, na = no_aves("entrena"), no_aves("ajuste")
    k = torch.randperm(len(x))[:4 * len(n)]
    z, y = torch.cat([x[k].float(), n]), torch.cat([torch.ones(len(k)), torch.zeros(len(n))])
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
        si, no = xa.float() @ w + b, na @ w + b
        corte = si.quantile(0.02)
        print(f"ave o no ave: dejando pasar el 98 % de las aves de ajuste, rechaza {(no < corte).float().mean():.1%} de {len(no)} fotos sin ave", flush=True)
    return {"w_ave": w.numpy(), "b_ave": b.numpy()}


def resumir(x, y, genero):
    """Lo que la formula necesita de las fotos. x: (n, largo); y: columna de cada foto; genero: el de cada columna, desde 0."""
    D, C = x.shape[1], len(genero)
    n, medio = torch.bincount(y, minlength=C).double()[:, None], torch.zeros(C, D)
    for i in range(0, len(x), 20000):
        medio.index_add_(0, y[i:i + 20000], x[i:i + 20000].float())
    medio = medio.double() / n
    dentro = torch.zeros(D, D, dtype=torch.float64)                # lo que varia entre fotos de la misma especie
    for i in range(0, len(x), 20000):
        r = x[i:i + 20000].double() - medio[y[i:i + 20000]]
        dentro += r.T @ r
    return n, medio, dentro / max(len(x) - C, 1), genero


def formula(resumen, freno=1.0, parejo=0.9):
    """(w, b) de LDA en dos niveles: genero y especie. freno y parejo: cuanto se redondean las dos matrices de variacion
    (entre fotos y entre especies), que calculadas con pocos ejemplos salen exageradas."""
    n, medio, dentro, genero = resumen
    (C, D), G = medio.shape, int(genero.max()) + 1
    del_genero = lambda v: torch.zeros(G, D, dtype=torch.float64).index_add_(0, genero, v) / cuantas
    cuantas, uno = torch.bincount(genero, minlength=G).double()[:, None], torch.eye(D, dtype=torch.float64)
    # lo que separa a las especies de un mismo genero, sin contar el ruido de promediar pocas fotos
    r = medio - del_genero(medio)[genero]
    entre = r.T @ r / max(C - G, 1) - dentro * (1 / n[cuantas[genero][:, 0] > 1]).mean()
    # ejes donde lo que varia entre fotos vale parecido en todos y lo que separa especies va de menor a mayor
    raiz = torch.linalg.inv(torch.linalg.cholesky(dentro + freno * dentro.trace() / D * uno))
    entre = raiz @ entre @ raiz.T
    fuerza, ejes = torch.linalg.eigh((1 - parejo) * entre + parejo * entre.trace() / D * uno)
    fuerza, ejes = fuerza.clamp_min(1e-3), ejes.T @ raiz
    foto = ((ejes @ dentro) * ejes).sum(1)                         # lo que mueve una sola foto en cada eje
    z = medio @ ejes.T
    zg, ruido = del_genero(z), (fuerza + foto * (1 / n).mean()) / cuantas
    ancho = (zg.var(0, correction=0) - ruido.mean(0)).clamp_min(1e-3)
    zg = zg.mean(0) + ancho / (ancho + ruido) * (zg - zg.mean(0))   # el genero con pocas especies se acerca al promedio de todas
    z = zg[genero] + n * fuerza / (n * fuerza + foto) * (z - zg[genero])
    return (z @ ejes).float(), (-0.5 * (z * z).sum(1)).float()


class Jurado:
    """Mide con las fotos de ajuste. El error es el de la mejor temperatura: la temperatura se ajusta despues."""

    GRADOS = (0.5, 0.7, 1.0, 1.4, 2.0, 3.0, 4.0, 5.5, 8.0, 11.0, 16.0)

    def __init__(self, x, y, donde="cpu"):
        self.x, self.y, self.donde = x, y, donde
        self.igual = 1 / torch.bincount(y)[y].double()
        self.igual /= self.igual.sum()

    @torch.no_grad()
    def medir(self, w, b):
        o, e, w, b = [], [], w.to(self.donde), b.to(self.donde)
        for i in range(0, len(self.x), 1024):
            s = self.x[i:i + 1024].to(self.donde).float() @ w.T + b
            y = self.y[i:i + 1024].clamp(max=len(b) - 1).to(self.donde)[:, None]
            o.append(s.topk(5, 1).indices.cpu())
            e.append(torch.stack([-torch.log_softmax(s / t, 1).gather(1, y)[:, 0].cpu() for t in self.GRADOS]))
        o = torch.cat(o)
        a1, a5 = (o[:, 0] == self.y).double(), (o == self.y[:, None]).any(1).double()
        sirve = (self.y < len(b)).double() * self.igual            # la especie que no esta en la cabeza no cuenta para el error
        error, grado = min(zip((torch.cat(e, 1).double() @ sirve / sirve.sum()).tolist(), self.GRADOS))
        return {"top1": a1.mean().item(), "top5": a5.mean().item(), "especie": (a1 * self.igual).sum().item(), "error": error, "grado": grado}


def texto(m):
    return f"top-1 {m['top1']:.1%}  top-5 {m['top5']:.1%}  por especie {m['especie']:.1%}  error {m['error']:.3f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vueltas", type=int, default=6)
    ap.add_argument("--lote", type=int, default=1024)
    ap.add_argument("--paso", type=float, default=3e-4)
    ap.add_argument("--suave", type=float, default=0.1)
    ap.add_argument("--hilos", type=int, default=4)
    ap.add_argument("--cuantas", type=int, default=0, help="usa solo esa cantidad de fotos, para ver cuanto ayuda cada foto mas")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--salida", default="")
    args = ap.parse_args()
    torch.set_num_threads(args.hilos)
    torch.manual_seed(42)
    donde, inicio = tarjeta(args.cpu), time.time()
    x, y, ids = vectores("entrena")
    xa, ya, _ = vectores("ajuste", "recorte")
    if args.cuantas:
        k = np.random.default_rng(0).permutation(len(y))[:args.cuantas]
        x, y, ids = x[k], y[k], ids[k]
    S = len(aves())
    hay = np.bincount(y, minlength=S)
    especies = np.flatnonzero(hay)
    col = np.full(S, len(especies), np.int64)
    col[especies] = np.arange(len(especies))
    genero = torch.from_numpy(np.unique([aves()[e]["nombre_cientifico"].split()[0] for e in especies], return_inverse=True)[1].astype(np.int64))
    y, juez = torch.from_numpy(col[y]), Jurado(xa, torch.from_numpy(col[ya]), donde)
    print(f"{len(x)} fotos de {len(especies)} especies para entrenar, {len(xa)} de {len(set(ya.tolist()))} para ajustar, "
          f"{time.time() - inicio:.0f} s", flush=True)
    resumen, mejor = resumir(x, y, genero), None
    for freno in (0.3, 1.0, 3.0):
        for parejo in (0.5, 0.8, 1.0):
            w0, b0 = formula(resumen, freno, parejo)
            m = juez.medir(w0, b0)
            print(f"formula, freno {freno} parejo {parejo}: {texto(m)}  {time.time() - inicio:.0f} s", flush=True)
            if mejor is None or m["error"] < mejor[0]:
                mejor = m["error"], w0, b0, 0, 0.0, m
    _, w0, b0, _, _, m = mejor

    # ajuste fino desde ahi. La formula da puntajes grandes: se empieza con la temperatura que mejor queda
    grado = m["grado"]
    w, b = torch.nn.Parameter((w0 / grado).to(donde)), torch.nn.Parameter((b0 / grado).to(donde))
    opt = Adam([{"params": [w], "paso": args.paso * w0.abs().mean().item() / grado}, {"params": [b], "paso": args.paso * 10}])
    pasos, van, historia = args.vueltas * -(-len(x) // args.lote), 0, []
    for vuelta in range(1, args.vueltas + 1):
        suma = 0.0
        for k in torch.randperm(len(x)).split(args.lote):
            p = torch.log_softmax(x[k].to(donde).float() @ w.T + b, 1)
            # nunca se esta seguro del todo: una parte del peso va repartida entre todas
            e = -((1 - args.suave) * p.gather(1, y[k].to(donde)[:, None])[:, 0] + args.suave * p.mean(1)).mean()
            e.backward()
            van += 1
            opt.dar(min(1, van / 50) * max(0.03, 1 - van / pasos))
            suma += esperar(e) * len(k)
        for fuerza in (0.25, 0.5, 1.0):
            wf, bf = w0 + fuerza * (w.detach().cpu() * grado - w0), b0 + fuerza * (b.detach().cpu() * grado - b0)
            m = juez.medir(wf, bf)
            historia.append([vuelta, fuerza, *(round(q, 4) for q in m.values())])
            print(f"vuelta {vuelta} x{fuerza}: perdida {suma / len(x):.3f}  {texto(m)}  {time.time() - inicio:.0f} s", flush=True)
            if m["error"] < mejor[0]:
                mejor = m["error"], wf, bf, vuelta, fuerza, m
    _, w, b, vuelta, fuerza, m = mejor
    np.savez(CALCULOS / f"ojo{args.salida}.npz", w=w.numpy().astype(np.float32), b=b.numpy().astype(np.float32),
             especies=especies, fotos=hay[especies], historia=json.dumps(historia), ajustes=json.dumps(vars(args)), entreno=ids, **cabeza_ave(x, xa))
    print(f"LISTA la cabeza de fotos: {len(especies)} especies, vuelta {vuelta} x{fuerza}: {texto(m)}")


if __name__ == "__main__":
    main()
