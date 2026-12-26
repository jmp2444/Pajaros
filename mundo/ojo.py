"""El ojo: convierte una foto en un vector. Encima va nuestra cabeza (entrenar_ojo.py).

  Ojo         Bio-DINO destilado M/14 (Apache 2.0), el mismo en este computador y en la pagina. Da 1.024 numeros por foto y un
              mapa de 18 x 18 con la probabilidad de que haya un ave en cada pedazo. Si el ave sale pequena, la recorta y
              mira otra vez
  OjoDeLotes  el mismo, en la tarjeta y de a varias fotos: para mirar miles
  OjoGrande   BioCLIP 2.5 H/14 (MIT), solo en este computador y con tarjeta grafica: pesa 1,3 GB. Con las mismas fotos para
              aprender falla la mitad de veces. Mira la foto y el recorte que encontro el otro

  from ojo import Ojo, abrir
  centro, recorte, caja = Ojo().mirar(abrir("foto.jpg"))
"""
import io

import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps

from comun import BASE, CALCULOS, ArchivoMalo

RED = BASE / "biodino" / "rope_deit3_m14_dino-v2-dist-bio"
GRANDE = BASE / "bioclip25" / "visual_fundida_fp16.onnx"
# {red: en cuantas partes se normaliza su vector}. El nombre es tambien la carpeta en mundo/calculos/<lista>/
PARTES = {"mediano": 2, "grande": 1}
NOMBRE = "mediano"
LADO, G = 252, 18
LOTE = 2                    # fotos a la vez en OjoDeLotes: con mas, la Radeon rinde menos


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


def encuadrar(foto, caja=None, lado=LADO):
    """El cuadrado del centro, o la caja (x0, y0, lado) si se pide, reducido a lado x lado: (252, 252, 3) en bytes."""
    w, h = foto.size
    m = min(w, h)
    x0, y0, l = caja or ((w - m) / 2, (h - m) / 2, m)
    return np.asarray(foto.resize((lado, lado), Image.BICUBIC, box=(x0, y0, x0 + l, y0 + l), reducing_gap=3.0), np.uint8)


def a_entrada(pixeles, tipo=np.float32):
    """(n, 252, 252, 3) en bytes -> (n, 3, 252, 252) entre -1 y 1. Un byte solo tiene 256 valores: ya vienen calculados."""
    return (np.arange(256, dtype=np.float32) / 127.5 - 1).astype(tipo)[np.asarray(pixeles, np.uint8)].transpose(0, 3, 1, 2)


def hay_tarjeta():
    return "DmlExecutionProvider" in ort.get_available_providers()


def abrir_red(ruta, gpu, hilos=8):
    """ruta: el archivo, o el modelo en bytes."""
    o = ort.SessionOptions()
    o.log_severity_level, o.intra_op_num_threads = 3, hilos
    if not gpu:
        return ort.InferenceSession(ruta if isinstance(ruta, bytes) else str(ruta), o, providers=["CPUExecutionProvider"])
    o.enable_mem_pattern, o.intra_op_num_threads = False, 2
    o.add_session_config_entry("session.intra_op.allow_spinning", "0")                # girando estorban a los demas
    # de a una foto y con el tamano fijo, la tarjeta arma toda la red en un solo programa: tres veces mas rapido.
    # Con el tamano libre va operacion por operacion y el controlador de AMD ademas resume mal la atencion
    o.add_free_dimension_override_by_name("lote", 1)
    return ort.InferenceSession(ruta if isinstance(ruta, bytes) else str(ruta), o, providers=["DmlExecutionProvider", "CPUExecutionProvider"])


class Ojo:
    def __init__(self, gpu=True, hilos=8):
        gpu = gpu and hay_tarjeta()
        self.tipo = np.float16 if gpu else np.float32
        self.red = abrir_red(RED / f"visual_mapa_{'fp16' if gpu else 'fp32'}.onnx", gpu, hilos)
        with np.load(CALCULOS / "recorte.npz") as z:
            self.w, self.b = z["w"], z["b"]

    def correr(self, x):
        """(vectores (n, 1024), mapas (n, 18, 18)). De a una foto: en la Radeon es lo mas rapido y no falla."""
        v, p = zip(*[self.red.run(None, {"foto": x[i:i + 1].astype(self.tipo, copy=False)}) for i in range(len(x))])
        s = np.concatenate(p).astype(np.float32) @ self.w + self.b
        return np.concatenate(v).astype(np.float32), (1 / (1 + np.exp(-s))).reshape(-1, G, G)

    def mirar(self, foto, caja=None):
        """(vector del centro, vector del recorte, caja). La caja se busca sola si no se da. Si no hace falta recortar,
        los dos vectores son el mismo y la caja es None."""
        v, mapa = self.correr(a_entrada([encuadrar(foto)]))
        caja = caja or caja_del_ave(mapa[0], *foto.size)
        return v[0], (v if caja is None else self.correr(a_entrada([encuadrar(foto, caja)]))[0])[0], caja


class OjoDeLotes(Ojo):
    """El procesador y la tarjeta comparten la energia del portatil: cuanto menos haga el procesador, mas rapido va la tarjeta. Por eso el
    mapa tambien se calcula alla y no hay que traer los pedazos."""

    def __init__(self):
        import onnx
        from onnx import TensorProto, helper, numpy_helper
        m, self.tipo = onnx.load(RED / "visual_lotes_fp16.onnx"), np.float16
        with np.load(CALCULOS / "recorte.npz") as z:
            m.graph.initializer.extend([numpy_helper.from_array(x, n) for n, x in (
                ("mapa.w", z["w"][:, None].astype(np.float16)), ("mapa.b", z["b"].reshape(1).astype(np.float16)), ("mapa.forma", np.array([LOTE, G, G])))])
        m.graph.node.extend([helper.make_node("MatMul", ["pedazos", "mapa.w"], ["m0"]), helper.make_node("Add", ["m0", "mapa.b"], ["m1"]),
                             helper.make_node("Sigmoid", ["m1"], ["m2"]), helper.make_node("Reshape", ["m2", "mapa.forma"], ["mapa"])])
        del m.graph.output[1]
        m.graph.output.append(helper.make_tensor_value_info("mapa", TensorProto.FLOAT16, [LOTE, G, G]))
        self.red = abrir_red(m.SerializeToString(), True)

    def correr(self, x):
        v, m = [], []
        for i in range(0, len(x), LOTE):
            q = x[i:i + LOTE].astype(self.tipo, copy=False)
            if len(q) < LOTE:
                q = np.concatenate([q, np.zeros((LOTE - len(q), *q.shape[1:]), q.dtype)])
            a, b = self.red.run(["vector", "mapa"], {"foto": q})
            v.append(a[:len(x) - i])
            m.append(b[:len(x) - i])
        return np.concatenate(v).astype(np.float32), np.concatenate(m).astype(np.float32)


class OjoGrande:
    LADO = 224
    MEDIA, ESCALA = np.array((0.48145466, 0.4578275, 0.40821073), np.float32), np.array((0.26862954, 0.26130258, 0.27577711), np.float32)

    def __init__(self):
        self.red = abrir_red(GRANDE, True)

    def entrada(self, foto, caja=None):
        x = encuadrar(foto, caja, self.LADO) / np.float32(255)
        return ((x - self.MEDIA) / self.ESCALA).transpose(2, 0, 1)[None].astype(np.float16)

    def correr(self, x):
        return self.red.run(None, {"foto": x})[0].astype(np.float32)

    def mirar(self, foto, caja=None):
        """(vector de la foto entera, vector del recorte)"""
        v = self.correr(self.entrada(foto))[0]
        return v, v if caja is None else self.correr(self.entrada(foto, caja))[0]


def normalizar(v, red=NOMBRE):
    """El vector del ojo mediano trae dos mitades (el resumen y el promedio de los pedazos): cada una se lleva a largo 1.
    El del grande es uno solo."""
    n = PARTES[red]
    return np.concatenate([q / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-6) for q in np.split(v.astype(np.float32), n, axis=1)], 1) / n ** 0.5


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
