"""Arma el ojo que corre en el navegador: la red, nuestra cabeza y el mapa de donde esta el ave.

Entrada `foto` [n, 3, 252, 252]. Salidas:
  logits  [n, especies + 1]: el puntaje de cada especie y, de ultimo, que tanto parece que haya un ave
  mapa    [n, 18, 18]: probabilidad de que haya un ave en cada pedazo; la pagina lo usa para recortar sola

La pagina hace lo mismo que decidir.puntaje_foto: mira la foto entera, recorta el ave si sale pequena (la cuenta de
ojo.caja_del_ave), mira el recorte y suma los dos puntajes; el del recorte pesa `peso_recorte`.

Deja en web/publico/mundo/: ojo.onnx en partes de menos de 25 MB y ojo.json.
Uso: python mundo/armar_ojo.py [--salida carpeta]
"""
import argparse
import json
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
from onnx import TensorProto, helper, numpy_helper

from armar_navegador import TROZOS, WEB, partir
from comun import CALCULOS, aves
from decidir import CABEZAS_FOTO, RECORTE, cabeza_foto, huella, que_tan_comun
from fotos import leer_lista, ruta_foto
from liviano import a_fp16, a_int8
from ojo import LADO, RED, G, a_entrada, abrir, encuadrar


def armar():
    m = onnx.load(RED / "visual_mapa_fp32.onnx")
    c, r = cabeza_foto(), np.load(CALCULOS / "recorte.npz")
    t = lambda n, x, tipo=np.float32: numpy_helper.from_array(np.ascontiguousarray(x, tipo), n)
    n = helper.make_node
    g = m.graph
    g.initializer.extend([
        *[t(f"cabeza.{k}.{i}", x) for k in ("w", "b") for i, x in enumerate(np.array_split(c[k], TROZOS))],
        t("ave.w", c["w_ave"][None]), t("ave.sesgo", c["b_ave"].reshape(1)), *[t(f"cabeza.{k}", c[k]) for k in ("baja", "baja_b", "sube")],
        t("mapa.w", r["w"][:, None]), t("mapa.sesgo", r["b"].reshape(1)), t("dos", [2 ** 0.5]),
        t("mitades", [c["w"].shape[1] // 2] * 2, np.int64), t("cuadro", [-1, G, G], np.int64)])
    g.node.extend([
        n("Split", ["vector", "mitades"], ["v1", "v2"], axis=1),
        n("LpNormalization", ["v1"], ["u1"], axis=1, p=2), n("LpNormalization", ["v2"], ["u2"], axis=1, p=2),
        n("Concat", ["u1", "u2"], ["u"], axis=1), n("Div", ["u", "dos"], ["q"]),
        n("Gemm", ["q", "cabeza.baja", "cabeza.baja_b"], ["medio"], transB=1), n("Sigmoid", ["medio"], ["puerta"]), n("Mul", ["medio", "puerta"], ["silu"]),
        n("Gemm", ["silu", "cabeza.sube", "q"], ["movido"], transB=1),
        *[n("Gemm", ["movido", f"cabeza.w.{i}", f"cabeza.b.{i}"], [f"especies.{i}"], transB=1) for i in range(TROZOS)],
        n("Gemm", ["q", "ave.w", "ave.sesgo"], ["ave"], transB=1),
        n("Concat", [*(f"especies.{i}" for i in range(TROZOS)), "ave"], ["logits"], axis=1),
        n("MatMul", ["pedazos", "mapa.w"], ["crudo"]), n("Add", ["crudo", "mapa.sesgo"], ["suma"]),
        n("Sigmoid", ["suma"], ["prob"]), n("Reshape", ["prob", "cuadro"], ["mapa"])])
    del g.output[:]
    g.output.extend([helper.make_tensor_value_info("logits", TensorProto.FLOAT, ["n", len(c["b"]) + 1]),
                     helper.make_tensor_value_info("mapa", TensorProto.FLOAT, ["n", G, G])])
    onnx.checker.check_model(m)
    return m, c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", type=Path, default=WEB)
    args = ap.parse_args()
    m, c = armar()
    ruta, entero = args.salida / "ojo.onnx", args.salida / "ojo_32.onnx"
    onnx.save(m, entero)
    onnx.save(a_fp16(a_int8(m)), ruta)
    x = a_entrada([encuadrar(abrir(ruta_foto(f))) for f in leer_lista(parte="ajuste")[:24]])
    corre = lambda r: [np.concatenate(t) for t in zip(*[ort.InferenceSession(str(r), providers=["CPUExecutionProvider"]).run(None, {"foto": x[i:i + 8]}) for i in range(0, len(x), 8)])]
    (l32, m32), (l8, m8) = corre(entero), corre(ruta)
    print(f"8 bits contra 32 bits en {len(x)} fotos: misma primera respuesta en {(l32[:, :-1].argmax(1) == l8[:, :-1].argmax(1)).mean():.0%}, "
          f"diferencia maxima del mapa {np.abs(m32 - m8).max():.3f}")
    entero.unlink()
    total, partes = partir(ruta)
    ruta.unlink()
    (args.salida / "ojo.json").write_text(json.dumps({
        "cabeza": huella(CABEZAS_FOTO["mediano"]), "partes": partes, "bytes": total, "entrada": "foto", "lado": LADO, "media": [0.5] * 3, "desv": [0.5] * 3, "rejilla": G,
        "peso_recorte": round(RECORTE, 6), "especies": [int(e) for e in c["especies"]],
        "comun": [round(float(v), 2) for v in que_tan_comun()[c["especies"]]],               # para cuando no se sabe el lugar
        # puede decirlas por lo que sugiere su nombre, pero la pagina no promete reconocerlas
        "sin_fotos": [int(e) for e in c["especies"][c["fotos"] == 0]]}, separators=(",", ":")), encoding="utf-8")
    lista = aves()
    print(f"ojo.onnx: {total / 1e6:.0f} MB en {len(partes)} partes, {sum(lista[e]['extinta'] == '0' for e in c['especies'][c['fotos'] > 0])} aves vivas con fotos")


if __name__ == "__main__":
    main()
