"""Saca de Perch 2 (Apache 2.0) solo la parte que convierte 5 segundos de audio en su vector de 1.536 numeros.

La cabeza original pesa 360 MB y aqui no hace falta: encima va la nuestra. Lo que queda pesa unos 25 MB y cabe
en el navegador. Deja modelos_base/perch/vector_fp16.onnx y comprueba que da lo mismo que el original.

Uso: python mundo/armar_perch.py
"""
import numpy as np
import onnx
import onnxruntime as ort

from comun import BASE, RAIZ, abrir_audio, ventanas
from liviano import a_fp16, a_int8, peso_mb

ORIGEN = BASE / "perch" / "perch_v2_no_dft.onnx"


def recortar(m, salida):
    """Deja solo los nodos y pesos que hacen falta para esa salida."""
    de = {o: n for n in m.graph.node for o in n.output}
    pila, vistos, nodos = [salida], set(), set()
    while pila:
        x = pila.pop()
        if x in vistos:
            continue
        vistos.add(x)
        if x in de:
            nodos.add(id(de[x]))
            pila += [i for i in de[x].input if i]
    quedan = [n for n in m.graph.node if id(n) in nodos]
    pesos = [i for i in m.graph.initializer if i.name in vistos]
    sal = [o for o in m.graph.output if o.name == salida]
    nuevo = onnx.helper.make_model(onnx.helper.make_graph(quedan, "perch_vector", list(m.graph.input), sal, pesos),
                                   opset_imports=m.opset_import, ir_version=m.ir_version)
    return nuevo


def main():
    corto = recortar(onnx.load(ORIGEN), "embedding")
    onnx.save(corto, BASE / "perch" / "vector_fp32.onnx")
    a = onnx.load(BASE / "perch" / "vector_fp32.onnx")
    print(f"solo el vector: {peso_mb(a):.0f} MB en 32 bits")
    onnx.save(a_fp16(a), BASE / "perch" / "vector_fp16.onnx")
    b = a_int8(onnx.load(BASE / "perch" / "vector_fp32.onnx"))
    onnx.save(a_fp16(b), BASE / "perch" / "vector_int8.onnx")
    x = np.concatenate([ventanas(abrir_audio(p), 2)[0] for p in sorted((RAIZ / "data" / "para_probar").iterdir())[:6]])
    ref = None
    for n in ("vector_fp32", "vector_fp16", "vector_int8"):
        r = BASE / "perch" / f"{n}.onnx"
        s = ort.InferenceSession(str(r), providers=["CPUExecutionProvider"])
        v = np.concatenate([s.run(["embedding"], {s.get_inputs()[0].name: x[i:i + 1]})[0] for i in range(len(x))])
        ref = v if ref is None else ref
        cos = (v * ref).sum(1) / np.linalg.norm(v, axis=1) / np.linalg.norm(ref, axis=1)
        print(f"{r.name}: {r.stat().st_size / 1e6:.0f} MB, coseno minimo con el original {cos.min():.6f}")


if __name__ == "__main__":
    main()
