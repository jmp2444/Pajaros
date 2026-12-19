"""Segunda version del modelo de fotos: ajusta la red completa, no solo la ultima capa.

Usa la lista y el reparto por fotografo que armo el notebook de Camilo (imagen/fotos.csv).
El ciclo es propio: loss, backprop y validacion en cada epoca. Se escoge con validacion.
La mitad de las fotos de entrenamiento se dañan a proposito (baja resolucion, JPEG, luz),
idea de Camilo, para que aguante fotos de celular.

  python imagen/entrenar.py            entrena y mide en validacion
  python imagen/entrenar.py --final    mide el examen con el modelo ya escogido
"""
import argparse
import csv
import io
import json
import random
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import timm
import torch
import torch.nn.functional as F
from PIL import Image
from sklearn.metrics import confusion_matrix, f1_score, roc_auc_score
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms as T

RAIZ = Path(__file__).resolve().parent.parent
AQUI = RAIZ / "imagen"
PESOS = RAIZ / "pesos" / "imagen.pt"
LADO = 224
HILOS = ThreadPoolExecutor(10)
NORMA = T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])
VER = T.Compose([T.Resize(256), T.CenterCrop(LADO), T.ToTensor(), NORMA])


def danar(im):
    if random.random() < 0.5:
        return im
    if random.random() < 0.7:
        w, h = im.size
        e = random.uniform(0.25, 0.7)
        im = im.resize((max(24, int(w * e)), max(24, int(h * e)))).resize((w, h))
    if random.random() < 0.7:
        b = io.BytesIO()
        im.save(b, "JPEG", quality=random.randint(20, 70))
        im = Image.open(b).convert("RGB")
    return im


ENTRENA = T.Compose([T.Lambda(danar), T.RandomResizedCrop(LADO, scale=(0.35, 1.0)), T.RandomHorizontalFlip(),
                     T.ColorJitter(0.3, 0.3, 0.2, 0.03), T.ToTensor(), NORMA, T.RandomErasing(0.2)])


class Fotos(Dataset):
    def __init__(self, filas, especies, paso):
        # en RAM y ya reducidas: abrir el disco en cada epoca era lo mas lento
        self.x = []
        for f in filas:
            im = Image.open(RAIZ / f["archivo"]).convert("RGB")
            im.thumbnail((360, 360))
            self.x.append(im)
        self.y = [especies.index(f["especie"]) if f["especie"] in especies else -1 for f in filas]
        self.paso = paso

    def __len__(self):
        return len(self.x)

    def __getitems__(self, idx):
        # un lote completo, repartido entre hilos
        return list(HILOS.map(self.__getitem__, idx))

    def __getitem__(self, i):
        return self.paso(self.x[i]), self.y[i]


@torch.no_grad()
def predecir(red, datos, dev):
    red.eval()
    p = []
    for x, _ in DataLoader(datos, 64):
        x = x.to(dev)
        p.append(((red(x) + red(x.flip(3))) / 2).softmax(1).cpu())     # la foto y su espejo
    return torch.cat(p).numpy(), np.array(datos.y)


def medidas(p, y):
    o = np.argsort(-p, 1)
    return {"top1": float((o[:, 0] == y).mean()), "top3": float((o[:, :3] == y[:, None]).any(1).mean()),
            "f1_macro": float(f1_score(y, o[:, 0], average="macro", labels=sorted(set(y)), zero_division=0))}


def intervalo(p, y, autores):
    azar, ok = np.random.default_rng(42), p.argmax(1) == y
    g = [np.flatnonzero(autores == a) for a in np.unique(autores)]
    m = [ok[np.concatenate([g[j] for j in azar.integers(0, len(g), len(g))])].mean() for _ in range(1000)]
    return [round(float(v), 4) for v in np.percentile(m, [2.5, 97.5])]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epocas", type=int, default=16)
    ap.add_argument("--final", action="store_true")
    args = ap.parse_args()
    random.seed(42), np.random.seed(42), torch.manual_seed(42)
    torch.set_num_threads(1)      # los hilos ya se usan para preparar las fotos
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    with open(AQUI / "fotos.csv", encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    especies = sorted({f["especie"] for f in filas if f["parte"] == "entrena"})
    parte = {p: [f for f in filas if f["parte"] == p] for p in ("entrena", "valida", "examen", "desconocida")}
    red = timm.create_model("efficientnet_b0", pretrained=not args.final, num_classes=len(especies), drop_rate=0.3)

    va = Fotos(parte["valida"], especies, VER)
    if not args.final:
        tr = Fotos(parte["entrena"], especies, ENTRENA)
        red = red.to(dev)      # en la GTX 1660 Ti, fp32 fue lo mas rapido: 165 fotos por segundo
        cuenta = np.bincount(tr.y)
        sorteo = torch.utils.data.WeightedRandomSampler([1 / cuenta[y] ** 0.5 for y in tr.y], len(tr))
        carga = DataLoader(tr, 32, sampler=sorteo, drop_last=True)
        opt = torch.optim.AdamW(red.parameters(), lr=4e-4, weight_decay=0.02)
        plan = torch.optim.lr_scheduler.OneCycleLR(opt, 4e-4, total_steps=args.epocas * len(carga), pct_start=0.15)
        hist, mejor = [], -1
        print(f"{len(tr)} fotos entrenan, {len(va)} validan, {len(especies)} aves", flush=True)
        for ep in range(1, args.epocas + 1):
            red.train()
            t0, suma = time.time(), 0.0
            for x, y in carga:
                x, y = x.to(dev), y.to(dev)
                otro, lam = torch.randperm(len(x), device=dev), float(np.random.beta(0.2, 0.2))
                s = red(lam * x + (1 - lam) * x[otro])
                loss = lam * F.cross_entropy(s, y, label_smoothing=0.05) \
                    + (1 - lam) * F.cross_entropy(s, y[otro], label_smoothing=0.05)
                opt.zero_grad(set_to_none=True)
                loss.backward()
                opt.step()
                plan.step()
                suma += loss.item()
            p, y = predecir(red, va, dev)
            h = {"epoca": ep, "loss_entrena": suma / len(carga),
                 "loss_valida": float(-np.log(p[np.arange(len(y)), y] + 1e-9).mean()), **medidas(p, y),
                 "segundos": round(time.time() - t0, 1)}
            hist.append(h)
            print(" | ".join(f"{k} {v:.3f}" if isinstance(v, float) else f"{k} {v}" for k, v in h.items()), flush=True)
            if h["f1_macro"] > mejor:
                mejor = h["f1_macro"]
                torch.save({"red": "efficientnet_b0", "especies": especies, "pesos": red.state_dict()}, PESOS)
        with open(AQUI / "metricas.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(hist[0]))
            w.writeheader()
            w.writerows(hist)
        fig, ax = plt.subplots(1, 2, figsize=(11, 4))
        for k, n in (("loss_entrena", "entrenamiento"), ("loss_valida", "validación")):
            ax[0].plot([h["epoca"] for h in hist], [h[k] for h in hist], label=n)
        for k in ("top1", "top3", "f1_macro"):
            ax[1].plot([h["epoca"] for h in hist], [h[k] for h in hist], label=k)
        ax[0].set(title="Loss · fotos", xlabel="época")
        ax[1].set(title="Validación", xlabel="época", ylim=(0, 1))
        for a in ax:
            a.grid(alpha=0.3)
            a.legend()
        fig.tight_layout()
        fig.savefig(AQUI / "curvas.png", dpi=140)

    red.load_state_dict(torch.load(PESOS, map_location="cpu", weights_only=True)["pesos"])
    red = red.to(dev)
    pv, yv = predecir(red, va, dev)
    umbral = float(np.quantile(pv.max(1), 0.10))
    aut = {k: np.array([f["autor"] for f in v]) for k, v in parte.items()}
    vacio = {"top1": None, "top3": None, "f1_macro": None, "ic95_top1": None, "n": None}
    pruebas = {"validacion": {**medidas(pv, yv), "ic95_top1": intervalo(pv, yv, aut["valida"]), "n": len(yv)},
               "examen": vacio, "calle": vacio}
    nc = {"umbral": round(umbral, 4), "rechaza_desconocidas": None, "n": None}
    if args.final:
        pe, ye = predecir(red, Fotos(parte["examen"], especies, VER), dev)
        pd_, _ = predecir(red, Fotos(parte["desconocida"], especies, VER), dev)
        pruebas["examen"] = {**medidas(pe, ye), "ic95_top1": intervalo(pe, ye, aut["examen"]), "n": len(ye)}
        nc |= {"rechaza_desconocidas": float((pd_.max(1) < umbral).mean()), "n": len(pd_)}
        print("AUROC desconocidas", round(roc_auc_score(np.r_[np.ones(len(pe)), np.zeros(len(pd_))],
                                                        np.r_[pe.max(1), pd_.max(1)]), 3))
        cm = confusion_matrix(ye, pe.argmax(1), labels=range(len(especies)))
        fig, ax = plt.subplots(figsize=(11, 10))
        ax.imshow(cm / np.maximum(cm.sum(1, keepdims=True), 1), cmap="Greens", vmin=0, vmax=1)
        for i, j in zip(*np.nonzero(cm)):
            ax.text(j, i, cm[i, j], ha="center", va="center", fontsize=8)
        ax.set_xticks(range(len(especies)), especies, rotation=60, ha="right", fontsize=8, style="italic")
        ax.set_yticks(range(len(especies)), especies, fontsize=8, style="italic")
        ax.set(xlabel="El modelo dijo", ylabel="Era", title=f"Fotos · examen · {len(ye)}")
        fig.tight_layout()
        fig.savefig(AQUI / "confusion.png", dpi=140)
    (AQUI / "resultados.json").write_text(json.dumps({
        "modelo": "fotos-efficientnet-b0", "tipo": "foto",
        "descripcion": "EfficientNet-B0 ajustada completa, 23 aves, reparto por fotógrafo", "pruebas": pruebas,
        "no_la_conozco": nc, "figuras": ["imagen/curvas.png"] + (["imagen/confusion.png"] if args.final else [])},
        indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"pruebas": pruebas, "no_la_conozco": nc}))


if __name__ == "__main__":
    main()
