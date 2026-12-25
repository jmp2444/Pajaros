"""El motor completo, listo para responder: archivo + lugar + fecha -> respuesta para la pagina.

Usa mundo/decidir.py y mundo/calibracion.json, lo mismo con lo que se midio.
"""
import numpy as np

from comun import DATOS, SEGUNDOS, SR, abrir_audio, leer, ventanas
from decidir import (calibracion, con_lugar, decidir, es_ave, juntar, oir_ventanas, otra_cosa, puntaje_foto, seguridad, senales,
                     senales_foto)
from lugar import Lugar

MAX_AUDIO = 300           # segundos: hasta 5 minutos


def disponible():
    c = calibracion()
    return {"sonido": "sonido_completo" in c, "foto": "foto_completo" in c}


class Motor:
    _lugar = None

    def lugar(self, sitio):
        """Probabilidad de cada especie en ese sitio y fecha, o None."""
        if sitio is None:
            return None
        if Motor._lugar is None:
            Motor._lugar = Lugar()
        la, lo, f = sitio
        return Motor._lugar.probabilidad([la], [lo], [f])[0]

    def seguro(self, s, g):
        """(seguridad por especie, los cortes que tocan): se calibran aparte con lugar y sin lugar."""
        m = self.c["sin_lugar" if g is None else "con_lugar"]
        return seguridad(con_lugar(s, g, self.c), m["temperatura"]), {**m, "umbral_no_ave": self.c.get("umbral_no_ave", 0)}

    @staticmethod
    def lista(k, p, g):
        return [{"i": int(i), "p": round(float(p[i]), 4),
                 "lugar": None if g is None or np.isnan(g[i]) else round(float(g[i]), 3)} for i in k]


class MotorSonido(Motor):
    def __init__(self):
        from oido import Oido
        self.c = calibracion()["sonido_completo"]
        self.oido = Oido()
        self.otras = {int(x["salida"]): x["etiqueta"] for x in leer(DATOS / "etiquetas_birdnet_fuente.csv") if x["ave"] != "1"}

    def responder(self, ruta, sitio=None):
        y = abrir_audio(ruta, MAX_AUDIO)
        if np.abs(y).max() < 1e-4:
            return {"estado": "vacio", "lista": [], "momentos": []}
        x, ini = ventanas(y, maximo=None)
        r, g = self.oido.oir(x), self.lugar(sitio)
        s = oir_ventanas("completo", {m: v["logits"] for m, v in r.items()}, {m: v["vector"] for m, v in r.items()})
        # cada tramo por separado, para la linea de tiempo
        momentos = []
        for i in range(len(x)):
            uno = {m: {k: v[i:i + 1] for k, v in q.items()} for m, q in r.items()}
            p, c = self.seguro(s[i], g)
            estado, k = decidir(p, c, es_ave(senales(s[i], otra_cosa("completo", uno)), self.c))
            if estado in ("ave", "quiza"):
                momentos.append({"ini": round(float(ini[i]), 2), "fin": round(float(ini[i]) + SEGUNDOS, 2), "i": int(k[0]),
                                 "p": round(float(p[k[0]]), 4)})
        # la respuesta de la grabacion usa los seis tramos con mas energia, igual que en la medicion
        _, elegidos = ventanas(y, maximo=6)
        j = [int(np.abs(ini - t).argmin()) for t in elegidos]
        todo, otra = juntar(s[j]), otra_cosa("completo", {m: {k: v[j] for k, v in q.items()} for m, q in r.items()})
        p, c = self.seguro(todo, g)
        estado, k = decidir(p, c, es_ave(senales(todo, otra), self.c))
        sale = {"estado": estado, "lista": self.lista(k, p, g), "momentos": momentos, "segundos": round(len(y) / SR, 1)}
        if estado == "no_es_ave":
            cual = r["birdnet"]["cual"][j]
            sale["otra"] = self.otras.get(int(cual[r["birdnet"]["no_ave"][j].argmax()]), "")
        return sale


class MotorFoto(Motor):
    def __init__(self):
        from ojo import Ojo
        self.c = calibracion()["foto_completo"]
        self.ojos = {o: Ojo(o) for o in self.c["peso"]}

    def responder(self, cosa, sitio=None):
        from ojo import abrir
        foto = abrir(cosa)
        vistas = [foto, foto.transpose(0)]          # la foto y su espejo
        v = {o: ojo.ver(vistas) for o, ojo in self.ojos.items()}
        s, g = puntaje_foto(v, self.c).mean(0), self.lugar(sitio)
        p, c = self.seguro(s, g)
        estado, k = decidir(p, c, es_ave(senales_foto(s, v), self.c))
        return {"estado": estado, "lista": self.lista(k, p, g), "momentos": []}
