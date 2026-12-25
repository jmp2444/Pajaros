"""El oido mundial: BirdNET completo y Perch 2 sobre las mismas ventanas de 5 s.

  from oido import Oido
  o = Oido()                 usa la GPU si el entorno la tiene (onnxruntime-directml)
  r = o.oir(ventanas)        logits por especie de cada modelo, sus vectores y que tanto suena a otra cosa

Los dos modelos llegan al mismo orden: las 11.131 especies de mundo/datos/especies_mundo.csv.
"""
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext

import numpy as np
import onnxruntime as ort

from atencion import ATENTO
from comun import BASE, a_especies, leer, DATOS

MODELOS = {
    "birdnet": (BASE / "birdnet" / "birdnet_mundo.onnx", "logits", "embeddings", "birdnet_fuente"),
    "perch": (BASE / "perch" / "perch_v2_no_dft.onnx", "label", "embedding", "perch"),
}
VACIO = {"birdnet": -30.0, "perch": -30.0}
# las dos redes sin sus cabezas: lo unico que necesita nuestra respuesta. La de BirdNET trae sus bloques de atencion, en 4 bits
LIVIANAS = {
    "birdnet": (ATENTO, "input", {"vector": "embeddings", "atencion": "atencion"}),
    "perch": (BASE / "perch" / "vector_fp32.onnx", "inputs", {"vector": "embedding"}),
}


def sesion(ruta, gpu, hilos):
    o = ort.SessionOptions()
    o.log_severity_level = 3
    prov = ["CPUExecutionProvider"]
    en_gpu = gpu and "DmlExecutionProvider" in ort.get_available_providers()
    # con la GPU los hilos de CPU casi no trabajan, pero se quedan girando mientras esperan: dos y sin girar
    o.intra_op_num_threads = 2 if en_gpu else hilos
    o.add_session_config_entry("session.intra_op.allow_spinning", "0" if en_gpu else "1")
    # las matrices de atencion vienen en 4 bits: se abren una sola vez, al cargar, y no en cada ventana. Aqui la memoria alcanza
    o.add_session_config_entry("session.disable_quant_qdq", "1")
    if en_gpu:
        o.enable_mem_pattern = False
        prov = ["DmlExecutionProvider"] + prov
    return ort.InferenceSession(str(ruta), o, providers=prov)


class Oido:
    def __init__(self, modelos=("birdnet", "perch"), gpu=True, hilos=8, lote=1):
        self.modelos, self.lote = modelos, lote
        self.sesiones = {m: sesion(MODELOS[m][0], gpu, hilos) for m in modelos}
        # DirectML se cae si dos modelos usan la GPU al mismo tiempo: comparten un solo turno
        en_gpu = any("Dml" in p for s in self.sesiones.values() for p in s.get_providers())
        uno = threading.Lock()
        self.turno = {m: uno if en_gpu else nullcontext() for m in modelos}
        # salidas que no son aves: ranas, insectos, mamiferos, voces, motores
        self.no_ave = {}
        for m in modelos:
            f = leer(DATOS / f"etiquetas_{MODELOS[m][3]}.csv")
            self.no_ave[m] = np.array([int(x["salida"]) for x in f if x["ave"] != "1"])

    def escuchar(self, m, x):
        """Lo que oye un solo modelo."""
        s, (_, sal, vec, tabla) = self.sesiones[m], MODELOS[m]
        ent = s.get_inputs()[0].name
        partes = []
        with self.turno[m]:
            for i in range(0, len(x), self.lote):
                partes.append(s.run([sal, vec], {ent: x[i:i + self.lote]}))
        logits = np.concatenate([p[0] for p in partes])
        return {"logits": a_especies(logits, tabla, VACIO[m]), "vector": np.concatenate([p[1] for p in partes]),
                "no_ave": logits[:, self.no_ave[m]].max(1), "cual": self.no_ave[m][logits[:, self.no_ave[m]].argmax(1)]}

    def oir(self, x):
        """x: (n, 160000). Devuelve {modelo: {logits (n, 11131), vector, no_ave (n,)}}."""
        if len(self.modelos) == 1:
            return {self.modelos[0]: self.escuchar(self.modelos[0], x)}
        with ThreadPoolExecutor(len(self.modelos)) as ex:
            return dict(zip(self.modelos, ex.map(lambda m: self.escuchar(m, x), self.modelos)))


class OidoLiviano:
    """Los vectores y lo que dicen los bloques de atencion. En la CPU usa un hilo por ventana y se puede llamar desde varios hilos a la vez."""

    def __init__(self, modelos=("birdnet", "perch"), gpu=False, hilos=4):
        self.sesiones = {m: sesion(LIVIANAS[m][0], gpu, 1) for m in modelos}
        en_gpu = any("Dml" in p for s in self.sesiones.values() for p in s.get_providers())
        self.hilos, self.turno = hilos, threading.Lock() if en_gpu else nullcontext()

    def escuchar(self, m, x):
        _, ent, sale = LIVIANAS[m]
        with self.turno:
            r = [self.sesiones[m].run(list(sale.values()), {ent: x[i:i + 1]}) for i in range(len(x))]
        return {k: np.concatenate([q[j] for q in r]) for j, k in enumerate(sale)}

    def oir(self, x):
        with ThreadPoolExecutor(self.hilos) as ex:
            tareas = {m: [ex.submit(self.escuchar, m, x[i:i + 1]) for i in range(len(x))] for m in self.sesiones}
            r = {m: [t.result() for t in ts] for m, ts in tareas.items()}
        return {m: {k: np.concatenate([q[k] for q in rs]) for k in rs[0]} for m, rs in r.items()}

    def para_decidir(self, x):
        """Lo que pide decidir.oir_ventanas: el vector de cada red y lo que dicen los bloques de atencion."""
        r = self.oir(x)
        return {m: q["vector"] for m, q in r.items()} | {"atencion": r["birdnet"]["atencion"]}
