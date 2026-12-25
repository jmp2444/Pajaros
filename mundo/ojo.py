"""El ojo: convierte una foto en un vector. Encima va nuestra cabeza (entrenar_ojo.py).

Es Bio-DINO destilado M/14 (Apache 2.0), el mismo en este computador y en la pagina. Da 1.024 numeros por foto y un mapa
de 18 x 18 con la probabilidad de que haya un ave en cada pedazo. Si el ave sale pequena, la recorta y mira otra vez.

  from ojo import Ojo, abrir
  centro, recorte, caja = Ojo().mirar(abrir("foto.jpg"))
"""
import io

import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps

from comun import BASE, CALCULOS, ArchivoMalo

RED = BASE / "biodino" / "rope_deit3_m14_dino-v2-dist-bio"
NOMBRE = "mediano"            # la carpeta de sus vectores en mundo/calculos/<lista>/
LADO, G = 252, 18


def abrir(cosa):
    """Foto RGB derecha (respeta la rotacion del celular) desde una ruta o desde sus bytes."""
    try:
        foto = ImageOps.exif_transpose(Image.open(io.BytesIO(cosa) if isinstance(cosa, bytes) else cosa))
        if foto.mode in ("RGBA", "LA", "P"):
            foto = foto.convert("RGBA")
            foto = Image.alpha_composite(Image.new("RGBA", foto.size, "white"), foto)
        return foto.convert("RGB")
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as e:
        raise ArchivoMalo(f"no pude abrir la foto: {type(e).__name__}") from e


def encuadrar(foto, caja=None):
    """El cuadrado del centro, o la caja (x0, y0, lado) si se pide, a 252 x 252: (252, 252, 3) en bytes."""
    w, h = foto.size
    m = min(w, h)
    x0, y0, l = caja or ((w - m) / 2, (h - m) / 2, m)
    return np.asarray(foto.resize((LADO, LADO), Image.BICUBIC, box=(x0, y0, x0 + l, y0 + l), reducing_gap=3.0), np.uint8)


def a_entrada(pixeles):
    """(n, 252, 252, 3) en bytes -> (n, 3, 252, 252) entre -1 y 1."""
    return (np.asarray(pixeles, np.float32) / 127.5 - 1).transpose(0, 3, 1, 2)


class Ojo:
    def __init__(self, gpu=True, hilos=8):
        o = ort.SessionOptions()
        o.log_severity_level = 3
        prov, tipo = ["CPUExecutionProvider"], "fp32"
        o.intra_op_num_threads = hilos
        if gpu and "DmlExecutionProvider" in ort.get_available_providers():
            tipo, o.enable_mem_pattern, o.intra_op_num_threads = "fp16", False, 2
            o.add_session_config_entry("session.intra_op.allow_spinning", "0")        # girando estorban a los demas
            # de a una foto y con el tamano fijo, la tarjeta arma toda la red en un solo programa: tres veces mas rapido.
            # Con el tamano libre va operacion por operacion y el controlador de AMD ademas resume mal la atencion
            o.add_free_dimension_override_by_name("lote", 1)
            prov = ["DmlExecutionProvider"] + prov
        self.tipo = np.float16 if tipo == "fp16" else np.float32
        self.red = ort.InferenceSession(str(RED / f"visual_mapa_{tipo}.onnx"), o, providers=prov)
        with np.load(CALCULOS / "recorte.npz") as z:
            self.w, self.b = z["w"], z["b"]

    def correr(self, x):
        """(vectores (n, 1024), mapas (n, 18, 18)). De a una foto: en la Radeon es lo mas rapido y no falla."""
        v, p = zip(*[self.red.run(None, {"foto": x[i:i + 1].astype(self.tipo)}) for i in range(len(x))])
        s = np.concatenate(p).astype(np.float32) @ self.w + self.b
        return np.concatenate(v).astype(np.float32), (1 / (1 + np.exp(-s))).reshape(-1, G, G)

    def mirar(self, foto, caja=None):
        """(vector del centro, vector del recorte, caja). La caja se busca sola si no se da. Si no hace falta recortar,
        los dos vectores son el mismo y la caja es None."""
        v, mapa = self.correr(a_entrada([encuadrar(foto)]))
        caja = caja or caja_del_ave(mapa[0], *foto.size)
        return v[0], (v if caja is None else self.correr(a_entrada([encuadrar(foto, caja)]))[0])[0], caja


def normalizar(v):
    """El vector trae dos mitades (el resumen y el promedio de los pedazos): cada una se lleva a largo 1."""
    a, b = np.split(v.astype(np.float32), 2, axis=1)
    largo = lambda q: np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-6)
    return np.concatenate([a / largo(a), b / largo(b)], 1) / 2 ** 0.5


def caja_del_ave(mapa, ancho, alto, margen=1.35, minimo=0.25):
    """Donde recortar para que el ave llene la foto: (x0, y0, lado) en pixeles de la foto, o None si no hace falta.

    mapa: (18, 18), que tan probable es que haya un ave en cada pedazo del recorte del centro. Se toma la mancha
    con mas ave, se le da aire alrededor y se deja cuadrada y dentro de la foto. La pagina hace la misma cuenta.
    """
    g, m = len(mapa), min(ancho, alto)
    if mapa.max() < 0.3:
        return None
    si = mapa >= max(0.4, 0.5 * mapa.max()) if mapa.max() >= 0.4 else mapa >= 0.5 * mapa.max()
    vistos, mejor = np.zeros_like(si), (0.0, None)
    for i, j in zip(*np.nonzero(si)):
        if vistos[i, j]:
            continue
        pila, mancha = [(i, j)], []
        vistos[i, j] = True
        while pila:
            a, b = pila.pop()
            mancha.append((a, b))
            for c in range(max(a - 1, 0), min(a + 2, g)):
                for d in range(max(b - 1, 0), min(b + 2, g)):
                    if si[c, d] and not vistos[c, d]:
                        vistos[c, d] = True
                        pila.append((c, d))
        q = np.array(mancha)
        suma = float(mapa[q[:, 0], q[:, 1]].sum())
        if suma > mejor[0]:
            mejor = (suma, q)
    q, paso = mejor[1], m / g
    (y0, x0), (y1, x1) = q.min(0) * paso, (q.max(0) + 1) * paso
    lado = max(max(x1 - x0, y1 - y0) * margen, minimo * m)
    if lado >= 0.85 * m:
        return None
    cx, cy = (ancho - m) / 2 + (x0 + x1) / 2, (alto - m) / 2 + (y0 + y1) / 2
    return float(np.clip(cx - lado / 2, 0, ancho - lado)), float(np.clip(cy - lado / 2, 0, alto - lado)), float(lado)
