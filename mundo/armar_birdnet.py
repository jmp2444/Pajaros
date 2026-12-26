"""Arma un BirdNET con TODAS las aves que conoce, en una version que corre en cualquier GPU.

BirdNET 3.0.1 se publico con 11.725 clases (9.788 aves). Su modelo fuente trae 16.852 (10.952 aves), pero
usa operaciones que la GPU integrada no soporta. Las dos versiones comparten la misma red: solo cambian las
tres cabezas del final. Aqui se toma el grafo rapido y se le ponen las cabezas completas.

La salida "logits" va antes de la sigmoide. Se quedan las aves y tambien el resto de clases (ranas, insectos,
mamiferos y ruidos), que sirven para decir "eso no es un ave".

Deja modelos_base/birdnet/birdnet_mundo.onnx. Comprueba contra el modelo fuente con audios reales.
Uso: python mundo/armar_birdnet.py
"""
import sys
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
from onnx import TensorProto, helper, numpy_helper

RAIZ = Path(__file__).resolve().parent.parent
BASE = RAIZ / "modelos_base"
RAPIDO = BASE / "birdnet" / "birdnet.onnx"
FUENTE = BASE / "zenodo" / "x_source_checkpoint" / "BiophonyNET_26.10.1.onnx"
SALIDA = BASE / "birdnet" / "birdnet_mundo.onnx"
CABEZAS = [f"{c}.{p}" for c in ("head", "att_block.att", "att_block.cla", "att_block2.att", "att_block2.cla")
           for p in ("weight", "bias")]


def armar():
    rapido, fuente = onnx.load(RAPIDO), onnx.load(FUENTE)
    de = {i.name: i for i in fuente.graph.initializer}
    viejo = next(i for i in rapido.graph.initializer if i.name == "head.weight").dims[0]
    nuevo = de["head.weight"].dims[0]
    for i, ini in enumerate(rapido.graph.initializer):
        if ini.name in CABEZAS:
            rapido.graph.initializer[i].CopyFrom(de[ini.name])
        elif ini.data_type == TensorProto.INT64 and np.prod(ini.dims or [1]) <= 8:
            v = numpy_helper.to_array(ini)             # tamanos fijos que dependen del numero de clases
            if (v == viejo).any():
                rapido.graph.initializer[i].CopyFrom(numpy_helper.from_array(np.where(v == viejo, nuevo, v), ini.name))
    ultimo = rapido.graph.node[-1]
    assert ultimo.op_type == "Sigmoid" and ultimo.output[0] == "predictions"
    ultimo.op_type = "Identity"
    ultimo.output[0] = "logits"
    # cualquier forma anotada con el numero viejo de clases sobra: ONNX Runtime la vuelve a deducir
    del rapido.graph.value_info[:]
    emb = next(o for o in rapido.graph.output if o.name == "embeddings")
    emb_nueva = helper.make_tensor_value_info("embeddings", TensorProto.FLOAT, ["batch", emb.type.tensor_type.shape.dim[1].dim_value])
    del rapido.graph.output[:]
    rapido.graph.output.extend([helper.make_tensor_value_info("logits", TensorProto.FLOAT, ["batch", nuevo]), emb_nueva])
    onnx.checker.check_model(rapido)
    onnx.save(rapido, SALIDA)
    print(f"{SALIDA.name}: {viejo} -> {nuevo} clases, {SALIDA.stat().st_size / 1e6:.0f} MB")


def comprobar():
    sys.path.insert(0, str(RAIZ / "src"))
    from audio import cargar, cortar
    x = np.concatenate([cortar(cargar(a), 2) for a in sorted((RAIZ / "data" / "para_probar").iterdir())[:4]])
    a = ort.InferenceSession(str(SALIDA), providers=["CPUExecutionProvider"])
    b = ort.InferenceSession(str(FUENTE), providers=["CPUExecutionProvider"])
    la, ea = a.run(["logits", "embeddings"], {a.get_inputs()[0].name: x})
    pb, eb = b.run(["predictions", "embeddings"], {b.get_inputs()[0].name: x})
    pa = 1 / (1 + np.exp(-la))
    print(f"{len(x)} trozos reales: diferencia maxima en probabilidad {np.abs(pa - pb).max():.1e}, "
          f"en vectores {np.abs(ea - eb).max():.1e}, misma primera opcion en {(pa.argmax(1) == pb.argmax(1)).mean():.0%}")
    assert np.abs(pa - pb).max() < 1e-3


if __name__ == "__main__":
    armar()
    comprobar()
