"""El motor completo, listo para responder: archivo + lugar + fecha -> respuesta para la pagina.

Usa mundo/decidir.py y mundo/calibracion.json, lo mismo con lo que se midio.
"""
import numpy as np

from comun import SEGUNDOS, SR, abrir_audio, energia, memoria_libre, partir, ventanas
from decidir import (CABEZAS_FOTO, cabeza, calibracion, con_el_grande, con_lugar, decidir, es_ave, juntar, oir_ventanas, otra_cosa,
                     otras_cosas, puntaje_foto, seguridad, senales, senales_foto)
from lugar import Lugar

MAX_AUDIO = 300           # segundos: hasta 5 minutos


def disponible():
    c = calibracion()
    return {k: k in c for k in ("sonido", "foto")}


def con_el_ojo_grande():
    """El ojo grande acierta mas, pero pide tarjeta grafica y unos 3 GB de memoria: si no los hay, responde el de la pagina."""
    from ojo import GRANDE, hay_tarjeta
    return "foto_grande" in calibracion() and GRANDE.exists() and CABEZAS_FOTO["grande"].exists() and hay_tarjeta() and memoria_libre() > 4000


class Motor:
    _lugar = None

    def lugar(self, sitio):
        """Probabilidad de cada especie en ese sitio y fecha, o None."""
        if sitio is None:
            return None
        if Motor._lugar is None:
            Motor._lugar = Lugar()
        puntos, f = sitio                    # un lugar grande tiene varios puntos: vale donde sea mas probable
        return np.fmax.reduce(Motor._lugar.probabilidad([la for la, _ in puntos], [lo for _, lo in puntos], [f] * len(puntos)))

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
        from oido import OidoLiviano
        self.c, self.oido = calibracion()["sonido"], OidoLiviano()

    def responder(self, ruta, sitio=None):
        y = abrir_audio(ruta, MAX_AUDIO)
        if np.abs(y).max() < 1e-4:
            return {"estado": "vacio", "lista": [], "momentos": []}
        x, ini = ventanas(y, maximo=None)
        v, g = {m: q["vector"] for m, q in self.oido.oir(x).items()}, self.lugar(sitio)
        s = oir_ventanas(v)
        # cada tramo por separado, para la linea de tiempo
        momentos, suena = [], otras_cosas(v)
        p, c = self.seguro(s, g)
        aves = es_ave(senales(s, suena.max(1)), self.c)
        for i in range(len(x)):
            estado, k = decidir(p[i], c, aves[i])
            if estado in ("ave", "quiza"):
                momentos.append({"ini": round(float(ini[i]), 2), "fin": round(float(ini[i]) + SEGUNDOS, 2), "i": int(k[0]),
                                 "p": round(float(p[i, k[0]]), 4)})
        # la respuesta de la grabacion usa los tramos con mas energia, igual que en la medicion
        _, elegidos = ventanas(y, maximo=self.c["ventanas"])
        j = [int(np.abs(ini - t).argmin()) for t in elegidos]
        todo = juntar(s[j], self.c.get("filo", 1.0), energia(partir(y)[0])[j], self.c.get("volumen", 0.0))
        p, c = self.seguro(todo, g)
        estado, k = decidir(p, c, es_ave(senales(todo, otra_cosa(suena[j])), self.c))
        sale = {"estado": estado, "lista": self.lista(k, p, g), "momentos": momentos, "segundos": round(len(y) / SR, 1)}
        if estado == "no_es_ave":
            sale["otra"] = str(cabeza()["otras"][suena[j].max(0).argmax()])
        return sale


class MotorFoto(Motor):
    def __init__(self):
        from ojo import Ojo, OjoGrande
        self.c, self.ojo, self.grande = calibracion()["foto"], Ojo(), None
        if con_el_ojo_grande():
            self.c, self.grande = calibracion()["foto_grande"], OjoGrande()

    def responder(self, cosa, sitio=None, cuadro=None):
        """cuadro: el que escogio la persona (x sobre el ancho, y sobre el alto, lado sobre el lado menor); None: recorta solo."""
        from ojo import abrir
        foto = abrir(cosa)
        w, h = foto.size
        if cuadro:
            l = cuadro[2] * min(w, h)
            cuadro = min(cuadro[0] * w, w - l), min(cuadro[1] * h, h - l), l
        centro, recorte, caja = self.ojo.mirar(foto, cuadro)
        s = puntaje_foto(centro[None], recorte[None])
        ave = es_ave(senales_foto(centro[None], recorte[None], s), self.c)[0]
        if self.grande:
            a, b = self.grande.mirar(foto, caja)
            s = con_el_grande(s, puntaje_foto(a[None], b[None], "grande"), self.c)
        g = self.lugar(sitio)
        p, c = self.seguro(s[0], g)
        estado, k = decidir(p, c, ave)
        # donde miro, en partes del ancho y del alto: la pagina dibuja el cuadro
        donde = caja and [round(v, 4) for v in (caja[0] / w, caja[1] / h, caja[2] / w, caja[2] / h)]
        return {"estado": estado, "lista": self.lista(k, p, g), "momentos": [], "recorte": donde, "ojo_grande": bool(self.grande)}
