"""El motor completo, listo para responder: archivo + lugar + fecha -> respuesta para la pagina.

Usa mundo/decidir.py y mundo/calibracion.json, lo mismo con lo que se midio.
"""
import numpy as np

from comun import CALCULOS, DATOS, SEGUNDOS, SR, abrir_audio, aves, leer, ventanas
from decidir import calibracion, decidir, mezclar, resumir, seguridad
from lugar import Lugar

MAX_AUDIO = 300           # segundos: hasta 5 minutos


def disponible():
    c = calibracion()
    return {"sonido": "sonido" in c, "foto": "foto" in c and all((CALCULOS / f"cabeza_{o}.npz").exists() for o in c["foto"]["pesos"])}


class ConLugar:
    _lugar = None

    def lugar(self, sitio):
        if sitio is None:
            return None
        if ConLugar._lugar is None:
            ConLugar._lugar = Lugar()
        la, lo, f = sitio
        return ConLugar._lugar.probabilidad([la], [lo], [f])

    @staticmethod
    def lista(k, p, g):
        return [{"i": int(i), "p": round(float(p[i]), 4),
                 "lugar": None if g is None or np.isnan(g[0, i]) else round(float(g[0, i]), 3)} for i in k]


class MotorSonido(ConLugar):
    def __init__(self):
        from oido import Oido
        self.c = calibracion()["sonido"]
        self.oido = Oido(tuple(self.c["pesos"]))
        self.otras = {int(x["salida"]): x["etiqueta"] for x in leer(DATOS / "etiquetas_birdnet_fuente.csv") if x["ave"] != "1"}

    def responder(self, ruta, sitio=None):
        y = abrir_audio(ruta, MAX_AUDIO)
        if np.abs(y).max() < 1e-4:
            return {"estado": "vacio", "lista": [], "momentos": []}
        x, ini = ventanas(y, maximo=None)
        r = self.oido.oir(x)
        g = self.lugar(sitio)
        # cada tramo por separado, para la linea de tiempo
        momentos = []
        por_tramo = {m: np.stack([resumir(m, v["logits"][i:i + 1]) for i in range(len(x))]) for m, v in r.items()}
        pt = seguridad(mezclar(por_tramo, None if g is None else np.repeat(g, len(x), 0), self.c))
        no_ave = r["birdnet"]["no_ave"] - r["birdnet"]["logits"].max(1) > self.c["margen_no_ave"]
        for i in range(len(x)):
            estado, k = decidir(pt[i], self.c, no_ave[i])
            if estado in ("ave", "quiza"):
                momentos.append({"ini": round(float(ini[i]), 2), "fin": round(float(ini[i]) + SEGUNDOS, 2), "i": int(k[0]),
                                 "p": round(float(pt[i, k[0]]), 4)})
        # la respuesta de la grabacion usa los tramos con mas energia, igual que en la medicion
        _, elegidos = ventanas(y, maximo=6)
        j = [int(np.abs(ini - s).argmin()) for s in elegidos]
        p = seguridad(mezclar({m: resumir(m, v["logits"][j])[None] for m, v in r.items()}, g, self.c))[0]
        mudo = bool(no_ave[j].mean() > 0.5)
        estado, k = decidir(p, self.c, mudo)
        sale = {"estado": estado, "lista": self.lista(k, p, g), "momentos": momentos, "segundos": round(len(y) / SR, 1)}
        if mudo:
            sale["otra"] = self.otra(r["birdnet"], j)
        return sale

    def otra(self, r, j):
        return self.otras.get(int(np.bincount(r["cual"][j]).argmax()), "") if "cual" in r else ""


class MotorFoto(ConLugar):
    def __init__(self):
        from ojo import Ojo
        self.c = calibracion()["foto"]
        self.ojos = {o: Ojo(o) for o in self.c["pesos"]}
        self.cabezas = {o: dict(np.load(CALCULOS / f"cabeza_{o}.npz")) for o in self.ojos}

    def responder(self, cosa, sitio=None):
        from ojo import abrir
        foto = abrir(cosa)
        vistas = [foto, foto.transpose(0)]          # la foto y su espejo
        partes = {}
        for o, ojo in self.ojos.items():
            partes[o] = aplicar_cabeza(ojo.ver(vistas), self.cabezas[o], o).mean(0, keepdims=True)
        g = self.lugar(sitio)
        p = seguridad(mezclar(partes, g, self.c))[0]
        estado, k = decidir(p, self.c)
        return {"estado": estado, "lista": self.lista(k, p, g), "momentos": []}


def aplicar_cabeza(v, cabeza, ojo):
    """Vectores de un ojo -> puntaje por especie (n, 11131). Las especies sin foto quedan muy abajo."""
    from ojo import normalizar
    s = normalizar(v, ojo) @ cabeza["w"].T + cabeza["b"]
    sale = np.full((len(v), len(aves())), s.min() - 5, np.float32)
    sale[:, cabeza["especies"]] = s
    return sale
