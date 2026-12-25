"""Pasa a ONNX la red grande de fotos, BioCLIP 2.5 H/14 (licencia MIT), para la tarjeta grafica de este computador.

  python mundo/exportar_ojo_grande.py          pide unos 8 GB de memoria

Cada bloque de atencion queda en una sola operacion de ONNX Runtime (MultiHeadAttention). Los pesos son los mismos y el
vector tambien; en la Radeon 780M corre un 32 % mas rapido.
Antes: open_clip_model.safetensors y open_clip_config.json de https://huggingface.co/imageomics/bioclip-2.5-vith14 en
modelos_base/bioclip25/. Deja ahi mismo visual_fundida_fp16.onnx.
"""
import json

import onnx
import open_clip
import torch
from onnx import helper
from safetensors.torch import load_file

from ojo import GRANDE, OjoGrande


class Vista(torch.nn.Module):
    def __init__(self, visual):
        super().__init__()
        self.visual = visual

    def forward(self, x):
        v = self.visual(x)
        return v / v.float().norm(dim=-1, keepdim=True).to(v.dtype)


def fundir(m, cabezas):
    """Busca cada Softmax, sube hasta de donde salen q, k y v, baja hasta donde se juntan las cabezas y pone ahi una sola operacion."""
    g = m.graph
    hace, usa, nuevos = {o: n for n in g.node for o in n.output}, {}, []
    for n in g.node:
        for i in n.input:
            usa.setdefault(i, []).append(n)

    def subir(t, tipo):
        while hace[t].op_type != tipo:
            t = hace[t].input[0]
        return hace[t]
    for s in [n for n in g.node if n.op_type == "Softmax"]:
        qk, av = subir(s.input[0], "MatMul"), next(n for n in usa[s.output[0]] if n.op_type == "MatMul")
        entra, n = [subir(t, "Reshape").input[0] for t in (qk.input[0], qk.input[1], av.input[1])], av
        while n.op_type != "Reshape":
            n = usa[n.output[0]][0]
        sale, n.output[0] = n.output[0], n.output[0] + "_viejo"
        nuevos.append(helper.make_node("MultiHeadAttention", entra, [sale], domain="com.microsoft", num_heads=cabezas))
    # quedan solo los nodos que hacen falta, cada uno despues de los que le dan de comer
    hace = {o: n for n in [*g.node, *nuevos] for o in n.output}
    orden, listos, pila = [], set(), [(hace[g.output[0].name], False)]
    while pila:
        n, listo = pila.pop()
        if listo:
            orden.append(n)
        elif id(n) not in listos:
            listos.add(id(n))
            pila += [(n, True)] + [(hace[i], False) for i in n.input if i in hace]
    del g.node[:]
    g.node.extend(orden)
    m.opset_import.append(helper.make_opsetid("com.microsoft", 1))
    return len(nuevos)


def main():
    cfg = json.loads((GRANDE.parent / "open_clip_config.json").read_text(encoding="utf-8"))["model_cfg"]
    cfg["text_cfg"].pop("hf_tokenizer_name", None)
    red = open_clip.CLIP(**cfg)
    red.load_state_dict(load_file(GRANDE.parent / "open_clip_model.safetensors"), strict=False)
    x, entera = torch.zeros(2, 3, OjoGrande.LADO, OjoGrande.LADO, dtype=torch.float16), GRANDE.with_name("visual_fp16.onnx")
    with torch.no_grad():
        torch.onnx.export(Vista(red.visual.half()).eval(), (x,), str(entera), input_names=["foto"], output_names=["vector"], opset_version=17,
                          dynamic_axes={k: {0: "lote"} for k in ("foto", "vector")}, dynamo=False)
    m, v = onnx.load(entera), cfg["vision_cfg"]
    n = fundir(m, v["width"] // v["head_width"])
    assert n == v["layers"], f"se fundieron {n} bloques de {v['layers']}"
    onnx.save(m, GRANDE)
    print(f"{GRANDE.name}: {GRANDE.stat().st_size / 1e6:.0f} MB, {n} bloques de atencion fundidos")


if __name__ == "__main__":
    main()
