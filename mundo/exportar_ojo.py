"""Pasa a ONNX la red que mira las fotos: Bio-DINO destilado M/14 (Apache 2.0), 38,3 M de parametros.

  python mundo/exportar_ojo.py

El vector junta el resumen de la red con el promedio de todos los pedazos de la foto: da mas detalle que el resumen
solo. Tambien entrega los pedazos por separado: con ellos se ubica el ave para recortar.
Deja en modelos_base/biodino/<red>/ visual_mapa_fp16.onnx (para la tarjeta grafica) y visual_mapa_fp32.onnx.
"""
import json

import birder
import numpy as np
import onnxruntime as ort
import torch

from ojo import LADO, RED


class Vista(torch.nn.Module):
    def __init__(self, red):
        super().__init__()
        self.red, self.especiales = red, red.num_special_tokens

    def forward(self, x):
        f = self.red.forward_features(x)
        p = f[:, self.especiales:]
        return torch.cat([self.red.embedding_from_features(f), p.mean(1)], 1), p


def main():
    cfg = json.loads((RED / f"{RED.name}.json").read_text(encoding="utf-8"))
    red, _ = birder.load_model_with_cfg(cfg, RED / f"{RED.name}.pt")
    red.eval()
    x, salidas = torch.randn(2, 3, LADO, LADO), ["vector", "pedazos"]
    with torch.no_grad():
        y = Vista(red)(x)[0]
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
