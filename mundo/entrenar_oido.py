"""Entrena nuestra cabeza de sonido: una correccion sobre lo que ya dicen los modelos originales.

  cada ventana:    s = a x BirdNET + c x Perch + W x vector + b
  la grabacion:    logaritmo del promedio de exp(s) entre ventanas (manda el mejor momento) + el lugar

W arranca en cero, asi que el punto de partida es exactamente el de los modelos originales. Se entrena con la
"escuela" (mundo/listar_escuela.py) y con parte de "ajuste"; se escoge con personas de "ajuste" que no entrenan.
El examen no se toca aqui.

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
from decidir import conoce, log_softmax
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


def fecha_util(f):
    return f[:10] if len(f) >= 10 and f[5:7] not in ("00", "") and f[8:10] != "00" else "2026-06-15"


class Datos:
    """Grabaciones con todas sus ventanas, su especie y su lugar."""

    def __init__(self, listas, modelos, con_cifras, filtro=lambda x: True):
        self.filas, self.modelos, self.con_cifras = [], modelos, con_cifras
        partes = {m: [] for m in modelos}
        examen = [x for x in leer(DATOS / "prueba_sonido.csv") if x["parte"] == "examen"]
        for lista, parte in listas:
            f = [x for x in leer(DATOS / f"{lista}.csv") if x["parte"] == parte and filtro(x) and x["especie"] in NUM]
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
    def __init__(self, nombre, d):
        super().__init__()
        self.nombre, self.modelos = nombre, d.modelos
        self.liviano = nombre in LIVIANOS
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
        self.w = torch.nn.Parameter(torch.zeros(S, sum(d.vec[m].shape[1] for m in d.modelos)))
        self.b = torch.nn.Parameter(torch.zeros(S))
        self.sabe = {m: torch.from_numpy(conoce(m)) for m in d.modelos}
        if self.liviano:
            z = np.load(CALCULOS / "cabeza_original.npz")
            self.w0, self.b0 = torch.zeros(S, 1280), torch.full((S,), -30.0)
            self.w0[z["especies"]], self.b0[z["especies"]] = torch.from_numpy(z["w"].astype(np.float32)), torch.from_numpy(z["b"])

    def mezcla(self):
        return [*self.peso.parameters(), *self.neutro.parameters(), self.lugar_peso, self.lugar_piso, self.lugar_nada]

    def ventana(self, d, j, corrige=True):
        s, vec = 0, []
        for m in self.modelos:
            e = d.vec[m][j].float()
            vec.append((e - self.centro[m]) * self.escala[m])
            if m not in self.peso:
                continue
            if self.liviano:
                x = e @ self.w0.T + self.b0
            else:
                x = torch.full((len(j), S), FONDO[m]).scatter_(1, d.k[m][j].long(), d.v[m][j].float())
                x = torch.where(self.sabe[m], x, self.neutro[m].clamp(-14, -3))
            s = s + self.peso[m].exp() * x
        return s + torch.cat(vec, 1) @ self.w.T + self.b if corrige else s

    def forward(self, d, i, con_lugar, azar=None, corrige=True, tope=VENT):
        j, de = d.ventanas(i, azar, tope)
        s = self.ventana(d, j, corrige)
        m = torch.full((len(i), S), -1e9).index_reduce_(0, de, s.detach(), "amax")
        t = torch.zeros(len(i), S).index_add_(0, de, (s - m[de]).exp())
        s = m + torch.log(t / torch.bincount(de, minlength=len(i))[:, None])
        if con_lugar:
            lg, nada = de_byte(d.g[i.numpy()])
            s = s + self.lugar_peso.exp() * torch.where(nada, self.lugar_nada.clamp(-7, -1.5),
                                                        torch.maximum(lg, self.lugar_piso.clamp(-13, -3)))
        return s


def evaluar(red, d, con_lugar, corrige=True, gente=None):
    a1, a5, nll = [], [], []
    with torch.no_grad():
        for i in torch.arange(len(d.y)).split(400):
            s = red(d, i, con_lugar, corrige=corrige)
            o = s.topk(5, 1).indices
            a1.append(o[:, 0] == d.y[i])
            a5.append((o == d.y[i][:, None]).any(1))
            nll.append(F.cross_entropy(s, d.y[i], reduction="none"))
    a1, a5, nll = (torch.cat(t).numpy() for t in (a1, a5, nll))
    igual = 1 / np.bincount(d.y.numpy(), minlength=S)[d.y.numpy()]
    p = lambda v, w: float(np.average(v, weights=w))
    return {"especie": p(a1, igual), "especie5": p(a5, igual), "gente": p(a1, gente), "gente5": p(a5, gente),
            "error": (p(nll, igual) + p(nll, gente)) / 2}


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
    args = ap.parse_args()
    torch.set_num_threads(args.hilos)
    torch.manual_seed(0)
    azar = np.random.default_rng(0)
    modelos, cifras = MODELOS[args.nombre], args.nombre not in LIVIANOS
    val = Datos([("prueba_sonido", "ajuste")], modelos, cifras, lambda x: para_validar(x["autor"]))
    d = Datos([("prueba_sonido", "ajuste")] + ([] if args.tanteo else [("escuela_sonido", "entrena")]), modelos, cifras,
              lambda x: not para_validar(x["autor"]))
    from medir_sonido import como_graba_la_gente
    gente = como_graba_la_gente(val.filas)
    print(f"{args.nombre}: entrena con {len(d.y)} grabaciones ({d.ini[-1]} ventanas) de {len(d.y.unique())} especies; valida con "
          f"{len(val.y)} de {len(val.y.unique())} especies y {len({x['autor'] for x in val.filas})} personas", flush=True)
    red = Oido(args.nombre, d)
    # cada especie pesa parecido, sin que las de una sola grabacion manden demasiado
    peso = torch.from_numpy(1 / np.bincount(d.y.numpy(), minlength=S)[d.y.numpy()] ** 0.5).float()
    peso = peso / peso.mean()
    nuevas = np.array([x["fecha"] >= "2026-04" for x in d.filas])          # la mezcla se ajusta con lo que nadie ha oido
    opt = torch.optim.Adam(red.mezcla(), lr=0.04)
    inicio, donde = time.time(), np.flatnonzero(nuevas)
    for paso in range(80):
        i = torch.from_numpy(azar.choice(donde, 192))
        e = (peso[i] * F.cross_entropy(red(d, i, paso % 2 == 0, azar, False, 3), d.y[i], reduction="none")).mean()
        opt.zero_grad()
        e.backward()
        opt.step()
    antes = {l: evaluar(red, val, l, False, gente) for l in (False, True)}
    for l in (False, True):
        print(f"  original, {'con' if l else 'sin'} lugar   {texto(antes[l])}  {time.time() - inicio:.0f} s", flush=True)
    opt = torch.optim.Adam([{"params": [red.w, red.b], "lr": args.paso}, {"params": red.mezcla(), "lr": 0.002}])
    pasos = args.vueltas * -(-len(d.y) // args.lote)
    plan = torch.optim.lr_scheduler.LambdaLR(opt, lambda n: min(1, (n + 1) / 30) * max(0.05, 1 - n / pasos))
    mejor, nota = None, 9e9
    for vuelta in range(1, args.vueltas + 1):
        orden = torch.from_numpy(azar.permutation(len(d.y)))
        for n, i in enumerate(orden.split(args.lote)):
            e = (peso[i] * F.cross_entropy(red(d, i, n % 2 == 0, azar, True, args.tope), d.y[i], reduction="none")).mean()
            e = e + args.freno * red.w.pow(2).sum(1).mean()
            opt.zero_grad(set_to_none=True)
            e.backward()
            opt.step()
            plan.step()
        m = {l: evaluar(red, val, l, True, gente) for l in (False, True)}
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
    w = estado["w"] * esc
    b = estado["b"] - w @ cen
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
