"""Entrena nuestra cabeza de sonido: una correccion sobre lo que ya dicen los modelos originales.

  cada ventana:    s = a x BirdNET + c x Perch + W x vector + b
  la grabacion:    logaritmo del promedio de exp(s) entre ventanas (manda el mejor momento) + el lugar

W arranca en cero, asi que el punto de partida es exactamente el de los modelos originales. En "doble" la parte de
Perch arranca copiando su cabeza original (que pesa 360 MB) con una recta que la imita a partir del vector.
Se entrena con la "escuela" (mundo/listar_escuela.py) y con parte de "ajuste"; se escoge con personas de "ajuste"
que no entrenan. El examen no se toca aqui.

  python mundo/entrenar_oido.py navegador            BirdNET liviano: W se funde con su cabeza y no pesa mas
  python mundo/entrenar_oido.py doble                BirdNET liviano + el vector de Perch: tambien cabe en el navegador
  python mundo/entrenar_oido.py completo             BirdNET entero + Perch entero, en este computador
  python mundo/entrenar_oido.py navegador --tanteo   prueba rapida, sin la escuela

Deja mundo/calculos/oido_<nombre>.npz
"""
import argparse
import hashlib
import json
import time

import numpy as np
import torch
import torch.nn.functional as F

from comun import CALCULOS, DATOS, aves, leer
from decidir import SIN_SALIDA, conoce, log_softmax
from limpieza import limpiar
from listar_sonido import persona
from lugar import Lugar

S = len(aves())
NUM = {x["nombre_cientifico"]: i for i, x in enumerate(aves())}
MODELOS = {"navegador": ("birdnet",), "doble": ("birdnet", "perch"), "completo": ("birdnet", "perch")}
LIVIANOS = ("navegador", "doble")                # parten de la cabeza lineal de BirdNET, no de los modelos enteros
FONDO = {"birdnet": -14.0, "perch": -22.0}       # valor de las especies que no estan entre las 256 mayores
VENT = 6


def para_validar(autor):
    """Una de cada cuatro personas de ajuste queda aparte para escoger la correccion."""
    return hashlib.sha256(f"valida-{persona(autor)}".encode()).digest()[0] % 4 == 0


def ventanas_de(lista, modelo, ids, con_cifras):
    """{posicion: (k, v, vector)} con las ventanas de cada grabacion."""
    pos, sale = {r: i for i, r in enumerate(ids)}, {}
    for p in sorted((CALCULOS / lista / modelo).glob("0*.npz")):
        with np.load(p) as z:
            if "vector" not in z:
                continue
            quien, vec = z["id"], z["vector"]
            if not con_cifras:
                k = v = np.zeros((len(vec), 0))
            elif "logits" in z:
                x = z["logits"].astype(np.float32)
                x = log_softmax(x) if modelo == "perch" else x
                k = np.argpartition(-x, 256, 1)[:, :256]
                v = np.take_along_axis(x, k, 1)
            else:
                k, v = z["k"].astype(np.int64), z["v"].astype(np.float32)
                v = log_softmax(v) if modelo == "perch" else v      # las 256 mayores tienen casi toda la torta
        corte = np.flatnonzero(np.r_[True, quien[1:] != quien[:-1], True])
        for a, b in zip(corte[:-1], corte[1:]):
            i = pos.get(quien[a])
            if i is not None:
                b = min(b, a + VENT)
                sale[i] = (k[a:b].astype(np.int32), v[a:b].astype(np.float16), vec[a:b])
    return sale


def imitar_perch(listas, filtro, freno=30.0):
    """(w, b): la recta que mejor imita, a partir del vector de Perch, el puntaje que Perch le da a cada especie.
    No usa las especies anotadas, solo lo que dice Perch, y nada de las personas que validan."""
    sirve, A, C = conoce("perch"), 0, 0
    for lista, parte in listas:
        ids = {x["id"] for x in leer(DATOS / f"{lista}.csv") if x["parte"] == parte and filtro(x)}
        for p in sorted((CALCULOS / lista / "perch").glob("0*.npz")):
            with np.load(p) as z:
                if "vector" not in z:
                    continue
                q = np.array([i in ids for i in z["id"].tolist()])
                v = z["vector"][q].astype(np.float32)
                if "logits" in z:
                    y = log_softmax(z["logits"][q].astype(np.float32))
                else:
                    k = log_softmax(z["v"][q].astype(np.float32))
                    y = np.full((len(v), S), -16.0, np.float32)
                    np.put_along_axis(y, z["k"][q].astype(np.int64), k, 1)
            y = np.maximum(y[:, sirve], -16.0)
            x = np.concatenate([v, np.ones((len(v), 1), np.float32)], 1)
            A, C = A + x.T.astype(np.float64) @ x, C + x.T @ y
    escala = np.diag(A)[:-1].mean()
    r = np.linalg.solve(A + np.diag(np.r_[np.full(len(A) - 1, freno * escala / A[-1, -1]), 0]), C)
    w, b = np.zeros((S, r.shape[0] - 1), np.float32), np.full(S, -16.0, np.float32)
    w[sirve], b[sirve] = r[:-1].T, r[-1]
    return w, b


def fecha_util(f):
    return f[:10] if len(f) >= 10 and f[5:7] not in ("00", "") and f[8:10] != "00" else "2026-06-15"


class Datos:
    """Grabaciones con todas sus ventanas, su especie y su lugar."""

    def __init__(self, listas, modelos, con_cifras, filtro=lambda x: True, solo=None):
        self.filas, self.modelos, self.con_cifras = [], modelos, con_cifras
        partes = {m: [] for m in modelos}
        examen = [x for x in leer(DATOS / "prueba_sonido.csv") if x["parte"] == "examen"]
        for lista, parte in listas:
            f = [x for x in leer(DATOS / f"{lista}.csv") if x["parte"] == parte and filtro(x) and x["especie"] in NUM and (solo is None or x["id"] in solo)]
            f = limpiar(f, examen)                     # ni el mismo pajaro el mismo dia en el mismo sitio
            g = {m: ventanas_de(lista, m, [x["id"] for x in f], con_cifras) for m in modelos}
            hay = [i for i in range(len(f)) if all(i in g[m] for m in modelos)]
            self.filas += [f[i] for i in hay]
            for m in modelos:
                partes[m] += [g[m][i] for i in hay]
        n = np.array([min(len(partes[m][i][2]) for m in modelos) for i in range(len(self.filas))])
        self.ini = np.r_[0, np.cumsum(n)]
        self.y = torch.tensor([NUM[x["especie"]] for x in self.filas])
        junta = lambda m, j: np.concatenate([t[j][:q] for t, q in zip(partes[m], n)])
        self.k = {m: torch.from_numpy(junta(m, 0)) for m in modelos} if con_cifras else {}
        self.v = {m: torch.from_numpy(junta(m, 1)) for m in modelos} if con_cifras else {}
        self.vec = {m: torch.from_numpy(junta(m, 2)) for m in modelos}
        lat = np.array([float(x["lat"] or "nan") for x in self.filas])
        lon = np.array([float(x["lon"] or "nan") for x in self.filas])
        ok, lugar = np.flatnonzero(~np.isnan(lat) & ~np.isnan(lon)), Lugar()
        # el lugar se guarda en 8 bits (logaritmo): 45.000 grabaciones x 11.131 especies caben en 500 MB
        self.g = np.zeros((len(self.filas), S), np.uint8)
        for i in range(0, len(ok), 500):
            j = ok[i:i + 500]
            self.g[j] = a_byte(lugar.probabilidad(lat[j], lon[j], [fecha_util(self.filas[t]["fecha"]) for t in j]))

    def ventanas(self, i, azar=None, tope=VENT):
        """Indices de las ventanas de las grabaciones i, y a cual grabacion pertenece cada una."""
        cual, de = [], []
        for n, r in enumerate(i.tolist()):
            w = np.arange(self.ini[r], self.ini[r + 1])
            if azar is not None and len(w) > tope:
                w = azar.choice(w, tope, replace=False)
            cual.append(w)
            de.append(np.full(len(w), n))
        return torch.from_numpy(np.concatenate(cual)), torch.from_numpy(np.concatenate(de))


def a_byte(g):
    """Probabilidad de lugar -> 0 (sin dato) o 1 a 255 en escala de logaritmo entre 1e-6 y 1."""
    b = np.round((np.log(np.maximum(np.nan_to_num(g, nan=1.0), 1e-6)) / -np.log(1e-6) + 1) * 254) + 1
    return np.where(np.isnan(g), 0, b).astype(np.uint8)


def de_byte(b):
    """(logaritmo de la probabilidad, mascara de sin dato)"""
    b = torch.from_numpy(b)
    return ((b.float() - 1) / 254 - 1) * float(-np.log(1e-6)), b == 0


class Oido(torch.nn.Module):
    """La mezcla de los modelos originales mas la correccion. En cada paso solo compiten las especies que tienen
    alguna opcion (las 15 mejores de cada ventana y las correctas del lote): da casi lo mismo y es mucho mas rapido."""

    def __init__(self, nombre, d, perch=None):
        super().__init__()
        self.nombre, self.modelos, self.liviano = nombre, d.modelos, nombre in LIVIANOS
        base = ("birdnet",) if self.liviano else d.modelos
        P = lambda x: torch.nn.Parameter(torch.tensor(float(x)))
        self.peso = torch.nn.ParameterDict({m: P(np.log(0.15 if m == "perch" else 0.85)) for m in base})
        self.neutro = torch.nn.ParameterDict({m: P(-8.0) for m in base})
        self.lugar_peso, self.lugar_piso, self.lugar_nada = P(np.log(0.5)), P(np.log(1e-4)), P(np.log(0.02))
        # cada numero del vector se centra y se escala: la correccion aprende parejo en los dos modelos
        self.centro, self.escala = {}, {}
        for m in d.modelos:
            q = d.vec[m][torch.randperm(len(d.vec[m]))[:20000]].float()
            self.centro[m], self.escala[m] = q.mean(0), 1 / (q.std(0).clamp_min(1e-4) * q.shape[1] ** 0.5)
        self.w = torch.nn.Embedding(S, sum(d.vec[m].shape[1] for m in d.modelos), sparse=True)
        self.b = torch.nn.Embedding(S, 1, sparse=True)
        torch.nn.init.zeros_(self.w.weight)
        torch.nn.init.zeros_(self.b.weight)
        self.sabe = {m: torch.from_numpy(conoce(m)) for m in d.modelos}
        if self.liviano:
            z = np.load(CALCULOS / "cabeza_original.npz")
            self.w0, self.b0 = torch.zeros(S, 1280), torch.full((S,), SIN_SALIDA)
            self.w0[z["especies"]], self.b0[z["especies"]] = torch.from_numpy(z["w"].astype(np.float32)), torch.from_numpy(z["b"])
        self.imita = None if perch is None else tuple(torch.from_numpy(x) for x in perch)
        if self.imita:
            self.peso["perch"] = P(np.log(0.15))

    def mezcla(self):
        return [*self.peso.parameters(), *self.neutro.parameters(), self.lugar_peso, self.lugar_piso, self.lugar_nada]

    def original(self, d, j, c):
        """Lo que dicen los modelos originales en las ventanas j de las especies c."""
        if self.liviano:
            s = self.peso["birdnet"].exp() * (d.vec["birdnet"][j].float() @ self.w0[c].T + self.b0[c])
            if self.imita:
                s = s + self.peso["perch"].exp() * (d.vec["perch"][j].float() @ self.imita[0][c].T + self.imita[1][c])
            return s
        s = 0
        for m in self.modelos:
            x = torch.full((len(j), S), FONDO[m]).scatter_(1, d.k[m][j].long(), d.v[m][j].float())[:, c]
            s = s + self.peso[m].exp() * torch.where(self.sabe[m][c], x, self.neutro[m].clamp(-14, -3))
        return s

    def mejores(self, d, cuantas=15):
        """Las especies con mas opcion en cada ventana, segun los modelos originales."""
        if not self.liviano:
            return torch.cat([torch.gather(d.k[m].long(), 1, d.v[m].float().topk(cuantas, 1).indices) for m in self.modelos], 1)
        todas = torch.arange(S)
        with torch.no_grad():
            return torch.cat([self.original(d, j, todas).topk(cuantas, 1).indices for j in torch.arange(len(d.vec["birdnet"])).split(1500)])

    def forward(self, d, i, c, con_lugar, azar=None, corrige=True, tope=VENT):
        j, de = d.ventanas(i, azar, tope)
        s = self.original(d, j, c)
        if corrige:
            z = torch.cat([(d.vec[m][j].float() - self.centro[m]) * self.escala[m] for m in self.modelos], 1)
            s = s + z @ self.w(c).T + self.b(c)[:, 0]
        m = torch.full((len(i), len(c)), -1e9).index_reduce_(0, de, s.detach(), "amax")
        t = torch.zeros(len(i), len(c)).index_add_(0, de, (s - m[de]).exp())
        s = m + torch.log(t / torch.bincount(de, minlength=len(i))[:, None])
        return s + self.del_lugar(d, i, c) if con_lugar else s

    def del_lugar(self, d, i, c):
        lg, nada = de_byte(d.g[i.numpy()][:, c.numpy()])
        return self.lugar_peso.exp() * torch.where(nada, self.lugar_nada.clamp(-7, -1.5),
                                                   torch.maximum(lg, self.lugar_piso.clamp(-13, -3)))

    def perdida(self, d, i, top, con_lugar, azar, corrige, tope, peso, freno=0.0):
        j, _ = d.ventanas(i)
        c = torch.unique(torch.cat([d.y[i], top[j].reshape(-1)]))
        s = self(d, i, c, con_lugar, azar, corrige, tope)
        e = (peso[i] * F.cross_entropy(s, torch.searchsorted(c, d.y[i]), reduction="none")).mean()
        return e + freno * self.w(c).pow(2).sum(1).mean() if corrige and freno else e


def evaluar(red, d, corrige=True, gente=None):
    """{con lugar: medidas} contra las 11.131 especies."""
    notas, todas = {False: [], True: []}, torch.arange(S)
    with torch.no_grad():
        for i in torch.arange(len(d.y)).split(200):
            s = red(d, i, todas, False, corrige=corrige)
            for l in (False, True):
                q = s + red.del_lugar(d, i, todas) if l else s
                o = q.topk(5, 1).indices
                notas[l].append(torch.stack([(o[:, 0] == d.y[i]).float(), (o == d.y[i][:, None]).any(1).float(),
                                             F.cross_entropy(q, d.y[i], reduction="none")]))
    igual = 1 / np.bincount(d.y.numpy(), minlength=S)[d.y.numpy()]
    sale = {}
    for l, t in notas.items():
        a1, a5, nll = torch.cat(t, 1).numpy()
        p = lambda v, w: float(np.average(v, weights=w))
        sale[l] = {"especie": p(a1, igual), "especie5": p(a5, igual), "gente": p(a1, gente), "gente5": p(a5, gente),
                   "error": (p(nll, igual) + p(nll, gente)) / 2}
    return sale


def texto(m):
    return (f"por especie {m['especie']:.1%} (top-5 {m['especie5']:.1%})  gente {m['gente']:.1%} (top-5 {m['gente5']:.1%})  "
            f"error {m['error']:.3f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("nombre", choices=list(MODELOS))
    ap.add_argument("--tanteo", action="store_true")
    ap.add_argument("--vueltas", type=int, default=8)
    ap.add_argument("--lote", type=int, default=256)
    ap.add_argument("--paso", type=float, default=0.002)
    ap.add_argument("--freno", type=float, default=1e-3)
    ap.add_argument("--tope", type=int, default=3, help="ventanas por grabacion en cada vuelta")
    ap.add_argument("--hilos", type=int, default=6)
    ap.add_argument("--sin-imitar", action="store_true", help="doble: la parte de Perch arranca en cero")
    args = ap.parse_args()
    torch.set_num_threads(args.hilos)
    torch.manual_seed(0)
    azar = np.random.default_rng(0)
    modelos, cifras = MODELOS[args.nombre], args.nombre not in LIVIANOS
    # todas las variantes se comparan con las mismas grabaciones: las que ya oyeron los dos modelos
    solo = set.intersection(*[{i for p in (CALCULOS / "prueba_sonido" / m).glob("0*.npz") for i in np.load(p)["id"].tolist()}
                              for m in ("birdnet", "perch")])
    val = Datos([("prueba_sonido", "ajuste")], modelos, cifras, lambda x: para_validar(x["autor"]), solo)
    listas = [("prueba_sonido", "ajuste")] + ([] if args.tanteo else [("escuela_sonido", "entrena")])
    d = Datos(listas, modelos, cifras, lambda x: not para_validar(x["autor"]))
    from medidas import como_graba_la_gente
    gente = como_graba_la_gente(val.filas)
    print(f"{args.nombre}: entrena con {len(d.y)} grabaciones ({d.ini[-1]} ventanas) de {len(d.y.unique())} especies; valida con "
          f"{len(val.y)} de {len(val.y.unique())} especies y {len({x['autor'] for x in val.filas})} personas", flush=True)
    perch = imitar_perch(listas, lambda x: not para_validar(x["autor"])) if args.nombre == "doble" and not args.sin_imitar else None
    red = Oido(args.nombre, d, perch)
    top = red.mejores(d)
    # cada especie pesa parecido, sin que las de una sola grabacion manden demasiado
    peso = torch.from_numpy(1 / np.bincount(d.y.numpy(), minlength=S)[d.y.numpy()] ** 0.5).float()
    peso = peso / peso.mean()
    donde = np.flatnonzero([x["fecha"] >= "2026-04" for x in d.filas])     # la mezcla se ajusta con lo que nadie ha oido
    opt, inicio = torch.optim.Adam(red.mezcla(), lr=0.04), time.time()
    for paso in range(100):
        e = red.perdida(d, torch.from_numpy(azar.choice(donde, 192)), top, paso % 2 == 0, azar, False, 3, peso)
        opt.zero_grad()
        e.backward()
        opt.step()
    antes = evaluar(red, val, False, gente)
    for l in (False, True):
        print(f"  original, {'con' if l else 'sin'} lugar   {texto(antes[l])}  {time.time() - inicio:.0f} s", flush=True)
    raras = torch.optim.SparseAdam([red.w.weight, red.b.weight], lr=args.paso)
    opt = torch.optim.Adam(red.mezcla(), lr=0.001)
    pasos, n = args.vueltas * -(-len(d.y) // args.lote), 0
    mejor, nota = None, 9e9
    for vuelta in range(1, args.vueltas + 1):
        for i in torch.from_numpy(azar.permutation(len(d.y))).split(args.lote):
            raras.param_groups[0]["lr"] = args.paso * min(1, (n + 1) / 30) * max(0.05, 1 - n / pasos)
            e = red.perdida(d, i, top, n % 2 == 0, azar, True, args.tope, peso, args.freno)
            raras.zero_grad()
            opt.zero_grad()
            e.backward()
            raras.step()
            opt.step()
            n += 1
        m = evaluar(red, val, True, gente)
        print(f"  vuelta {vuelta}  sin lugar {m[False]['especie']:.1%} / {m[False]['gente']:.1%}  con lugar {texto(m[True])}  "
              f"{time.time() - inicio:.0f} s", flush=True)
        if m[True]["error"] + m[False]["error"] < nota:
            nota = m[True]["error"] + m[False]["error"]
            mejor = ({k: v.detach().clone() for k, v in red.state_dict().items()}, vuelta, m)
    estado, vuelta, m = mejor
    for l in (False, True):
        print(f"{'con' if l else 'sin'} lugar: antes   {texto(antes[l])}\n           despues {texto(m[l])}")
    if args.tanteo:
        return
    # la correccion se guarda lista para usar sobre el vector crudo: w x vector + b
    esc, cen = torch.cat([red.escala[k] for k in modelos]), torch.cat([red.centro[k] for k in modelos])
    w = estado["w.weight"] * esc
    b = estado["b.weight"][:, 0] - w @ cen
    if red.imita:                                   # la imitacion de Perch queda sumada en la misma matriz
        w[:, -red.imita[0].shape[1]:] += estado["peso.perch"].exp() * red.imita[0]
        b = b + estado["peso.perch"].exp() * red.imita[1]
    numeros = {"peso": {k: float(estado[f"peso.{k}"].exp()) for k in red.peso},
               "neutro": {k: float(estado[f"neutro.{k}"].clamp(-14, -3)) for k in red.neutro}, "vectores": list(modelos),
               "lugar_peso": float(estado["lugar_peso"].exp()), "lugar_piso": float(estado["lugar_piso"].clamp(-13, -3).exp()),
               "lugar_desconocida": float(estado["lugar_nada"].clamp(-7, -1.5).exp()), "vuelta": vuelta,
               "sin_correccion": {"sin_lugar": antes[False], "con_lugar": antes[True]}, "con_correccion": {"sin_lugar": m[False], "con_lugar": m[True]},
               "entrena": len(d.y), "valida": len(val.y)}
    np.savez(CALCULOS / f"oido_{args.nombre}.npz", w=w.numpy().astype(np.float32), b=b.numpy(), numeros=json.dumps(numeros))
    print(f"guardado oido_{args.nombre}.npz, vuelta {vuelta}")


if __name__ == "__main__":
    main()
