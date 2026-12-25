"""Pasa a ONNX la red que mira las fotos: Bio-DINO destilado M/14 (Apache 2.0), 38,3 M de parametros.

  python mundo/exportar_ojo.py

El vector junta el resumen de la red con el promedio de todos los pedazos de la foto: da mas detalle que el resumen
solo. Tambien entrega los pedazos por separado: con ellos se ubica el ave para recortar.
Deja en modelos_base/biodino/<red>/ visual_mapa_fp16.onnx (para la tarjeta grafica), visual_mapa_fp32.onnx y
visual_lotes_fp16.onnx, la misma red escrita para mirar varias fotos a la vez en la tarjeta (lotes()).
"""
import json

import birder
import numpy as np
import onnx
import onnxruntime as ort
import torch
from onnx import TensorProto, helper, numpy_helper

from ojo import LADO, LOTE, RED, G


class Vista(torch.nn.Module):
    def __init__(self, red):
        super().__init__()
        self.red, self.especiales = red, red.num_special_tokens

    def forward(self, x):
        f = self.red.forward_features(x)
        p = f[:, self.especiales:]
        return torch.cat([self.red.embedding_from_features(f), p.mean(1)], 1), p


def lotes(red, tipo=np.float16, lote=LOTE):
    """La misma cuenta en menos pasos. Girar q y k segun el lugar de cada pedazo cambia columnas de sitio: eso se deja hecho en los pesos.
    Y la atencion va en una sola operacion, con las fotos del lote como si fueran mas cabezas de una sola foto (cada cabeza hace su
    cuenta aparte, asi que da lo mismo): con un lote de verdad, el controlador de la Radeon contesta mal. Por eso el orden es primero el
    pedazo y despues la foto: asi no hay que darle vuelta a nada en cada bloque."""
    sd, rope = {k: v.float().numpy() for k, v in red.state_dict().items()}, red._get_rope_embed(LADO, LADO).float().numpy()
    capa, nodos, pesos = red.encoder.block[0].attn, [], []
    D, H, c, N = red.embedding_size, capa.num_heads, capa.head_dim, G * G + 1

    def peso(n, x):
        x = np.asarray(x)
        pesos.append(numpy_helper.from_array(np.ascontiguousarray(x, tipo if x.dtype.kind == "f" else np.int64), n))
        return n

    def op(que, entra, sale, **a):
        nodos.append(helper.make_node(que, entra, sale if isinstance(sale, list) else [sale], **a))
        return sale
    donde = np.concatenate([np.r_[h * c + c // 2:h * c + c, h * c:h * c + c // 2] for h in range(H)])
    signo = np.tile(np.r_[-np.ones(c // 2), np.ones(c // 2)], H)[:, None]
    for n, r, x in (("sen", rope[:, :c], 0.0), ("cos", rope[:, c:], 1.0)):              # el resumen de la foto no tiene lugar: no gira
        peso(n, np.concatenate([np.full((1, D), x), np.tile(r, H)])[:, None])
    for n, x in (("fichas", [N * lote, D]), ("juntas", [1, N, lote * D]), ("aparte", [N, lote, D]), ("girar", [N, lote, 5 * D]), ("cinco", [D] * 5)):
        peso(n, x)
    op("Conv", ["foto", peso("conv.w", sd["conv_proj.weight"]), peso("conv.b", sd["conv_proj.bias"])], "c0", strides=[LADO // G] * 2)
    op("Reshape", ["c0", peso("cuadros", [lote, D, G * G])], "c1")
    op("Transpose", ["c1"], "c2", perm=[2, 0, 1])
    op("Add", ["c2", peso("posicion", sd["pos_embedding"].transpose(1, 0, 2))], "c3")
    op("Concat", [peso("resumen0", np.tile(sd["class_token"], (1, lote, 1))), "c3"], "c4", axis=0)
    x = op("Reshape", ["c4", "fichas"], "entrada")
    recta = lambda entra, w, b, sale: op("Gemm", [entra, peso(sale + ".w", w), peso(sale + ".b", b)], sale, transB=1)
    norma = lambda entra, k, sale: op("LayerNormalization", [entra, peso(sale + ".w", sd[k + ".weight"]), peso(sale + ".b", sd[k + ".bias"])], sale, axis=-1, epsilon=red.norm.eps)
    for i in range(len(red.encoder.block)):
        k, n = f"encoder.block.{i}.", f"b{i}."
        w, b = np.split(sd[k + "attn.qkv.weight"], 3), np.split(sd[k + "attn.qkv.bias"][:, None], 3)
        w, b = (np.concatenate([*y, *(q[donde] * signo for q in y[:2])]) for y in (w, b))
        recta(norma(x, k + "norm1", n + "n1"), w, b[:, 0], n + "qkv")
        op("Reshape", [n + "qkv", "girar"], n + "qkv3")
        op("Split", [n + "qkv3", "cinco"], [n + a for a in ("q", "k", "v", "q_girada", "k_girada")], axis=2)
        for a in "qk":
            op("Add", [op("Mul", [n + a, "cos"], n + a + "1"), op("Mul", [n + a + "_girada", "sen"], n + a + "2")], n + a + "r")
        for a in ("qr", "kr", "v"):
            op("Reshape", [n + a, "juntas"], n + a + "j")
        op("MultiHeadAttention", [n + "qrj", n + "krj", n + "vj"], n + "at", domain="com.microsoft", num_heads=H * lote)
        g = [sd[k + f"layer_scale_{j}.gamma"][:, None] for j in (1, 2)]
        recta(op("Reshape", [n + "at", "fichas"], n + "at2"), sd[k + "attn.proj.weight"] * g[0], sd[k + "attn.proj.bias"] * g[0][:, 0], n + "sale")
        recta(norma(op("Add", [x, n + "sale"], n + "x1"), k + "norm2", n + "n2"), sd[k + "mlp.0.weight"], sd[k + "mlp.0.bias"], n + "m1")
        recta(op("Gelu", [n + "m1"], n + "gelu", domain="com.microsoft"), sd[k + "mlp.3.weight"] * g[1], sd[k + "mlp.3.bias"] * g[1][:, 0], n + "m2")
        x = op("Add", [n + "x1", n + "m2"], n + "x2")
    op("Transpose", [op("Reshape", [norma(x, "norm", "norma"), "aparte"], "todo1")], "todo", perm=[1, 0, 2])
    op("Split", ["todo", peso("una", [1, G * G])], ["resumen", "pedazos"], axis=1)
    op("Concat", ["resumen", op("ReduceMean", ["pedazos"], "medio", axes=[1])], "v0", axis=2)
    op("Reshape", ["v0", peso("largo", [lote, 2 * D])], "vector")
    info = lambda n, forma: helper.make_tensor_value_info(n, TensorProto.FLOAT16 if tipo == np.float16 else TensorProto.FLOAT, forma)
    m = helper.make_model(helper.make_graph(nodos, "ojo", [info("foto", [lote, 3, LADO, LADO])], [info("vector", [lote, 2 * D]), info("pedazos", [lote, G * G, D])], pesos),
                          opset_imports=[helper.make_opsetid("", 17), helper.make_opsetid("com.microsoft", 1)], ir_version=8)
    onnx.checker.check_model(m)
    return m


def main():
    cfg = json.loads((RED / f"{RED.name}.json").read_text(encoding="utf-8"))
    red, _ = birder.load_model_with_cfg(cfg, RED / f"{RED.name}.pt")
    red.eval()
    x, salidas = torch.randn(2, 3, LADO, LADO), ["vector", "pedazos"]
    with torch.no_grad():
        onnx.save(lotes(red), RED / "visual_lotes_fp16.onnx")
        y = Vista(red)(x)[0]
        s = ort.InferenceSession(lotes(red, np.float32, 2).SerializeToString(), providers=["CPUExecutionProvider"]).run(["vector"], {"foto": x.numpy()})[0]
        print(f"de a varias fotos: diferencia maxima con el original {np.abs(s - y.numpy()).max():.1e}")
        assert torch.allclose(y[:, :red.embedding_size], red.embedding(x), atol=1e-5)
        for tipo in ("fp32", "fp16"):
            red, e = (red.half(), x.half()) if tipo == "fp16" else (red, x)
            ruta = RED / f"visual_mapa_{tipo}.onnx"
            torch.onnx.export(Vista(red).eval(), (e,), str(ruta), input_names=["foto"], output_names=salidas, opset_version=17,
                              dynamic_axes={k: {0: "lote"} for k in ("foto", *salidas)}, dynamo=False)
            if tipo == "fp32":
                s = ort.InferenceSession(str(ruta), providers=["CPUExecutionProvider"]).run(["vector"], {"foto": e.numpy()})[0]
                print(f"vector de {s.shape[1]}, diferencia maxima con el original {np.abs(s - y.numpy()).max():.1e}")
            print(f"  {ruta.name}: {ruta.stat().st_size / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
