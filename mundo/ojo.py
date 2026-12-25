"""Los ojos: convierten una foto en un vector. Encima de cada uno va una cabeza nuestra.

  grande     BioCLIP 2.5 (MIT), 1.024 numeros por foto. Corre en este computador.
  mediano    Bio-DINO destilado M/14 (Apache 2.0), 1.024 numeros. Cabe en el navegador.
  chico      Bio-DINO destilado S/14 (Apache 2.0), 768 numeros. Cabe en el navegador.

  from ojo import Ojo
  v = Ojo("mediano").ver([foto_abierta])       -> (1, 1024)
"""
import io

import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps

from comun import BASE

CLIP_M, CLIP_D = (0.48145466, 0.4578275, 0.40821073), (0.26862954, 0.26130258, 0.27577711)
DINO = BASE / "biodino"
OJOS = {
    "grande": {"ruta": BASE / "bioclip25" / "visual_fp16.onnx", "lado": 224, "media": CLIP_M, "desv": CLIP_D},
    "mediano": {"ruta": DINO / "rope_deit3_m14_dino-v2-dist-bio" / "visual_fp16.onnx", "lado": 252,
                "media": (0.5,) * 3, "desv": (0.5,) * 3, "exacto": True},
    "chico": {"ruta": DINO / "vit_reg1_s14_ls_dino-v2-dist-bio" / "visual_fp16.onnx", "lado": 252,
              "media": (0.5,) * 3, "desv": (0.5,) * 3, "exacto": True},
}


def abrir(cosa):
    """Foto RGB derecha (respeta la rotacion del celular) desde una ruta o desde sus bytes."""
    foto = Image.open(io.BytesIO(cosa) if isinstance(cosa, bytes) else cosa)
    foto = ImageOps.exif_transpose(foto)
    if foto.mode in ("RGBA", "LA", "P"):
        foto = foto.convert("RGBA")
        fondo = Image.new("RGBA", foto.size, "white")
        foto = Image.alpha_composite(fondo, foto)
    return foto.convert("RGB")


def encuadrar(foto, lado):
    """El lado corto a `lado` pixeles y recorte del centro: (lado, lado, 3) en bytes."""
    w, h = foto.size
    m = min(w, h)
    x0, y0 = (w - m) / 2, (h - m) / 2
    return np.asarray(foto.resize((lado, lado), Image.BICUBIC, box=(x0, y0, x0 + m, y0 + m), reducing_gap=3.0), np.uint8)


def a_entrada(pixeles, ojo):
    """(n, lado, lado, 3) en bytes -> (n, 3, lado, lado) normalizado en fp16."""
    c = OJOS[ojo]
    x = (np.asarray(pixeles, np.float32) / 255 - np.array(c["media"], np.float32)) / np.array(c["desv"], np.float32)
    return x.transpose(0, 3, 1, 2).astype(np.float16)


class Ojo:
    def __init__(self, cual, gpu=True, hilos=8):
        o = ort.SessionOptions()
        o.log_severity_level = 3
        prov = ["CPUExecutionProvider"]
        en_gpu = gpu and "DmlExecutionProvider" in ort.get_available_providers()
        o.intra_op_num_threads = 2 if en_gpu else hilos            # en la GPU sobran, y girando estorban
        o.add_session_config_entry("session.intra_op.allow_spinning", "0" if en_gpu else "1")
        if en_gpu:
            o.enable_mem_pattern = False
            # el controlador de AMD resume mal la atencion de estas redes (coseno 0,99 con la CPU): sin sus
            # atajos da lo mismo que la CPU (0,99999). En BioCLIP no hace falta.
            atajos = {"disable_metacommands": "true"} if OJOS[cual].get("exacto") else {}
            prov = [("DmlExecutionProvider", atajos)] + prov
        self.cual, self.lado = cual, OJOS[cual]["lado"]
        self.red = ort.InferenceSession(str(OJOS[cual]["ruta"]), o, providers=prov)

    def correr(self, x):
        """De a una foto: en la Radeon es lo mas rapido y no falla."""
        return np.concatenate([self.red.run(None, {"foto": x[i:i + 1]})[0] for i in range(len(x))]).astype(np.float32)

    def ver(self, fotos):
        return self.correr(a_entrada([encuadrar(f, self.lado) for f in fotos], self.cual))


def normalizar(v, cual):
    """El vector del mediano y del chico trae dos mitades (resumen y promedio): cada una se lleva a largo 1."""
    partes = np.split(v.astype(np.float32), 1 if cual == "grande" else 2, axis=1)
    return np.concatenate([q / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-6) for q in partes], 1) / len(partes) ** 0.5
