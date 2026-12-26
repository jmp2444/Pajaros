"""Achica modelos ONNX para el navegador sin cambiar su cuenta: solo cambia como se guardan los pesos.

  a_fp16   cada peso en 16 bits (la mitad). Al abrir, el navegador lo devuelve a 32 bits.
  a_int8   las matrices grandes en 8 bits (la cuarta parte), con una escala por fila.
  a_int4   las que uno diga, en 4 bits (la octava parte). Sirve para matrices de miles de columnas parecidas: lo que falla cada
           numero se compensa al sumar. Si unas columnas pesan mucho mas que otras, pierde: hay que medirlo cada vez.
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


TOPE = 7                    # 4 bits con signo: de -7 a 7


def en_cuatro_bits(w):
    """(enteros de -7 a 7, escala de cada fila): de las escalas que se prueban, la que menos se aparta de la fila."""
    pico, mejor = np.abs(w).max(1, keepdims=True).clip(1e-9), np.full(len(w), np.inf)
    sale, escala = np.zeros(w.shape, np.int8), np.ones(len(w), np.float32)
    for f in np.linspace(0.3, 1.0, 15):
        e = pico * f / TOPE
        q = np.clip(np.round(w / e), -TOPE, TOPE)
        error = ((q * e - w) ** 2).sum(1)
        k = error < mejor
        sale[k], escala[k], mejor[k] = q[k], e[k, 0], error[k]
    return sale, escala


def abrir_4_bits(nombre, q, escala, forma=None):
    """(el nodo que la abre al correr, sus dos pesos) de una matriz en 4 bits: dos numeros en cada byte, primero el de abajo."""
    junto = (q & 15).astype(np.uint8).reshape(-1)
    pesos = [helper.make_tensor(nombre + "__en4", TensorProto.INT4, forma or q.shape, (junto[::2] | junto[1::2] << 4).tobytes(), raw=True),
             numpy_helper.from_array(escala.astype(np.float32), nombre + "__escala")]
    return helper.make_node("DequantizeLinear", [p.name for p in pesos], [nombre], domain="com.microsoft", axis=0), pesos


def a_int4(m, cuales):
    """cuales: con que empieza el nombre de las matrices que van en 4 bits. Son las de un Gemm con transB: una fila por salida."""
    nodos, quedan, nuevos = [], [], []
    for ini in m.graph.initializer:
        if len(ini.dims) == 2 and ini.name.startswith(cuales):
            nodo, pesos = abrir_4_bits(ini.name, *en_cuatro_bits(numpy_helper.to_array(ini)))
            nodos.append(nodo)
            nuevos += pesos
        else:
            quedan.append(ini)
    del m.graph.initializer[:]
    m.graph.initializer.extend(quedan + nuevos)
    _poner(m.graph, nodos)
    con_4_bits(m)
    return m


def con_4_bits(m):
    """Lo que un modelo con matrices de 4 bits tiene que declarar."""
    if not any(o.domain == "com.microsoft" for o in m.opset_import):
        m.opset_import.append(helper.make_opsetid("com.microsoft", 1))
    m.ir_version = max(m.ir_version, 10)
    return m


def peso_mb(m):
    return len(m.SerializeToString()) / 1e6
