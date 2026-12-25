"""Achica modelos ONNX para el navegador sin cambiar su cuenta: solo cambia como se guardan los pesos.

  a_fp16   cada peso en 16 bits (la mitad). Al abrir, el navegador lo devuelve a 32 bits.
  a_int8   las matrices grandes en 8 bits (la cuarta parte), con una escala por fila.
La cuenta se hace en 32 bits, que es lo mas rapido en WebAssembly.
"""
import numpy as np
import onnx
from onnx import TensorProto, helper, numpy_helper


def _poner(g, nodos):
    """Los nodos nuevos van al comienzo: todo lo demas depende de ellos."""
    viejos = list(g.node)
    del g.node[:]
    g.node.extend(nodos + viejos)


def a_fp16(m, desde=512):
    nodos = []
    for i, ini in enumerate(list(m.graph.initializer)):
        if ini.data_type != TensorProto.FLOAT or np.prod(ini.dims or [1]) < desde:
            continue
        v = numpy_helper.to_array(ini)
        if np.abs(v).max() > 6e4:
            continue
        n = ini.name                       # se guarda antes: al reemplazar el peso tambien cambia su nombre
        m.graph.initializer[i].CopyFrom(numpy_helper.from_array(v.astype(np.float16), n + "__en16"))
        nodos.append(helper.make_node("Cast", [n + "__en16"], [n], to=TensorProto.FLOAT))
    _poner(m.graph, nodos)
    return m


def a_int8(m, desde=20000):
    """Matrices de 2 dimensiones y nucleos de convolucion. La escala es por fila de la dimension mas util."""
    nodos, nuevos = [], []
    eje_de = {}
    for n in m.graph.node:
        for k, e in enumerate(n.input):
            if n.op_type == "Conv" and k == 1:
                eje_de[e] = 0
            elif n.op_type == "MatMul" and k == 1:
                eje_de[e] = 1
            elif n.op_type == "Gemm" and k == 1:
                eje_de[e] = 0 if any(a.name == "transB" and a.i for a in n.attribute) else 1
    for i, ini in enumerate(list(m.graph.initializer)):
        if ini.data_type != TensorProto.FLOAT or np.prod(ini.dims or [1]) < desde or ini.name not in eje_de:
            continue
        v = numpy_helper.to_array(ini)
        n = ini.name
        otros = tuple(k for k in range(v.ndim) if k != eje_de[n])
        esc = np.maximum(np.abs(v).max(otros, keepdims=True), 1e-9) / 127
        m.graph.initializer[i].CopyFrom(numpy_helper.from_array(np.clip(np.round(v / esc), -127, 127).astype(np.int8), n + "__en8"))
        nuevos.append(numpy_helper.from_array(esc.astype(np.float32), n + "__escala"))
        nodos += [helper.make_node("Cast", [n + "__en8"], [n + "__crudo"], to=TensorProto.FLOAT),
                  helper.make_node("Mul", [n + "__crudo", n + "__escala"], [n])]
    m.graph.initializer.extend(nuevos)
    _poner(m.graph, nodos)
    return m


def peso_mb(m):
    return len(m.SerializeToString()) / 1e6
