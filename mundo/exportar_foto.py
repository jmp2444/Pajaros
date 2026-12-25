"""Convierte BioCLIP 2.5 (o BioCLIP 2) a ONNX para la GPU integrada y saca los vectores de texto de cada ave.

  python mundo/exportar_foto.py --modelo bioclip25            red de imagen -> modelos_base/bioclip25/visual_fp16.onnx
  python mundo/exportar_foto.py --modelo bioclip25 --textos   nombres -> modelos_base/bioclip25/textos.npy

La red de imagen queda en fp16, con lote variable, y entrega el vector ya normalizado.
Los textos usan la escala taxonomica completa (orden, familia, genero, especie) y el nombre en ingles,
que es como se entreno BioCLIP. Hay dos vectores por especie de mundo/datos/especies_mundo.csv.
"""
import argparse
import csv
import json
import time
from pathlib import Path

import numpy as np
import open_clip
import torch
from safetensors.torch import load_file

RAIZ = Path(__file__).resolve().parent.parent
BASE = RAIZ / "modelos_base"


def abrir(modelo, solo_texto=False):
    cfg = json.loads((BASE / modelo / "open_clip_config.json").read_text(encoding="utf-8"))["model_cfg"]
    cfg["text_cfg"].pop("hf_tokenizer_name", None)
    if not solo_texto:
        red = open_clip.CLIP(**cfg)
        red.load_state_dict(load_file(BASE / modelo / "open_clip_model.safetensors"))
        return red.eval()
    # solo la torre de texto, leida directo del disco: la red completa pide 4 GB de memoria
    cfg["vision_cfg"] |= {"layers": 1}
    with torch.device("meta"):
        red = open_clip.CLIP(**cfg)
    red.visual = None
    pesos = {k: v for k, v in load_file(BASE / modelo / "open_clip_model.safetensors").items() if not k.startswith("visual.")}
    red.load_state_dict(pesos, assign=True)
    n = red.context_length
    red.attn_mask = torch.full((n, n), float("-inf")).triu_(1)
    return red.eval()


class Vista(torch.nn.Module):
    def __init__(self, visual):
        super().__init__()
        self.visual = visual

    def forward(self, x):
        v = self.visual(x)
        return v / v.float().norm(dim=-1, keepdim=True).to(v.dtype)


def exportar_vista(red, modelo):
    destino = BASE / modelo / "visual_fp16.onnx"
    vista = Vista(red.visual).half().eval()
    x = torch.zeros(2, 3, 224, 224, dtype=torch.float16)
    t = time.time()
    with torch.no_grad():
        torch.onnx.export(vista, (x,), str(destino), input_names=["foto"], output_names=["vector"],
                          dynamic_axes={"foto": {0: "lote"}, "vector": {0: "lote"}}, opset_version=17, dynamo=False)
    peso = sum(f.stat().st_size for f in destino.parent.glob("visual_fp16*"))
    print(f"{destino.name}: {peso / 1e6:.0f} MB en {time.time() - t:.0f} s")


def codificar(red, t):
    """Como encode_text, pero sin gastar cuenta en el relleno: la mascara es causal y nada despues del final influye."""
    largo = int(t.argmax(1).max()) + 1
    t = t[:, :largo]
    x = red.token_embedding(t) + red.positional_embedding[:largo]
    x = red.ln_final(red.transformer(x, attn_mask=red.attn_mask[:largo, :largo]))
    v = (x[torch.arange(len(t)), t.argmax(1)] @ red.text_projection).float()
    return (v / v.norm(dim=-1, keepdim=True)).numpy()


def exportar_textos(red, modelo):
    """Dos frases por ave: con la escala completa y el nombre comun, y solo con el nombre comun."""
    with open(RAIZ / "mundo" / "datos" / "especies_mundo.csv", encoding="utf-8") as f:
        aves = list(csv.DictReader(f))
    tok = open_clip.get_tokenizer("ViT-L-14")
    frases = [[f"a photo of Animalia Chordata Aves {a['orden']} {a['familia']} {' '.join(a['nombre_cientifico'].split()[:2])} "
               f"with common name {a['nombre_en']}." for a in aves],
              [f"a photo of {a['nombre_en']}." for a in aves]]
    with torch.inference_mode(), torch.autocast("cpu", dtype=torch.bfloat16):
        t = tok(frases[0][:4])                         # el atajo da lo mismo que la funcion original
        v = red.encode_text(t).float()
        assert np.abs((v / v.norm(dim=-1, keepdim=True)).numpy() - codificar(red, t)).max() < 5e-3
        sale = []
        for k, f in enumerate(frases, 1):
            t, inicio = tok(f), time.time()
            orden = t.argmax(1).argsort()              # las frases de largo parecido van juntas
            v = np.zeros((len(f), red.text_projection.shape[1]), np.float32)
            for i in range(0, len(f), 64):
                j = orden[i:i + 64]
                v[j.numpy()] = codificar(red, t[j])
                if i % 1280 == 0:
                    print(f"frase {k}: {i + len(j)} nombres en {time.time() - inicio:.0f} s", flush=True)
            sale.append(v)
            np.save(BASE / modelo / "textos.npy", np.stack(sale, 1).astype(np.float16))
    print("TEXTOS LISTOS", np.stack(sale, 1).shape)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--modelo", default="bioclip25")
    ap.add_argument("--textos", action="store_true")
    args = ap.parse_args()
    (exportar_textos if args.textos else exportar_vista)(abrir(args.modelo, args.textos), args.modelo)
