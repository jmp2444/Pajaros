"""Convierte BioCLIP 2.5 (o BioCLIP 2) a ONNX para la GPU integrada y saca los vectores de texto de cada ave.

  python mundo/exportar_foto.py --modelo bioclip25            red de imagen -> modelos_base/bioclip25/visual_fp16.onnx
  python mundo/exportar_foto.py --modelo bioclip25 --textos   nombres -> modelos_base/bioclip25/textos.npy

La red de imagen queda en fp16, con lote variable, y entrega el vector ya normalizado.
Los textos usan la escala taxonomica completa (orden, familia, genero, especie) y el nombre en ingles,
que es como se entreno BioCLIP. Hay un vector por especie de mundo/datos/especies_mundo.csv.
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


def abrir(modelo):
    cfg = json.loads((BASE / modelo / "open_clip_config.json").read_text(encoding="utf-8"))["model_cfg"]
    cfg["text_cfg"].pop("hf_tokenizer_name", None)
    red = open_clip.CLIP(**cfg)
    red.load_state_dict(load_file(BASE / modelo / "open_clip_model.safetensors"), strict=False)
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


def exportar_textos(red, modelo):
    with open(RAIZ / "mundo" / "datos" / "especies_mundo.csv", encoding="utf-8") as f:
        aves = list(csv.DictReader(f))
    tok = open_clip.get_tokenizer("ViT-L-14")
    juntos = []
    for a in aves:
        g, e = a["nombre_cientifico"].split()[:2]
        cadena = f"Animalia Chordata Aves {a['orden']} {a['familia']} {g} {e}"
        juntos.append([f"a photo of {cadena} with common name {a['nombre_en']}.", f"a photo of {cadena}.",
                       f"a photo of {a['nombre_en']}."])
    sale = np.zeros((len(aves), len(juntos[0]), red.text_projection.shape[1]), np.float32)
    red = red.float()
    with torch.inference_mode(), torch.autocast("cpu", dtype=torch.bfloat16):
        for k in range(len(juntos[0])):
            for i in range(0, len(aves), 128):
                v = red.encode_text(tok([j[k] for j in juntos[i:i + 128]])).float()
                sale[i:i + 128, k] = (v / v.norm(dim=-1, keepdim=True)).numpy()
            print(f"plantilla {k + 1} de {len(juntos[0])}", flush=True)
    np.save(BASE / modelo / "textos.npy", sale.astype(np.float16))
    print("textos", sale.shape)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--modelo", default="bioclip25")
    ap.add_argument("--textos", action="store_true")
    args = ap.parse_args()
    (exportar_textos if args.textos else exportar_vista)(abrir(args.modelo), args.modelo)
