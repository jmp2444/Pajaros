"""Pasa a ONNX los codificadores de fotos compactos (Bio-DINO destilados, Apache 2.0) que caben en el navegador.

  python mundo/exportar_ojo.py chico        ViT-S/14, 21,7 M de parametros
  python mundo/exportar_ojo.py mediano      ViT-M/14, 38,3 M de parametros

El vector junta el resumen de la red con el promedio de todos los pedazos de la foto: da mas detalle que el
resumen solo. Deja modelos_base/biodino/<red>/visual_fp16.onnx (para la GPU) y visual_fp32.onnx.
"""
import argparse
import json

import birder
import numpy as np
import onnxruntime as ort
import torch

from comun import BASE

REDES = {"chico": "vit_reg1_s14_ls_dino-v2-dist-bio", "mediano": "rope_deit3_m14_dino-v2-dist-bio"}
LADO = 252


class Vista(torch.nn.Module):
    def __init__(self, red):
        super().__init__()
        self.red, self.especiales = red, red.num_special_tokens

    def forward(self, x):
        f = self.red.forward_features(x)
        return torch.cat([self.red.embedding_from_features(f), f[:, self.especiales:].mean(1)], 1)


def abrir_red(cual):
    carpeta = BASE / "biodino" / REDES[cual]
    cfg = json.loads((carpeta / f"{REDES[cual]}.json").read_text(encoding="utf-8"))
    red, _ = birder.load_model_with_cfg(cfg, carpeta / f"{REDES[cual]}.pt")
    return red.eval(), carpeta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("red", choices=list(REDES))
    args = ap.parse_args()
    red, carpeta = abrir_red(args.red)
    vista = Vista(red).eval()
    x = torch.randn(2, 3, LADO, LADO)
    with torch.no_grad():
        y = vista(x)
        assert torch.allclose(y[:, :red.embedding_size], red.embedding(x), atol=1e-5)
        for tipo in ("fp32", "fp16"):
            v, e = (vista.half(), x.half()) if tipo == "fp16" else (vista, x)
            ruta = carpeta / f"visual_{tipo}.onnx"
            torch.onnx.export(v, (e,), str(ruta), input_names=["foto"], output_names=["vector"], opset_version=17,
                              dynamic_axes={"foto": {0: "lote"}, "vector": {0: "lote"}}, dynamo=False)
            if tipo == "fp32":
                s = ort.InferenceSession(str(ruta), providers=["CPUExecutionProvider"]).run(None, {"foto": e.numpy()})[0]
                print(f"{args.red}: vector de {s.shape[1]}, diferencia maxima con el original {np.abs(s - y.numpy()).max():.1e}")
            print(f"  {ruta.name}: {ruta.stat().st_size / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
