"""Los modelos achicados contestan casi lo mismo."""
import numpy as np
import pytest

onnx, ort = pytest.importorskip("onnx"), pytest.importorskip("onnxruntime")
from onnx import TensorProto, helper, numpy_helper

from liviano import a_fp16, a_int4, a_int8


def modelo(azar):
    """Una capa de "red" y encima una "cabeza" con una matriz por especie."""
    pesos = {"red.w": azar.normal(0, 0.1, (300, 256)), "cabeza.w": azar.normal(0, 1, (120, 256)) * azar.uniform(0.01, 5, (120, 1)), "cabeza.b": azar.normal(0, 1, 120)}
    nodos = [helper.make_node("Gemm", ["x", "red.w"], ["medio"]), helper.make_node("Gemm", ["medio", "cabeza.w", "cabeza.b"], ["y"], transB=1)]
    g = helper.make_graph(nodos, "g", [helper.make_tensor_value_info("x", TensorProto.FLOAT, ["n", 300])], [helper.make_tensor_value_info("y", TensorProto.FLOAT, ["n", 120])],
                          [numpy_helper.from_array(v.astype(np.float32), k) for k, v in pesos.items()])
    return helper.make_model(g, opset_imports=[helper.make_opsetid("", 17)], ir_version=8)


def test_la_cabeza_en_4_bits_y_la_red_en_8():
    azar = np.random.default_rng(0)
    m, x = modelo(azar), azar.normal(0, 1, (40, 300)).astype(np.float32)
    corre = lambda m: ort.InferenceSession(m.SerializeToString(), providers=["CPUExecutionProvider"]).run(None, {"x": x})[0]
    antes, bytes_ = corre(m), len(m.SerializeToString())
    chico = a_fp16(a_int8(a_int4(m, ("cabeza.",))))
    onnx.checker.check_model(chico)
    tipos = {i.name: i.data_type for i in chico.graph.initializer}
    assert tipos["cabeza.w__en4"] == TensorProto.INT4 and tipos["red.w__en8"] == TensorProto.INT8 and "cabeza.b" in tipos
    dice = corre(chico)
    assert len(chico.SerializeToString()) < 0.26 * bytes_
    assert np.abs(dice - antes).mean() < 0.12 * antes.std() and np.corrcoef(dice.ravel(), antes.ravel())[0, 1] > 0.99
