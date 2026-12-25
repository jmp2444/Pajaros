"""Entrena nuestra cabeza de sonido: una correccion sobre lo que ya dicen los modelos originales.

  cada ventana:    s = a x BirdNET + c x Perch + W x vector + V x silu(A x vector + a0) + b
  la grabacion:    logaritmo del promedio de exp(s) entre ventanas (manda el mejor momento) + el lugar

W es una correccion propia de cada especie. A y V son el "adaptador": mueven el vector de la misma manera para todas y
lo vuelven a pasar por las cabezas originales, asi que tambien mejora a las especies que no tienen grabaciones para
entrenar. Las dos partes arrancan en cero: el punto de partida es exactamente el de los modelos originales. En "doble"
la parte de Perch arranca copiando su cabeza original (que pesa 360 MB) con una recta que la imita.
Se entrena con la "escuela" (mundo/listar_escuela.py) y con parte de "ajuste"; se escoge con personas de "ajuste"
que no entrenan. El examen no se toca aqui.

  python mundo/entrenar_oido.py navegador            BirdNET liviano: W se funde con su cabeza y no pesa mas
  python mundo/entrenar_oido.py doble                BirdNET liviano + el vector de Perch: tambien cabe en el navegador
  python mundo/entrenar_oido.py completo             BirdNET entero + Perch entero, en este computador
  python mundo/entrenar_oido.py doble --tanteos "adapta=128;adapta=256,paso=0.001"      compara sin guardar

Con .venv-dml usa la tarjeta grafica (PyTorch con DirectML); con .venv, la CPU, que tarda mucho mas.
Deja mundo/calculos/oido_<nombre>.npz
"""
import argparse
import json
import time
from types import SimpleNamespace

import numpy as np
import torch
import torch.nn.functional as F

from comun import CALCULOS, DATOS, aves, leer
from decidir import SIN_SALIDA, conoce, log_softmax
from limpieza import limpiar, para_validar
from lugar import Lugar
from tarjeta import Adam, PasoPorEspecie, tarjeta

S = len(aves())
NUM = {x["nombre_cientifico"]: i for i, x in enumerate(aves())}
MODELOS = {"navegador": ("birdnet",), "doble": ("birdnet", "perch"), "completo": ("birdnet", "perch")}
LIVIANOS = ("navegador", "doble")                # parten de la cabeza lineal de BirdNET, no de los modelos enteros
FONDO = {"birdnet": -14.0, "perch": -22.0}       # valor de las especies que no estan entre las 256 mayores
VENT = 6
# adapta: tamano del adaptador. paso: velocidad de la correccion propia de cada especie (0: sin ella). freno: cuanto se
# encoge en cada paso. seco: parte del adaptador que se apaga al azar. tope: ventanas por grabacion en cada vuelta.
OPCIONES = {"adapta": 256, "paso": 0.0, "paso_adapta": 0.0005, "freno": 1e-3, "freno_adapta": 0.05, "seco": 0.2, "seco_entra": 0.0,
            "vueltas": 8, "lote": 256, "tope": 3}


def ventanas_de(carpeta, modelo, ids, con_cifras, tope=VENT):
    """{posicion: (k, v, vector)} con las ventanas de cada grabacion."""
    pos, sale = {r: i for i, r in enumerate(ids)}, {}
    for p in sorted((CALCULOS / carpeta / modelo).glob("0*.npz")):
        with np.load(p) as z:
            if "vector" not in z or con_cifras and "logits" not in z and "k" not in z:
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
                b = min(b, a + tope)
                sale[i] = (k[a:b].astype(np.int32), v[a:b].astype(np.float16), vec[a:b])
    return sale


def imitar_perch(listas, filtro, freno=30.0):
    """(w, b): la recta que mejor imita, a partir del vector de Perch, el puntaje que Perch le da a cada especie.
    No usa las especies anotadas, solo lo que dice Perch, y nada de las personas que validan."""
    sirve, A, C = conoce("perch"), 0, 0
    for lista, parte, carpeta in listas:
        ids = {x["id"] for x in leer(DATOS / f"{lista}.csv") if x["parte"] == parte and filtro(x)}
        for p in sorted((CALCULOS / carpeta / "perch").glob("0*.npz")):
            with np.load(p) as z:
                if "vector" not in z or "logits" not in z and "k" not in z:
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


def cabeza_birdnet():
    """(w, b) de la cabeza lineal original, en el orden de nuestras especies."""
    z = np.load(CALCULOS / "cabeza_original.npz")
    w, b = np.zeros((S, z["w"].shape[1]), np.float32), np.full(S, SIN_SALIDA, np.float32)
    w[z["especies"]], b[z["especies"]] = z["w"], z["b"]
    return w, b


def fecha_util(f):
    return f[:10] if len(f) >= 10 and f[5:7] not in ("00", "") and f[8:10] != "00" else "2026-06-15"


def a_byte(g):
    """Probabilidad de lugar -> 0 (sin dato) o 1 a 255 en escala de logaritmo entre 1e-6 y 1."""
    b = np.round((np.log(np.maximum(np.nan_to_num(g, nan=1.0), 1e-6)) / -np.log(1e-6) + 1) * 254) + 1
    return np.where(np.isnan(g), 0, b).astype(np.uint8)


def de_byte(b):
    """(logaritmo de la probabilidad, mascara de sin dato)"""
    return ((b.float() - 1) / 254 - 1) * float(-np.log(1e-6)), b == 0


class Datos:
    """Grabaciones con todas sus ventanas, su especie y su lugar. listas: [(tabla, parte, carpeta de calculos)]"""

    def __init__(self, listas, modelos, con_cifras, filtro=lambda x: True, tope=VENT):
        self.filas, self.modelos, self.con_cifras = [], modelos, con_cifras
        partes = {m: [] for m in modelos}
        examen = [x for x in leer(DATOS / "prueba_sonido.csv") if x["parte"] == "examen"]
        for lista, parte, carpeta in listas:
            f = [x for x in leer(DATOS / f"{lista}.csv") if x["parte"] == parte and filtro(x) and x["especie"] in NUM]
            f = limpiar(f, examen)                     # ni el mismo pajaro el mismo dia en el mismo sitio
            g = {m: ventanas_de(carpeta, m, [x["id"] for x in f], con_cifras, tope) for m in modelos}
            hay = [i for i in range(len(f)) if all(i in g[m] for m in modelos)]
            self.filas += [f[i] for i in hay]
            for m in modelos:
                partes[m] += [g[m][i] for i in hay]
        n = np.array([min(len(partes[m][i][2]) for m in modelos) for i in range(len(self.filas))])
        self.ini = np.r_[0, np.cumsum(n)]
        self.y = torch.tensor([NUM[x["especie"]] for x in self.filas])
        # las otras aves que la persona dijo que se oyen de fondo: ni son la respuesta ni cuentan como error al entrenar
        self.fondo = [[NUM[n] for n in x.get("fondo", "").split("|") if n in NUM and n != x["especie"]] for x in self.filas]
        junta = lambda m, j: torch.from_numpy(np.concatenate([t[j][:q] for t, q in zip(partes[m], n)]))
        self.k = {m: junta(m, 0) for m in modelos} if con_cifras else {}
        self.v = {m: junta(m, 1) for m in modelos} if con_cifras else {}
        self.vec = {m: junta(m, 2) for m in modelos}
        lat = np.array([float(x["lat"] or "nan") for x in self.filas])
        lon = np.array([float(x["lon"] or "nan") for x in self.filas])
        ok, lugar = np.flatnonzero(~np.isnan(lat) & ~np.isnan(lon)), Lugar()
        # el lugar se guarda en 8 bits (logaritmo): 45.000 grabaciones x 11.131 especies caben en 500 MB
        self.g = np.zeros((len(self.filas), S), np.uint8)
        for i in range(0, len(ok), 500):
            j = ok[i:i + 500]
            self.g[j] = a_byte(lugar.probabilidad(lat[j], lon[j], [fecha_util(self.filas[t]["fecha"]) for t in j]))

    def lote(self, i, donde, azar=None, tope=99):
        """Las ventanas de las grabaciones i en un bloque (grabaciones, ventanas); "hay" dice cuales existen."""
        van = []
        for r in i.tolist():
            w = np.arange(self.ini[r], self.ini[r + 1])
            van.append(azar.choice(w, tope, replace=False) if azar is not None and len(w) > tope else w)
        j = np.full((len(van), max(map(len, van))), -1)
        for n, w in enumerate(van):
            j[n, :len(w)] = w
        q = torch.from_numpy(np.maximum(j, 0)).reshape(-1)
        t = {"hay": torch.from_numpy(j >= 0).float().to(donde), "y": self.y[i].to(donde), "g": torch.from_numpy(self.g[i.numpy()]).float().to(donde)}
        for m in self.modelos:
            t[m] = self.vec[m][q].float().to(donde)
            if self.con_cifras:
                t["cifras", m] = torch.full((len(q), S), FONDO[m]).scatter_(1, self.k[m][q].long(), self.v[m][q].float()).to(donde)
        tapa = torch.zeros(len(i), S)
        for n, r in enumerate(i.tolist()):
            tapa[n, self.fondo[r]] = -1e4
        t["tapa"] = tapa.to(donde)
        return t


class Oido(torch.nn.Module):
    """La mezcla de los modelos originales mas la correccion. bases: {modelo: (w, b)} sobre el vector crudo."""

    def __init__(self, nombre, d, bases, adapta=256, seco=0.2, propia=True, seco_entra=0.0):
        super().__init__()
        self.modelos, self.liviano, self.adapta, self.propia = d.modelos, nombre in LIVIANOS, adapta, propia
        self.seco, self.seco_entra = seco, seco_entra
        P = lambda x: torch.nn.Parameter(torch.tensor(float(x)))
        self.peso = torch.nn.ParameterDict({m: P(np.log(0.15 if m == "perch" else 0.85)) for m in d.modelos if m in bases or not self.liviano})
        self.neutro = torch.nn.ParameterDict({} if self.liviano else {m: P(-8.0) for m in d.modelos})
        self.lugar_peso, self.lugar_piso, self.lugar_nada = P(np.log(0.5)), P(np.log(1e-4)), P(np.log(0.02))
        # cada numero del vector se centra y se escala: la correccion aprende parejo en los dos modelos
        centro, escala, self.largo = [], [], [d.vec[m].shape[1] for m in d.modelos]
        for m in d.modelos:
            q = d.vec[m][torch.randperm(len(d.vec[m]))[:20000]].float()
            centro.append(q.mean(0))
            escala.append(1 / (q.std(0).clamp_min(1e-4) * q.shape[1] ** 0.5))
        n = sum(self.largo)
        self.register_buffer("centro", torch.cat(centro))
        self.register_buffer("escala", torch.cat(escala))
        nada = lambda m, l: (np.zeros((S, l), np.float32), np.zeros(S, np.float32))
        juntas = [bases.get(m) or nada(m, l) for m, l in zip(d.modelos, self.largo)]
        self.register_buffer("base", torch.from_numpy(np.concatenate([w for w, _ in juntas], 1)))
        for m, (_, b) in zip(d.modelos, juntas):
            self.register_buffer(f"sesgo_{m}", torch.from_numpy(b))
            self.register_buffer(f"sabe_{m}", torch.from_numpy(conoce(m)).float())
        if propia:
            self.w, self.b = torch.nn.Parameter(torch.zeros(S, n)), torch.nn.Parameter(torch.zeros(S, 1))
        if adapta:
            self.baja, self.sube = torch.nn.Linear(n, adapta), torch.nn.Linear(adapta, n, bias=False)
            torch.nn.init.zeros_(self.sube.weight)

    def mezcla(self):
        return [*self.peso.parameters(), *self.neutro.parameters(), self.lugar_peso, self.lugar_piso, self.lugar_nada]

    def a_crudo(self):
        """Lo que hay que multiplicar para volver de la escala pareja a la de los vectores de cada modelo."""
        return torch.cat([1 / (e * l ** 0.5) for e, l in zip(self.escala.split(self.largo), self.largo)])

    def forward(self, t, fuerza=1.0):
        """(grabaciones, especies), sin el lugar. fuerza 0: los modelos originales; 1: la correccion completa."""
        n, v = t["hay"].shape
        x = torch.cat([t[m] for m in self.modelos], 1)
        u, s = torch.zeros_like(x), 0
        if self.liviano:
            u = torch.cat([t[m] * self.peso[m].exp() if m in self.peso else t[m] * 0 for m in self.modelos], 1)
            s = sum(p.exp() * getattr(self, f"sesgo_{m}") for m, p in self.peso.items())
        if fuerza:
            z = (x - self.centro) * self.escala
            if self.propia:
                s = s + fuerza * (z @ self.w.T + self.b[:, 0])
            if self.adapta:
                h = F.silu(self.baja(F.dropout(z, self.seco_entra, self.training) * x.shape[1] ** 0.5))
                u = u + fuerza * self.sube(F.dropout(h, self.seco, self.training)) * self.a_crudo()
        if self.liviano or fuerza and self.adapta:
            s = s + u @ self.base.T
        if not self.liviano:
            for m in self.modelos:
                sabe = getattr(self, f"sabe_{m}")
                s = s + self.peso[m].exp() * (t["cifras", m] * sabe + self.neutro[m].clamp(-14, -3) * (1 - sabe))
        s = s.view(n, v, S) + (t["hay"][:, :, None] - 1) * 1e4
        m = s.detach().amax(1, keepdim=True)
        return m[:, 0] + (s - m).exp().sum(1).log() - t["hay"].sum(1, keepdim=True).log()

    def del_lugar(self, t):
        nada = (t["g"] == 0).float()
        lg = ((t["g"] - 1) / 254 - 1) * float(-np.log(1e-6))
        return self.lugar_peso.exp() * (nada * self.lugar_nada.clamp(-7, -1.5) + (1 - nada) * torch.maximum(lg, self.lugar_piso.clamp(-13, -3)))

    def perdida(self, t, con_lugar, peso, fuerza=1.0):
        s = self(t, fuerza) + t["tapa"]
        s = s + self.del_lugar(t) if con_lugar else s
        return -(peso * torch.log_softmax(s, 1).gather(1, t["y"][:, None])[:, 0]).mean()

    def para_usar(self, fuerza=1.0):
        """La correccion lista para el vector crudo: s = w x vector + v x silu(baja x vector + baja_b) + b"""
        c = {k: q.detach().cpu() for k, q in self.state_dict().items()}
        w, b = torch.zeros(S, len(c["centro"])), torch.zeros(S)
        if self.propia:
            w = fuerza * c["w"] * c["escala"]
            b = fuerza * c["b"][:, 0] - w @ c["centro"]
        if self.liviano:                    # las cabezas originales, que miran el mismo vector, quedan sumadas en la misma matriz
            for m, cols in zip(self.modelos, torch.arange(len(c["centro"])).split(self.largo)):
                if m in self.peso:
                    w[:, cols] += c[f"peso.{m}"].exp() * c["base"][:, cols]
                    b = b + c[f"peso.{m}"].exp() * c[f"sesgo_{m}"]
        sale = {"w": w, "b": b}
        if self.adapta:
            baja = c["baja.weight"] * c["escala"] * sum(self.largo) ** 0.5
            sale |= {"baja": baja, "baja_b": c["baja.bias"] - baja @ c["centro"],
                     "v": fuerza * c["base"] @ (c["sube.weight"] * self.a_crudo().cpu()[:, None])}
        numeros = {"peso": {k: float(p.detach().exp()) for k, p in self.peso.items()},
                   "neutro": {k: float(p.detach().clamp(-14, -3)) for k, p in self.neutro.items()}, "vectores": list(self.modelos),
                   "lugar_peso": float(c["lugar_peso"].exp()), "lugar_piso": float(c["lugar_piso"].clamp(-13, -3).exp()),
                   "lugar_desconocida": float(c["lugar_nada"].clamp(-7, -1.5).exp())}
        return {k: q.numpy().astype(np.float32) for k, q in sale.items()}, numeros


GRADOS = (0.7, 1.0, 1.4, 2.0)


@torch.no_grad()
def evaluar(red, d, donde, gente, vistas=None, fuerza=1.0):
    """{con lugar: medidas} contra las 11.131 especies. vistas: especies con ejemplos para entrenar; las demas se miden
    aparte, para saber si la correccion ayuda de verdad o solo empuja hacia lo que ya vio. El error es el de la mejor
    temperatura, porque la temperatura se ajusta despues."""
    red.eval()
    notas, orden = {False: [], True: []}, torch.from_numpy(np.argsort(np.diff(d.ini), kind="stable"))
    for i in orden.split(64):
        t = d.lote(i, donde)
        s = red(t, fuerza)
        for l in (False, True):
            q = s + red.del_lugar(t) if l else s
            o = q.topk(5, 1).indices.cpu()
            e = [-torch.log_softmax(q / g, 1).gather(1, t["y"][:, None])[:, 0].cpu() for g in GRADOS]
            y = d.y[i]
            notas[l].append(torch.stack([(o[:, 0] == y).float(), (o == y[:, None]).any(1).float(), *e]))
    red.train()
    y, gente = d.y[orden].numpy(), gente[orden.numpy()]
    igual = 1 / np.bincount(y, minlength=S)[y]
    p, sale = lambda v, w: float(np.average(v, weights=w)), {}
    for l, t in notas.items():
        a1, a5, *nll = torch.cat(t, 1).numpy()
        sale[l] = {"especie": p(a1, igual), "especie5": p(a5, igual), "gente": p(a1, gente), "gente5": p(a5, gente),
                   "error": min((p(e, igual) + p(e, gente)) / 2 for e in nll)}
        if vistas is not None:
            nuevas = ~np.isin(y, vistas)
            sale[l] |= {"nuevas": p(a1[nuevas], igual[nuevas]) if nuevas.any() else float("nan"), "cuantas_nuevas": int(nuevas.sum())}
    return sale


def texto(m):
    return (f"por especie {m['especie']:.1%} (top-5 {m['especie5']:.1%})  gente {m['gente']:.1%} (top-5 {m['gente5']:.1%})  "
            f"error {m['error']:.3f}" + (f"  sin ejemplos {m['nuevas']:.1%} (n {m['cuantas_nuevas']})" if "nuevas" in m else ""))


def entrenar(nombre, d, val, bases, donde, gente, o, mezclas):
    """Devuelve (lo que se guarda, los numeros). o: las opciones, ver OPCIONES. mezclas: recuerda la mezcla inicial,
    que solo depende de los datos, para no repetirla en cada tanteo."""
    torch.manual_seed(0)
    azar = np.random.default_rng(0)
    red = Oido(nombre, d, bases, o.adapta, o.seco, o.paso > 0, o.seco_entra).to(donde)
    y = d.y.numpy()
    cuantas = np.bincount(y, minlength=S)
    # cada especie pesa parecido, sin que las de una sola grabacion manden demasiado
    peso = 1 / cuantas[y] ** 0.5
    peso = torch.from_numpy(peso / peso.mean()).float()
    vistas, inicio = np.flatnonzero(cuantas), time.time()
    if nombre not in mezclas:
        nuevas = np.flatnonzero([x["fecha"] >= "2026-04" for x in d.filas])     # se ajusta con lo que nadie ha oido
        opt = Adam([{"params": red.mezcla(), "paso": 0.05}])
        for paso in range(60):
            i = torch.from_numpy(azar.choice(nuevas, 192))
            red.perdida(d.lote(i, donde, azar, 3), paso % 2 == 0, peso[i].to(donde), 0.0).backward()
            opt.dar()
        mezclas[nombre] = [float(p) for p in red.mezcla()], evaluar(red, val, donde, gente, vistas, 0.0)
    with torch.no_grad():
        for p, v in zip(red.mezcla(), mezclas[nombre][0]):
            p.fill_(v)
    antes = mezclas[nombre][1]
    for l in (False, True):
        print(f"  original, {'con' if l else 'sin'} lugar   {texto(antes[l])}  {time.time() - inicio:.0f} s", flush=True)
    # la correccion propia solo se mueve en las especies que tienen ejemplos
    propias = PasoPorEspecie([red.w, red.b], torch.from_numpy((cuantas > 0).astype(np.float32))[:, None].to(donde)) if o.paso else None
    grupos = [{"params": red.mezcla(), "paso": 0.001}]
    if o.adapta:
        grupos.append({"params": [*red.baja.parameters(), *red.sube.parameters()], "paso": o.paso_adapta, "freno": o.freno_adapta})
    opt = Adam(grupos)
    pasos, n, mejor = o.vueltas * -(-len(d.y) // o.lote), 0, None
    for vuelta in range(1, o.vueltas + 1):
        for i in torch.from_numpy(azar.permutation(len(d.y))).split(o.lote):
            ritmo = min(1, (n + 1) / 30) * max(0.03, 1 - n / pasos)
            red.perdida(d.lote(i, donde, azar, o.tope), n % 2 == 0, peso[i].to(donde)).backward()
            if propias:
                propias.dar(o.paso * ritmo, o.freno * ritmo)
            opt.dar(ritmo)
            n += 1
        # menos correccion a veces acierta mas: se prueba con la mitad y con toda
        for fuerza in (0.5, 0.75, 1.0) if vuelta == o.vueltas or vuelta % 3 == 0 else (1.0,):
            m = evaluar(red, val, donde, gente, vistas, fuerza)
            nota = m[True]["error"] + m[False]["error"]
            print(f"  vuelta {vuelta} x{fuerza}  sin lugar {m[False]['especie']:.1%} / {m[False]['gente']:.1%}  con lugar {texto(m[True])}  "
                  f"{time.time() - inicio:.0f} s", flush=True)
            if mejor is None or nota < mejor[0]:
                mejor = (nota, red.para_usar(fuerza), vuelta, fuerza, m)
    _, (sale, numeros), vuelta, fuerza, m = mejor
    for l in (False, True):
        print(f"{'con' if l else 'sin'} lugar: antes   {texto(antes[l])}\n           despues {texto(m[l])}  (vuelta {vuelta}, x{fuerza})", flush=True)
    nombres = {False: "sin_lugar", True: "con_lugar"}
    return sale, numeros | {"vuelta": vuelta, "fuerza": fuerza, "opciones": vars(o), "sin_correccion": {nombres[k]: v for k, v in antes.items()},
                            "con_correccion": {nombres[k]: v for k, v in m.items()}, "entrena": len(d.y), "valida": len(val.y)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("nombre", choices=list(MODELOS))
    ap.add_argument("--sin-escuela", action="store_true", help="entrena solo con ajuste: mas rapido, para comparar ideas")
    ap.add_argument("--tanteos", help='compara opciones sin guardar: "adapta=128;adapta=256,paso=0.001"')
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--hilos", type=int, default=6)
    for k, v in OPCIONES.items():
        ap.add_argument(f"--{k.replace('_', '-')}", type=type(v), default=v)
    args = ap.parse_args()
    torch.set_num_threads(args.hilos)
    donde, inicio = tarjeta(args.cpu), time.time()
    modelos, cifras = MODELOS[args.nombre], args.nombre not in LIVIANOS
    val = Datos([("prueba_sonido", "ajuste", "prueba_sonido_12")], modelos, cifras, lambda x: para_validar(x["autor"]), 12)
    listas = [("prueba_sonido", "ajuste", "prueba_sonido")] + ([] if args.sin_escuela else [("escuela_sonido", "entrena", "escuela_sonido")])
    entrena = lambda x: not para_validar(x["autor"])
    d = Datos(listas, modelos, cifras, entrena)
    from medidas import como_graba_la_gente
    gente = como_graba_la_gente(val.filas)
    print(f"{args.nombre}: entrena con {len(d.y)} grabaciones ({d.ini[-1]} ventanas) de {len(d.y.unique())} especies; valida con "
          f"{len(val.y)} de {len(val.y.unique())} especies y {len({x['autor'] for x in val.filas})} personas. {donde}, "
          f"datos listos en {time.time() - inicio:.0f} s", flush=True)
    bases = {"birdnet": cabeza_birdnet()} | ({"perch": imitar_perch(listas, entrena)} if "perch" in modelos else {})
    base, mezclas = {k: getattr(args, k) for k in OPCIONES}, {}
    for t in (args.tanteos or "").split(";"):
        cambia = {k: type(OPCIONES[k])(v) for k, v in (q.split("=") for q in t.split(",") if q)}
        if args.tanteos:
            print(f"== {t}", flush=True)
        sale, numeros = entrenar(args.nombre, d, val, bases, donde, gente, SimpleNamespace(**base | cambia), mezclas)
        if not args.tanteos:
            np.savez(CALCULOS / f"oido_{args.nombre}.npz", numeros=json.dumps(numeros), **sale)
            print(f"guardado oido_{args.nombre}.npz, vuelta {numeros['vuelta']}")


if __name__ == "__main__":
    main()
