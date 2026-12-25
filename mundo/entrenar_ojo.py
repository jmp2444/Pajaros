"""Entrena la cabeza de fotos: del vector de una foto (mundo/ojo.py) a las especies de la lista.

La red base queda congelada. Primero una formula cerrada (LDA en dos niveles): el promedio de las fotos de cada especie,
pesando menos lo que varia entre fotos de una misma ave (la pose, la luz, el fondo) y mas lo que separa una especie de otra.
Cuando una especie tiene pocas fotos, su promedio se acerca a como deberia verse: lo que dicen su nombre (nombres_ojo.py) y
las otras de su genero. Asi tambien quedan las que no tienen ninguna. Al ojo grande se le suma ademas lo que BioCLIP dice
directamente del nombre. Despues unas vueltas de ajuste fino desde ese punto, con un "adaptador" que mueve el vector igual para
todas las especies, y se queda con la mezcla de los dos que mas acierta.
Se escoge con las fotos de "ajuste", que son de otras personas, mirando la foto entera y el recorte como la app. El examen
no se toca aqui.

  .venv-dml/Scripts/python mundo/entrenar_ojo.py
  .venv-dml/Scripts/python mundo/entrenar_ojo.py --red grande                          la del ojo grande, solo para el computador
  .venv-dml/Scripts/python mundo/entrenar_ojo.py --cuantas 50000 --salida _prueba      cuanto ayuda cada foto mas

Con .venv-dml usa la tarjeta grafica; con .venv, la CPU.
Deja mundo/calculos/ojo.npz (u ojo_grande.npz) con: baja, baja_b y sube (el adaptador), w, b, especies (columna -> numero de
especie), w_ave y b_ave (si hay un ave o no; solo el mediano), las fotos con que entreno y la historia. El puntaje sale en la
escala de un logaritmo de probabilidad: asi se pueden juntar los de los dos ojos.
"""
import argparse
import json
import time

import numpy as np
import torch
import torch.nn.functional as F

from comun import CALCULOS, DATOS, aves
from decidir import CABEZAS_FOTO, RECORTE
from fotos import leer_lista
from limpieza import fotos_limpias
from ojo import NOMBRE, PARTES, normalizar
from tarjeta import FILAS, Adam, esperar, tarjeta

LISTAS = ("fotos_mundo", "fotos_extra")


def vectores(parte, campo="vector", listas=LISTAS, red=NOMBRE):
    """(vectores normalizados en 16 bits, especie, id de foto) de las fotos ya vistas de esa parte: "entrena" o "ajuste".
    campo: "vector", la foto entera; "recorte", el recorte del ave."""
    numero = {x["nombre_cientifico"]: i for i, x in enumerate(aves())}
    v, y, ids, ya = [], [], [], set()
    for lista in listas:
        ruta, carpeta = DATOS / f"{lista}.csv.gz", CALCULOS / lista / red
        if not ruta.exists() or not carpeta.exists():
            continue
        de = {int(x["foto"]): numero[x["especie"]] for x in fotos_limpias(leer_lista(ruta, parte), parte)}
        for p in sorted(carpeta.glob(f"{parte}-*.npz")):
            with np.load(p) as z:
                k = [i for i, f in enumerate(z["foto"].tolist()) if f in de and f not in ya] if campo in z else []
                if k:
                    ids += z["foto"][k].tolist()
                    y += [de[f] for f in ids[-len(k):]]
                    v.append(normalizar(z[campo][k], red).astype(np.float16))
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


def nombres():
    """Lo que BioCLIP sabe de cada especie por su nombre: (especies, 1024), de largo 1."""
    with np.load(CALCULOS / "nombres_ojo.npz") as z:
        return F.normalize(torch.from_numpy(sum(z[k] for k in z)), dim=1)


def resumir(x, y, genero):
    """Lo que la formula necesita de las fotos. x: (n, largo); y: especie de cada foto; genero: el de cada especie, desde 0."""
    D, C = x.shape[1], len(genero)
    n, medio = torch.bincount(y, minlength=C).double()[:, None], torch.zeros(C, D)
    for i in range(0, len(x), 20000):
        medio.index_add_(0, y[i:i + 20000], x[i:i + 20000].float())
    medio = medio.double() / n.clamp_min(1)
    dentro = torch.zeros(D, D, dtype=torch.float64)                # lo que varia entre fotos de la misma especie
    for i in range(0, len(x), 20000):
        r = x[i:i + 20000].double() - medio[y[i:i + 20000]]
        dentro += r.T @ r
    return n, medio, dentro / max(len(x) - int((n > 0).sum()), 1), genero


def segun_el_nombre(resumen, t, freno=0.1, partes=10):
    """(como deberia verse cada especie segun su nombre, que parte de las diferencias entre especies explica eso). Es una recta de
    los numeros del nombre a los de la foto, que se aprende con las especies que tienen fotos. Cada especie se adivina con la recta
    de las otras: sus propias fotos no cuentan."""
    n, medio, _, _ = resumen
    t = torch.cat([(t - t.mean(0)).double(), torch.ones(len(t), 1, dtype=torch.float64)], 1)
    con, peso, sale = n[:, 0] > 0, (n / (n + 3))[:, 0], torch.zeros_like(medio)
    grupo = torch.from_numpy(np.random.default_rng(1).permutation(len(t)) % partes)
    for j in range(partes):
        q = con & (grupo != j)
        A = t[q].T * peso[q] @ t[q]
        r = torch.full((len(A),), freno * A.diagonal()[:-1].mean().item(), dtype=torch.float64)
        r[-1] = 0
        sale[grupo == j] = t[grupo == j] @ torch.linalg.solve(A + r.diag(), t[q].T * peso[q] @ medio[q])
    lejos = lambda v: (peso[con] * ((medio - v)[con] ** 2).sum(1)).sum().item()
    return sale, 1 - lejos(sale) / lejos((peso[con, None] * medio[con]).sum(0) / peso[con].sum())


def formula(resumen, freno=1.0, parejo=0.9, previa=None):
    """(w, b) de LDA en dos niveles: genero y especie. freno y parejo: cuanto se redondean las dos matrices de variacion (entre
    fotos y entre especies), que calculadas con pocos ejemplos salen exageradas. previa: como deberia verse cada especie antes de
    mirar sus fotos; sin ella, todas igual."""
    n, medio, dentro, genero = resumen
    (C, D), G, con = medio.shape, int(genero.max()) + 1, n[:, 0] > 0
    uno, si = torch.eye(D, dtype=torch.float64), con.double()[:, None]
    previa = medio[con].mean(0).expand(C, D) if previa is None else previa
    cuantas = torch.zeros(G, 1, dtype=torch.float64).index_add_(0, genero, si)
    hay = cuantas[:, 0] > 0
    del_genero = lambda v: torch.zeros(G, D, dtype=torch.float64).index_add_(0, genero, v * si) / cuantas.clamp_min(1)
    # lo que separa a las especies de un mismo genero, sin contar el ruido de promediar pocas fotos
    propio = (medio - previa) * si
    r = (propio - del_genero(propio)[genero]) * si
    entre = r.T @ r / max(int(con.sum()) - int(hay.sum()), 1) - dentro * (1 / n[con & (cuantas[genero][:, 0] > 1)]).mean()
    # ejes donde lo que varia entre fotos vale parecido en todos y lo que separa especies va de menor a mayor
    raiz = torch.linalg.inv(torch.linalg.cholesky(dentro + freno * dentro.trace() / D * uno))
    entre = raiz @ entre @ raiz.T
    fuerza, ejes = torch.linalg.eigh((1 - parejo) * entre + parejo * entre.trace() / D * uno)
    fuerza, ejes = fuerza.clamp_min(1e-3), ejes.T @ raiz
    foto = ((ejes @ dentro) * ejes).sum(1)                         # lo que mueve una sola foto en cada eje
    z = propio @ ejes.T
    zg, ruido = del_genero(z), (fuerza + foto * (1 / n[con]).mean()) / cuantas.clamp_min(1)
    todos = zg[hay].mean(0)
    ancho = (zg[hay].var(0, correction=0) - ruido[hay].mean(0)).clamp_min(1e-3)
    # el genero con pocas especies se acerca al promedio de todos; el que no tiene ninguna foto, queda ahi
    zg = todos + ancho / (ancho + ruido) * (zg - todos) * hay[:, None]
    z = zg[genero] + n * fuerza / (n * fuerza + foto) * (z - zg[genero]) + previa @ ejes.T
    return (z @ ejes).float(), (-0.5 * (z * z).sum(1)).float()


class Cabeza(torch.nn.Module):
    """puntaje = w x (x + sube x silu(baja x x + baja_b)) + b. Arranca en la formula: "sube" empieza en cero."""

    def __init__(self, w, b, x, adapta, seco):
        super().__init__()
        D, m = w.shape[1], x[torch.randperm(len(x))[:20000]].float()
        self.w, self.b, self.seco = torch.nn.Parameter(w.clone()), torch.nn.Parameter(b.clone()), seco
        self.register_buffer("centro", m.mean(0))
        self.register_buffer("ancho", m.std(0).clamp_min(1e-5))
        self.baja, self.sube = torch.nn.Linear(D, adapta), torch.nn.Linear(adapta, D, bias=False)
        torch.nn.init.zeros_(self.sube.weight)

    def forward(self, x):
        h = F.silu(self.baja((x - self.centro) / self.ancho))
        return (x + self.sube(F.dropout(h, self.seco, self.training)) * self.ancho) @ self.w.T + self.b

    def piezas(self, w0, b0, grado, fuerza):
        """Las matrices para usar, a medio camino entre la formula (fuerza 0) y lo entrenado (fuerza 1)."""
        c = {k: v.detach().cpu() for k, v in self.state_dict().items()}
        baja = c["baja.weight"] / c["ancho"]
        return {"w": w0 + fuerza * (c["w"] * grado - w0), "b": b0 + fuerza * (c["b"] * grado - b0), "baja": baja,
                "baja_b": c["baja.bias"] - baja @ c["centro"], "sube": fuerza * c["sube.weight"] * c["ancho"][:, None]}


class Jurado:
    """Mide con las fotos de ajuste, juntando la foto entera y su recorte como la app. El error es el de la mejor
    temperatura: la temperatura se ajusta despues."""

    GRADOS = (0.5, 0.7, 1.0, 1.4, 2.0, 3.0, 4.0, 5.5, 8.0, 11.0, 16.0)

    def __init__(self, entera, recorte, y, donde="cpu"):
        self.vistas, self.y, self.donde = ((1 - RECORTE, entera), (RECORTE, recorte)), y, donde
        self.igual = 1 / torch.bincount(y)[y].double()
        self.igual /= self.igual.sum()

    @torch.no_grad()
    def medir(self, c):
        """c: {"w", "b"} y, si hay adaptador, {"baja", "baja_b", "sube"}"""
        o, e, c = [], [], {k: v.to(self.donde) for k, v in c.items()}
        for i in range(0, len(self.y), 1024):
            s = 0
            for peso, x in self.vistas:
                x = x[i:i + 1024].to(self.donde).float()
                if "sube" in c:
                    x = x + F.silu(x @ c["baja"].T + c["baja_b"]) @ c["sube"].T
                s = s + peso * (x @ c["w"].T + c["b"])
            y = self.y[i:i + 1024].clamp(max=len(c["b"]) - 1).to(self.donde)[:, None]
            o.append(s.topk(5, 1).indices.cpu())
            e.append(torch.stack([-torch.log_softmax(s / t, 1).gather(1, y)[:, 0].cpu() for t in self.GRADOS]))
        o = torch.cat(o)
        a1, a5 = (o[:, 0] == self.y).double(), (o == self.y[:, None]).any(1).double()
        sirve = (self.y < len(c["b"])).double() * self.igual       # la especie que no esta en la cabeza no cuenta para el error
        error, grado = min(zip((torch.cat(e, 1).double() @ sirve / sirve.sum()).tolist(), self.GRADOS))
        return {"top1": a1.mean().item(), "top5": a5.mean().item(), "especie": (a1 * self.igual).sum().item(), "error": error, "grado": grado}


def texto(m):
    return f"top-1 {m['top1']:.1%}  top-5 {m['top5']:.1%}  por especie {m['especie']:.1%}  error {m['error']:.3f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--red", choices=PARTES, default=NOMBRE)
    ap.add_argument("--vueltas", type=int, default=6)
    ap.add_argument("--lote", type=int, default=6 * FILAS)
    ap.add_argument("--adapta", type=int, default=1024, help="tamano del adaptador")
    ap.add_argument("--seco", type=float, default=0.5, help="parte del adaptador que se apaga al azar")
    ap.add_argument("--paso", type=float, default=5e-4, help="velocidad del adaptador")
    ap.add_argument("--paso-propio", type=float, default=3e-4, help="velocidad de la recta de cada especie, contra su propio tamano")
    ap.add_argument("--freno", type=float, default=0.05)
    ap.add_argument("--suave", type=float, default=0.1)
    ap.add_argument("--hilos", type=int, default=4)
    ap.add_argument("--cuantas", type=int, default=0, help="usa solo esa cantidad de fotos, para ver cuanto ayuda cada foto mas")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--salida", default="")
    args = ap.parse_args()
    torch.set_num_threads(args.hilos)
    torch.manual_seed(42)
    donde, inicio = tarjeta(args.cpu), time.time()
    x, y, ids = vectores("entrena", red=args.red)
    xa, ya, _ = vectores("ajuste", red=args.red)
    xr, yr, _ = vectores("ajuste", "recorte", red=args.red)
    assert (ya == yr).all()
    if args.cuantas:
        k = np.random.default_rng(0).permutation(len(y))[:args.cuantas]
        x, y, ids = x[k], y[k], ids[k]
    hay = np.bincount(y, minlength=len(aves()))
    genero = torch.from_numpy(np.unique([x["nombre_cientifico"].split()[0] for x in aves()], return_inverse=True)[1].astype(np.int64))
    y, juez = torch.from_numpy(y), Jurado(xa, xr, torch.from_numpy(ya), donde)
    print(f"{len(x)} fotos de {(hay > 0).sum()} especies para entrenar, {len(xa)} de {len(set(ya.tolist()))} para ajustar, "
          f"{time.time() - inicio:.0f} s", flush=True)
    resumen, mejor, nombre = resumir(x, y, genero), None, nombres()
    previa, explica = segun_el_nombre(resumen, nombre)
    print(f"el nombre explica {explica:.0%} de lo que separa a las especies", flush=True)

    def probar(que, w0, b0):
        nonlocal mejor
        m = juez.medir({"w": w0, "b": b0})
        print(f"{que}: {texto(m)}  {time.time() - inicio:.0f} s", flush=True)
        if mejor is None or m["error"] < mejor[0]:
            mejor = m["error"], {"w": w0, "b": b0}, 0, 0.0, m
    for freno in (1.0, 3.0, 10.0) if args.red == "grande" else (0.3, 1.0, 3.0):
        for parejo in (0.5, 0.8, 1.0):
            probar(f"formula, freno {freno} parejo {parejo}", *formula(resumen, freno, parejo, previa))
    _, c, _, _, m = mejor
    w0, b0, grado = c["w"], c["b"], m["grado"]
    if args.red == "grande":                                       # aqui el nombre y la foto hablan el mismo idioma: se suma directo
        for cuanto in (50, 100, 150, 200):
            probar(f"formula y {cuanto} x nombre", w0 / grado + cuanto * nombre, b0 / grado)
        _, c, _, _, m = mejor
        w0, b0, grado = c["w"], c["b"], m["grado"]

    # ajuste fino desde ahi. La formula da puntajes grandes: se empieza con la temperatura que mejor queda
    red = Cabeza(w0 / grado, b0 / grado, x, args.adapta, args.seco).to(donde)
    opt = Adam([{"params": [red.w], "paso": args.paso_propio * w0.abs().mean().item() / grado}, {"params": [red.b], "paso": args.paso_propio * 10},
                {"params": [*red.baja.parameters(), *red.sube.parameters()], "paso": args.paso, "freno": args.freno}])
    pasos, van, historia = args.vueltas * (len(x) // args.lote), 0, []
    con_fotos = torch.from_numpy((hay > 0).astype(np.float32))[:, None].to(donde)
    for vuelta in range(1, args.vueltas + 1):
        suma = 0.0
        for k in torch.randperm(len(x)).split(args.lote):
            if len(k) < args.lote:                                 # las que sobran entran en otra vuelta
                continue
            for parte in k.split(FILAS):
                p = torch.log_softmax(red(x[parte].to(donde).float()), 1)
                # nunca se esta seguro del todo: una parte del peso va repartida entre todas
                e = -((1 - args.suave) * p.gather(1, y[parte].to(donde)[:, None])[:, 0] + args.suave * p.mean(1)).sum() / args.lote
                e.backward()
                suma += esperar(e) * args.vueltas / pasos
            # la recta de una especie sin fotos no se toca: solo oiria que ninguna foto es suya
            red.w.grad *= con_fotos
            red.b.grad *= con_fotos[:, 0]
            van += 1
            opt.dar(min(1, van / 50) * max(0.03, 1 - van / pasos))
        for fuerza in (0.25, 0.5, 0.75, 1.0):
            c = red.piezas(w0, b0, grado, fuerza)
            m = juez.medir(c)
            historia.append([vuelta, fuerza, *(round(q, 4) for q in m.values())])
            print(f"vuelta {vuelta} x{fuerza}: perdida {suma:.3f}  {texto(m)}  {time.time() - inicio:.0f} s", flush=True)
            if m["error"] < mejor[0]:
                mejor = m["error"], c, vuelta, fuerza, m
    _, c, vuelta, fuerza, m = mejor
    if "sube" not in c:                                            # gano la formula sola: un adaptador que no hace nada
        c |= {"baja": torch.zeros(1, w0.shape[1]), "baja_b": torch.zeros(1), "sube": torch.zeros(w0.shape[1], 1)}
    c |= {k: c[k] / m["grado"] for k in ("w", "b")}
    ruta = CABEZAS_FOTO[args.red]
    np.savez(ruta.with_stem(ruta.stem + args.salida), **{k: v.numpy().astype(np.float32) for k, v in c.items()}, especies=np.arange(len(hay)),
             fotos=hay, historia=json.dumps(historia), ajustes=json.dumps(vars(args)), entreno=ids,
             **(cabeza_ave(x, xa) if args.red == NOMBRE else {}))
    print(f"LISTA la cabeza de fotos: {(hay > 0).sum()} especies con fotos y {(hay == 0).sum()} solo por su nombre, vuelta {vuelta} x{fuerza}: {texto(m)}")


if __name__ == "__main__":
    main()
