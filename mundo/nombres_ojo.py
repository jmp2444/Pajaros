"""Lo que el ojo grande sabe de cada especie por su nombre, antes de ver una sola foto nuestra.

BioCLIP 2.5 aprendio con millones de fotos de seres vivos y con sus nombres cientificos: junto a la red que mira la foto trae
otra que lee el nombre, y las dos dan 1.024 numeros comparables. Aqui se lee el nombre de las 11.131 especies. Con eso
entrenar_ojo.py adivina como se ve una especie de la que hay pocas fotos, o ninguna.

  .venv/Scripts/python mundo/nombres_ojo.py --exportar        pasa la red a ONNX y parte los nombres; pide 2 GB de memoria
  .venv-gpu/Scripts/python mundo/nombres_ojo.py               los lee en la tarjeta: unos minutos

Antes: open_clip_model.safetensors de https://huggingface.co/imageomics/bioclip-2.5-vith14 en modelos_base/bioclip25/.
Deja mundo/calculos/nombres_ojo.npz: un vector por especie y por manera de escribir el nombre.
"""
import argparse
import json
import time

import numpy as np

from comun import CALCULOS, aves
from ojo import GRANDE, abrir_red, hay_tarjeta

RED, PARTIDOS = GRANDE.with_name("texto_fp16.onnx"), GRANDE.with_name("nombres_partidos.npz")
LOTE, LARGO = 8, 44                          # nombres a la vez, y pedazos de palabra del mas largo
# las dos maneras de escribir el nombre con que entreno BioCLIP
MANERAS = {"familia": "a photo of Animalia Chordata Aves {orden} {familia} {nombre_cientifico} with common name {nombre_en}.",
           "corto": "a photo of {nombre_cientifico} with common name {nombre_en}."}


def exportar():
    import torch
    from open_clip import SimpleTokenizer
    from open_clip.model import _build_text_tower
    from safetensors import safe_open
    cfg = json.loads((GRANDE.parent / "open_clip_config.json").read_text(encoding="utf-8"))["model_cfg"]
    cfg["text_cfg"].pop("hf_tokenizer_name", None)
    with torch.device("meta"):
        red = _build_text_tower(cfg["embed_dim"], cfg["text_cfg"])
    with safe_open(GRANDE.parent / "open_clip_model.safetensors", "pt") as f:
        red.load_state_dict({k: f.get_tensor(k).half() for k in f.keys() if not k.startswith("visual.") and k != "logit_scale"}, assign=True)
    # cada pedazo solo ve los anteriores. Lo que va despues del nombre no cuenta: se corta ahi y es mas rapido
    tapa = torch.full((LARGO, LARGO), -1e4, dtype=torch.float16).triu(1)

    class Lector(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.red = red.requires_grad_(False)

        def forward(self, pedazos, fin):
            x = self.red.token_embedding(pedazos) + self.red.positional_embedding[:LARGO]
            return (self.red.ln_final(self.red.transformer(x, attn_mask=tapa)) * fin[:, :, None]).sum(1) @ self.red.text_projection
    x = torch.zeros(LOTE, LARGO, dtype=torch.long)
    with torch.no_grad():
        torch.onnx.export(Lector().eval(), (x, x.half()), str(RED), input_names=["pedazos", "fin"], output_names=["vector"], opset_version=17, dynamo=False)
    np.savez(PARTIDOS, **{k: SimpleTokenizer()([frase.format(**a) for a in aves()]).numpy()[:, :LARGO + 1] for k, frase in MANERAS.items()})
    print(f"{RED.name}: {RED.stat().st_size / 1e6:.0f} MB")


def leer(red, x):
    """x: (n, LARGO), los pedazos de cada nombre. Un vector de largo 1 por nombre."""
    fin, sale = np.eye(LARGO, dtype=np.float16)[(x > 0).sum(1) - 1], []
    for i in range(0, len(x), LOTE):
        falta = LOTE - len(x[i:i + LOTE])
        lleno = [np.pad(q[i:i + LOTE], ((0, falta), (0, 0)), "edge") for q in (x, fin)]
        sale.append(red.run(None, dict(zip(("pedazos", "fin"), lleno)))[0][:LOTE - falta].astype(np.float32))
    v = np.concatenate(sale)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exportar", action="store_true")
    if ap.parse_args().exportar:
        return exportar()
    red, sale, inicio = abrir_red(RED, hay_tarjeta()), {}, time.time()
    with np.load(PARTIDOS) as z:
        for k in MANERAS:
            assert not z[k][:, LARGO].any(), "hay nombres mas largos: se sube LARGO y se exporta otra vez"
            sale[k] = leer(red, z[k][:, :LARGO])
            np.savez(CALCULOS / "nombres_ojo.npz", **sale)
            print(f"{k}: {len(sale[k])} nombres, {time.time() - inicio:.0f} s", flush=True)


if __name__ == "__main__":
    main()
