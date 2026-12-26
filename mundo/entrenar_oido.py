"""Entrena nuestra cabeza de sonido: una correccion sobre lo que ya dicen los modelos originales.

  cada ventana:    s = W x (vector + V x silu(A x vector + a0)) + b, con W = las cabezas de BirdNET y de Perch, cada una con su peso
  la grabacion:    ln(promedio de exp(filo x s) entre ventanas) / filo (manda el mejor momento) + el lugar. En el promedio
                   cada ventana pesa energia ^ volumen: la que suena mas fuerte suele ser la que quisieron grabar

Usa las dos redes sin sus cabezas pesadas, que es lo que cabe en un navegador: la cabeza de BirdNET es su recta original
y la de Perch (360 MB) se cambia por una recta que la imita. A y V son el "adaptador", lo unico que se entrena: mueve el
vector de la misma manera para todas las especies antes de pasarlo por esas cabezas, asi que tambien mejora a las que no
tienen grabaciones para entrenar. V arranca en cero: el punto de partida es exactamente el de los modelos originales. Una
correccion propia de cada especie se probo y no ayuda.

Se entrena con grabaciones hechas desde abril de 2026, que las dos redes no pudieron oir: parte de "ajuste", y las listas "nuevas" y
"comunes" (mundo/listar_escuela.py). Con miles de grabaciones viejas se probo y no ayuda. Se escoge con personas que no
entrenan. El examen no se toca aqui.

  .venv-dml/Scripts/python mundo/entrenar_oido.py
  .venv-dml/Scripts/python mundo/entrenar_oido.py --tanteos "adapta=512;adapta=1024,seco=0.5"      compara sin guardar

Con .venv-dml usa la tarjeta grafica (PyTorch con DirectML); con .venv, la CPU, que tarda mucho mas.
Deja mundo/calculos/oido_base.npz. Con mundo/atencion.py --juntar se le suma lo que falta y queda oido.npz.
"""
import argparse
import copy
import json
import time
from functools import lru_cache
from types import SimpleNamespace

import numpy as np
import torch
import torch.nn.functional as F

import volumen
from comun import CALCULOS, DATOS, aves, leer
from decidir import REDES, SIN_SALIDA, conoce, log_softmax
from limpieza import limpiar, otras_cuentas, para_validar, sin_derivadas
from listar_sonido import persona
from lugar import Lugar
from medidas import como_graba_la_gente
from tarjeta import FILAS, Adam, esperar, tarjeta

S = len(aves())
NUM = {x["nombre_cientifico"]: i for i, x in enumerate(aves())}
# (tabla, parte, carpeta de calculos)
ENTRENA = [("prueba_sonido", "ajuste", "prueba_sonido"), ("nuevas_sonido", "entrena", "nuevas_sonido"), ("comunes_sonido", "entrena", "comunes_sonido")]
IMITA = [*ENTRENA, ("escuela_sonido", "entrena", "escuela_sonido")]      # las viejas solo sirven para imitar a Perch
VALIDA = [("prueba_sonido", "ajuste", "prueba_sonido_12"), ("comunes_sonido", "valida", "comunes_sonido")]
# adapta: tamano del adaptador. seco: parte del adaptador que se apaga al azar; seco_entra: lo mismo con el vector.
# freno: cuanto se encoge en cada paso. lote: grabaciones por paso; tope: ventanas de cada una.
# filo: cuanto manda el mejor momento al juntar ventanas; volumen: cuanto mas pesan las que suenan fuerte.
# parejo: que tanto se emparejan las especies (1: todas pesan igual).
OPCIONES = {"adapta": 1024, "seco": 0.8, "seco_entra": 0.0, "paso": 0.0005, "freno": 0.05, "paso_mezcla": 0.003, "vueltas": 4, "lote": 248,
            "tope": 3, "parejo": 0.7, "filo": 0.7, "volumen": 0.35}


@lru_cache(maxsize=1)
def validan():
    """Las personas con que se valida. Nada suyo entrena, venga de la lista que venga."""
    return {persona(x["autor"]) for lista, parte, _ in VALIDA for x in leer(DATOS / f"{lista}.csv") if x["parte"] == parte and para_validar(x["autor"])}


def del_examen():
    """Las grabaciones de los examenes, tambien las que faltan por bajar."""
    return [x for t in ("prueba_sonido", "comunes_sonido") for x in leer(DATOS / f"{t}.csv") if x["parte"].startswith("examen")]


@lru_cache(maxsize=1)
def no_entrenan():
    return validan() | {persona(x["autor"]) for x in del_examen()} | otras_cuentas()


def para_entrenar(x):
    """Ni personas que validan o estan en el examen, ni grabaciones cuya licencia prohibe hacer obras derivadas (ND)."""
    return persona(x["autor"]) not in no_entrenan() and not sin_derivadas(x["licencia"])


def ventanas_de(carpeta, modelo, ids, tope):
    """{posicion: (vectores, que tan fuerte suena cada uno)} con las ventanas de cada grabacion."""
    pos, sale = {r: i for i, r in enumerate(ids)}, {}
    for p in sorted((CALCULOS / carpeta / modelo).glob("0*.npz")):
        with np.load(p) as z:
            if "vector" not in z:
                continue
            quien, vec = z["id"], z["vector"]
        corte = np.flatnonzero(np.r_[True, quien[1:] != quien[:-1], True])
        for a, b in zip(corte[:-1], corte[1:]):
            i = pos.get(quien[a])
            if i is not None:
                sale[i] = vec[a:min(b, a + tope)], volumen.de(str(quien[a]), b - a)[:tope]
    return sale


def imitar_perch(freno=30.0):
    """(w, b): la recta que mejor imita, a partir del vector de Perch, el puntaje que Perch le da a cada especie.
    No usa las especies anotadas, solo lo que dice Perch, y nada de las personas que validan."""
    sirve, A, C = conoce("perch"), 0, 0
    for lista, parte, carpeta in IMITA:
        ids = {x["id"] for x in leer(DATOS / f"{lista}.csv") if x["parte"] == parte and para_entrenar(x)}
        for p in sorted((CALCULOS / carpeta / "perch").glob("0*.npz")):
            with np.load(p) as z:
                if "logits" not in z and "k" not in z:
                    continue
                q = np.array([i in ids for i in z["id"].tolist()])
                v = z["vector"][q].astype(np.float32)
                if "logits" in z:
                    y = log_softmax(z["logits"][q].astype(np.float32))
                else:
                    y = np.full((len(v), S), -16.0, np.float32)
                    np.put_along_axis(y, z["k"][q].astype(np.int64), log_softmax(z["v"][q].astype(np.float32)), 1)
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
    with np.load(CALCULOS / "cabeza_original.npz") as z:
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
    """(logaritmo de la probabilidad, 1 donde no hay dato)"""
    return ((b.float() - 1) / 254 - 1) * float(-np.log(1e-6)), (b == 0).float()


def las_que_validan():
    return [x for lista, parte, _ in VALIDA for x in leer(DATOS / f"{lista}.csv") if x["parte"] == parte and para_validar(x["autor"])]


class Datos:
    """Grabaciones con todas sus ventanas, su especie y su lugar. aparte: lo que no puede parecerse a nada de aqui."""

    def __init__(self, listas, filtro, tope, aparte):
        self.filas, self.lista, partes, ya = [], [], {m: [] for m in REDES}, set()
        for k, (lista, parte, carpeta) in enumerate(listas):
            f = [x for x in leer(DATOS / f"{lista}.csv") if x["parte"] == parte and filtro(x) and x["especie"] in NUM and x["id"] not in ya]
            f = limpiar(f, aparte)
            g = {m: ventanas_de(carpeta, m, [x["id"] for x in f], tope) for m in REDES}
            hay = [i for i in range(len(f)) if all(i in g[m] for m in REDES)]
            self.filas += [f[i] for i in hay]
            ya |= {f[i]["id"] for i in hay}            # una grabacion puede estar en dos listas
            self.lista += [k] * len(hay)
            for m in REDES:
                partes[m] += [g[m][i] for i in hay]
        n = np.array([min(len(partes[m][i][0]) for m in REDES) for i in range(len(self.filas))])
        self.ini, self.lista = np.r_[0, np.cumsum(n)], np.array(self.lista)
        self.y = torch.tensor([NUM[x["especie"]] for x in self.filas])
        # las otras aves que la persona dijo que se oyen de fondo: ni son la respuesta ni cuentan como error al entrenar
        self.fondo = [[NUM[n] for n in x.get("fondo", "").split("|") if n in NUM and n != x["especie"]] for x in self.filas]
        self.vec = {m: torch.from_numpy(np.concatenate([t[:q] for (t, _), q in zip(partes[m], n)])) for m in REDES}
        self.fuerte = torch.from_numpy(np.concatenate([e[:q] for (_, e), q in zip(partes[REDES[0]], n)]))
        lat = np.array([float(x["lat"] or "nan") for x in self.filas])
        lon = np.array([float(x["lon"] or "nan") for x in self.filas])
        ok, lugar = np.flatnonzero(~np.isnan(lat) & ~np.isnan(lon)), Lugar()
        # el lugar se guarda en 8 bits (logaritmo): 45.000 grabaciones x 11.131 especies caben en 500 MB
        self.g = np.zeros((len(self.filas), S), np.uint8)
        for i in range(0, len(ok), 500):
            j = ok[i:i + 500]
            self.g[j] = a_byte(lugar.probabilidad(lat[j], lon[j], [fecha_util(self.filas[t]["fecha"]) for t in j]))

    def lote(self, i, donde, azar=None, tope=99):
        """Las ventanas de las grabaciones i en un bloque (grabaciones, ventanas). "fuerte": que tan fuerte suena cada una; 0, no existe."""
        van = []
        for r in i.tolist():
            w = np.arange(self.ini[r], self.ini[r + 1])
            van.append(azar.choice(w, tope, replace=False) if azar is not None and len(w) > tope else w)
        j = np.full((len(van), max(map(len, van))), -1)
        for n, w in enumerate(van):
            j[n, :len(w)] = w
        q, tapa = torch.from_numpy(np.maximum(j, 0)).reshape(-1), torch.zeros(len(i), S)
        for n, r in enumerate(i.tolist()):
            tapa[n, self.fondo[r]] = -1e4
        lg, nada = de_byte(torch.from_numpy(self.g[i.numpy()]))
        t = {"fuerte": self.fuerte[q].clamp_min(1e-6).view(j.shape) * torch.from_numpy(j >= 0), "y": self.y[i], "lugar": lg, "sin_lugar": nada, "tapa": tapa,
             "x": torch.cat([self.vec[m][q].float() for m in REDES], 1)}
        return {k: v.to(donde) for k, v in t.items()}


class Oido(torch.nn.Module):
    """La mezcla de los modelos originales mas la correccion. bases: {red: (w, b)} sobre el vector crudo."""

    def __init__(self, vec, bases, adapta=512, seco=0.5, seco_entra=0.0, filo=1.0, volumen=0.0):
        super().__init__()
        self.seco, self.seco_entra, self.filo, self.volumen = seco, seco_entra, filo, volumen
        P = lambda x: torch.nn.Parameter(torch.tensor(float(x)))
        self.peso = torch.nn.ParameterList([P(np.log(0.85)), P(np.log(0.15))])
        self.lugar_peso, self.lugar_piso, self.lugar_nada = P(np.log(0.5)), P(np.log(1e-4)), P(np.log(0.02))
        # cada numero del vector se centra y se escala: la correccion aprende parejo en las dos redes
        muestra = [vec[m][torch.randperm(len(vec[m]))[:20000]].float() for m in REDES]
        self.largo = [q.shape[1] for q in muestra]
        n = sum(self.largo)
        self.register_buffer("centro", torch.cat([q.mean(0) for q in muestra]))
        self.register_buffer("escala", torch.cat([1 / (q.std(0).clamp_min(1e-4) * q.shape[1] ** 0.5) for q in muestra]))
        self.register_buffer("crudo", torch.cat([q.std(0).clamp_min(1e-4) for q in muestra]))
        self.register_buffer("base", torch.from_numpy(np.concatenate([bases[m][0] for m in REDES], 1)))
        self.register_buffer("sesgo", torch.from_numpy(np.stack([bases[m][1] for m in REDES], 1)))
        self.baja, self.sube = torch.nn.Linear(n, adapta), torch.nn.Linear(adapta, n, bias=False)
        torch.nn.init.zeros_(self.sube.weight)

    def mezcla(self):
        return [*self.peso, self.lugar_peso, self.lugar_piso, self.lugar_nada]

    def forward(self, t, fuerza=1.0):
        """(grabaciones, especies), sin el lugar. fuerza 0: los modelos originales; 1: la correccion completa."""
        (n, v), x, hay = t["fuerte"].shape, t["x"], (t["fuerte"] > 0).float()
        peso = hay * t["fuerte"].clamp_min(1e-6) ** self.volumen
        u = torch.cat([p * a.exp() for p, a in zip(x.split(self.largo, 1), self.peso)], 1)
        s = sum(self.sesgo[:, k] * a.exp() for k, a in enumerate(self.peso))
        if fuerza:
            z = (x - self.centro) * self.escala
            h = F.silu(self.baja(F.dropout(z, self.seco_entra, self.training) * x.shape[1] ** 0.5))
            u = u + fuerza * self.sube(F.dropout(h, self.seco, self.training)) * self.crudo
        s = (s + u @ self.base.T).view(n, v, S) + (hay[:, :, None] - 1) * 1e4
        m = s.detach().amax(1, keepdim=True)
        return m[:, 0] + (((self.filo * (s - m)).exp() * peso[:, :, None]).sum(1).log() - peso.sum(1, keepdim=True).log()) / self.filo

    def del_lugar(self, t):
        return self.lugar_peso.exp() * (t["sin_lugar"] * self.lugar_nada.clamp(-7, -1.5)
                                        + (1 - t["sin_lugar"]) * torch.maximum(t["lugar"], self.lugar_piso.clamp(-13, -3)))

    def perdida(self, t, con_lugar, peso, fuerza=1.0):
        s = self(t, fuerza) + t["tapa"]
        s = s + self.del_lugar(t) if con_lugar else s
        return -(peso * torch.log_softmax(s, 1).gather(1, t["y"][:, None])[:, 0]).sum()

    def para_usar(self, fuerza=1.0):
        """Las piezas listas para el vector crudo: s = w x (vector + sube x silu(baja x vector + baja_b)) + b"""
        c = {k: q.detach().cpu() for k, q in self.state_dict().items()}
        pesos = [float(a.detach().exp()) for a in self.peso]
        cada = torch.cat([torch.full((n,), p) for n, p in zip(self.largo, pesos)])
        baja = c["baja.weight"] * c["escala"] * sum(self.largo) ** 0.5
        sale = {"w": c["base"] * cada, "b": c["sesgo"] @ torch.tensor(pesos), "baja": baja, "baja_b": c["baja.bias"] - baja @ c["centro"],
                "sube": fuerza * c["sube.weight"] * (c["crudo"] / cada)[:, None]}
        return {k: q.numpy().astype(np.float32) for k, q in sale.items()}, {
            "filo": self.filo, "volumen": self.volumen, "peso": dict(zip(REDES, pesos)), "lugar_peso": float(c["lugar_peso"].exp()),
            "lugar_piso": float(c["lugar_piso"].clamp(-13, -3).exp()), "lugar_desconocida": float(c["lugar_nada"].clamp(-7, -1.5).exp())}


GRADOS = (0.7, 1.0, 1.4, 2.0)


class Examinador:
    """Mide contra las 11.131 especies con las personas que no entrenan, en dos sentidos: "especie", cada especie pesa
    igual, y "gente", tal como graba la gente. El error es el de la mejor temperatura, que se ajusta despues."""

    def __init__(self, d, vistas):
        self.d, self.orden = d, torch.from_numpy(np.argsort(np.diff(d.ini), kind="stable"))
        y, lista = d.y.numpy(), d.lista
        self.igual = np.where(lista == 0, 1 / np.maximum(np.bincount(y[lista == 0], minlength=S), 1)[y], 0.0)
        # "comunes" ya viene en la proporcion en que graba la gente; si aun no hay, se pesa la prueba para que se parezca
        self.gente = (lista == 1).astype(float) if (lista == 1).sum() > 300 else como_graba_la_gente(d.filas)
        # especies sin ejemplos para entrenar: dicen si la correccion ayuda de verdad o solo empuja hacia lo que ya vio
        self.nuevas = np.where(np.isin(y, vistas), 0.0, self.igual)

    @torch.no_grad()
    def medir(self, red, fuerza=1.0):
        """red: en la CPU. Cada grabacion trae otra cantidad de ventanas, y en la tarjeta cada tamano nuevo aparta memoria que
        no devuelve hasta el final."""
        red.eval()
        notas = {False: [], True: []}
        for i in self.orden.split(64):
            t = self.d.lote(i, "cpu")
            s, y = red(t, fuerza), self.d.y[i]
            for l in (False, True):
                q = s + red.del_lugar(t) if l else s
                o = q.topk(5, 1).indices.cpu()
                e = [-torch.log_softmax(q / g, 1).gather(1, t["y"][:, None])[:, 0].cpu() for g in GRADOS]
                notas[l].append(torch.stack([(o[:, 0] == y).float(), (o == y[:, None]).any(1).float(), *e]))
        red.train()
        k, sale = self.orden.numpy(), {}
        p = lambda v, w: float(np.average(v, weights=w[k])) if w.any() else float("nan")
        for l, t in notas.items():
            a1, a5, *nll = torch.cat(t, 1).numpy()
            sale["con_lugar" if l else "sin_lugar"] = {
                "especie": p(a1, self.igual), "especie5": p(a5, self.igual), "gente": p(a1, self.gente), "gente5": p(a5, self.gente),
                "nuevas": p(a1, self.nuevas), "error": min((p(e, self.igual) + p(e, self.gente)) / 2 for e in nll)}
        return sale


def texto(m):
    return " | ".join(f"{k.replace('_', ' ')}: especie {q['especie']:.1%} (5: {q['especie5']:.1%}) gente {q['gente']:.1%} (5: {q['gente5']:.1%}) "
                      f"sin ejemplos {q['nuevas']:.1%} error {q['error']:.3f}" for k, q in m.items())


def entrenar(d, juez, bases, donde, o, recuerda, semilla=0):
    """Devuelve {estado, vuelta, fuerza, medidas} de la mejor vuelta. o: las opciones. recuerda: la mezcla inicial solo
    depende de los datos y no se repite."""
    torch.manual_seed(semilla)
    azar, inicio = np.random.default_rng(semilla), time.time()
    red = Oido(d.vec, bases, o.adapta, o.seco, o.seco_entra, o.filo, o.volumen)
    copia = copy.deepcopy(red)
    red.to(donde)

    def medir(fuerza):
        with torch.no_grad():
            for a, b in zip(copia.parameters(), red.parameters()):
                a.copy_(b.cpu())
        return juez.medir(copia, fuerza)

    def aprender(i, tope, con_lugar, fuerza=1.0):
        """Suma la correccion que piden las grabaciones i."""
        for parte in i.split(FILAS // tope):
            e = red.perdida(d.lote(parte, donde, azar, tope), con_lugar, (peso[parte] / len(i)).to(donde), fuerza)
            e.backward()
            esperar(e)
    y = d.y.numpy()
    cuantas = np.bincount(y, minlength=S)
    peso = torch.from_numpy(1 / cuantas[y] ** o.parejo).float()     # 1: todas las especies pesan igual; 0: como vengan
    peso = peso / peso.mean()
    if not recuerda:
        nuevas = np.flatnonzero([x["fecha"] >= "2026-04" for x in d.filas])     # se ajusta con lo que nadie ha oido
        opt = Adam([{"params": red.mezcla(), "paso": 0.05}])
        for paso in range(60):
            aprender(torch.from_numpy(azar.choice(nuevas, 186)), 3, paso % 2 == 0, 0.0)
            opt.dar()
        recuerda |= {"mezcla": [float(p) for p in red.mezcla()], "antes": medir(0.0)}
        print(f"  original    {texto(recuerda['antes'])}  {time.time() - inicio:.0f} s", flush=True)
    with torch.no_grad():
        for p, v in zip(red.mezcla(), recuerda["mezcla"]):
            p.fill_(v)
    opt = Adam([{"params": red.mezcla(), "paso": o.paso_mezcla},
                {"params": [*red.baja.parameters(), *red.sube.parameters()], "paso": o.paso, "freno": o.freno}])
    pasos, n, mejor = o.vueltas * (len(d.y) // o.lote), 0, None
    for vuelta in range(1, o.vueltas + 1):
        for i in torch.from_numpy(azar.permutation(len(d.y))).split(o.lote):
            if len(i) < o.lote:                                    # las que sobran entran en otra vuelta
                continue
            ritmo = min(1, (n + 1) / 30) * max(0.03, 1 - n / pasos)
            aprender(i, o.tope, n % 2 == 0)
            opt.dar(ritmo)
            n += 1
        # menos correccion a veces acierta mas: se prueba tambien con una parte
        for fuerza in (0.5, 0.75, 1.0) if vuelta == o.vueltas or vuelta % 3 == 0 else (1.0,):
            m = medir(fuerza)
            print(f"  vuelta {vuelta} x{fuerza:<4} {texto(m)}  {time.time() - inicio:.0f} s", flush=True)
            if mejor is None or nota(m) < nota(mejor["medidas"]):
                mejor = {"estado": {k: v.detach().cpu().clone() for k, v in red.state_dict().items()}, "vuelta": vuelta, "fuerza": fuerza, "medidas": m}
    print(f"  LO MEJOR    {texto(mejor['medidas'])}  (vuelta {mejor['vuelta']}, x{mejor['fuerza']})", flush=True)
    return mejor


def nota(m):
    return m["con_lugar"]["error"] + m["sin_lugar"]["error"]


def fundir(partes, d, bases, o):
    """Varios entrenamientos en una sola red: sus adaptadores, uno al lado del otro, contestan el promedio."""
    red, n = Oido(d.vec, bases, o.adapta * len(partes), filo=o.filo, volumen=o.volumen), len(partes)
    e = [p["estado"] for p in partes]
    junto = {k: sum(x[k] for x in e) / n for k in e[0]}
    junto |= {"baja.weight": torch.cat([x["baja.weight"] for x in e]), "baja.bias": torch.cat([x["baja.bias"] for x in e]),
              "sube.weight": torch.cat([x["sube.weight"] / n for x in e], 1)}
    red.load_state_dict(junto)
    return red


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tanteos", help='compara opciones sin guardar: "adapta=512;adapta=1024,paso=0.001"')
    ap.add_argument("--listas", default="", help="solo estas listas para entrenar, separadas por comas")
    ap.add_argument("--miembros", type=int, default=3, help="cuantos entrenamientos se promedian en la version que se guarda")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--hilos", type=int, default=3)
    for k, v in OPCIONES.items():
        ap.add_argument(f"--{k.replace('_', '-')}", type=type(v), default=v)
    args = ap.parse_args()
    torch.set_num_threads(args.hilos)
    donde, inicio = tarjeta(args.cpu), time.time()
    listas = [x for x in ENTRENA if not args.listas or x[0] in args.listas.split(",")]
    d = Datos(listas, para_entrenar, 6, del_examen() + las_que_validan())
    juez = Examinador(Datos(VALIDA, lambda x: para_validar(x["autor"]), 12, del_examen()), d.y.unique().numpy())
    val = juez.d
    print(f"entrena con {len(d.y)} grabaciones ({d.ini[-1]} ventanas) de {len(d.y.unique())} especies: "
          f"{dict(zip([x[0] for x in listas], np.bincount(d.lista).tolist()))}; valida con {np.bincount(val.lista).tolist()} de "
          f"{len(val.y.unique())} especies y {len({x['autor'] for x in val.filas})} personas, {(juez.nuevas > 0).sum()} de especies sin "
          f"ejemplos. {donde}, {time.time() - inicio:.0f} s", flush=True)
    bases = {"birdnet": cabeza_birdnet(), "perch": imitar_perch()}
    base, recuerda = {k: getattr(args, k) for k in OPCIONES}, {}
    if args.tanteos:
        for t in args.tanteos.split(";"):
            print(f"== {t}", flush=True)
            entrenar(d, juez, bases, donde, SimpleNamespace(**base | {k: type(OPCIONES[k])(v) for k, v in (q.split("=") for q in t.split(",") if q)}), recuerda)
        return
    o = SimpleNamespace(**base)
    partes = [entrenar(d, juez, bases, donde, o, recuerda, k) for k in range(args.miembros)]
    red = fundir(partes, d, bases, o)
    m, fuerza = min(((juez.medir(red, f), f) for f in (0.5, 0.6, 0.75, 0.9, 1.0, 1.15)), key=lambda t: nota(t[0]))
    print(f"LOS {len(partes)} JUNTOS  {texto(m)}  (x{fuerza})", flush=True)
    piezas, numeros = red.para_usar(fuerza)
    numeros |= {"vueltas": [p["vuelta"] for p in partes], "fuerza": fuerza, "opciones": vars(o), "antes": recuerda["antes"], "despues": m,
                "entrena": len(d.y), "valida": len(val.y)}
    # con la lista de lo que entreno, el examen se niega a empezar si algo se colo
    np.savez(CALCULOS / "oido_base.npz", numeros=json.dumps(numeros), entreno=np.array([x["id"] for x in d.filas], "S"), **piezas)
    print("guardado oido_base.npz: sigue mundo/atencion.py --juntar")


if __name__ == "__main__":
    main()
