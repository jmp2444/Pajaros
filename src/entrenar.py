"""Entrena el clasificador de cantos: loop propio, loss, backprop y validacion.

  python src/entrenar.py --nombre R1-ajuste-ruido                     (el nuestro)
  python src/entrenar.py --nombre R2-desde-cero --desde-cero          (sin pesos previos)
  python src/entrenar.py --nombre R3-sin-ruido --sin-ruido
  python src/entrenar.py --nombre R4-cnn-camilo --red cnn             (CNN pequena, desde cero)
  Agregar --humo para una prueba corta.

Deja en runs/<nombre>/: config.json, metricas.csv, curvas.png y mejor.pt.
La mejor epoca se escoge solo con validacion. El examen no se toca aqui.
"""
import argparse
import csv
import json
import subprocess
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import timm
import torch
import torch.nn as nn
import torch.nn.functional as F
from sklearn.metrics import f1_score

from audio import Mel
from datos import DATOS, RAIZ, SIN_AVE


def crear_red(red, n_clases, desde_cero=False):
    if red == "cnn":
        # La CNN que propuso Camilo en EXPOSICION_PROYECTO_AVES.md, con normalizacion por lote
        def bloque(a, b):
            return [nn.Conv2d(a, b, 3, padding=1), nn.BatchNorm2d(b), nn.ReLU()]
        return nn.Sequential(
            *bloque(1, 16), nn.MaxPool2d(2), *bloque(16, 32), nn.MaxPool2d(2), *bloque(32, 64),
            nn.AdaptiveAvgPool2d(1), nn.Flatten(), nn.Linear(64, 64), nn.ReLU(),
            nn.Dropout(0.3), nn.Linear(64, n_clases))
    return timm.create_model(red, pretrained=not desde_cero, in_chans=1,
                             num_classes=n_clases, drop_rate=0.3)


def leer_indice():
    with open(DATOS / "trozos.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def a_float(trozos, dev):
    return torch.from_numpy(np.ascontiguousarray(trozos)).to(dev).float() / 32768


def aumentar(x, y, ruido):
    """Aumentos sobre el audio: corrimiento, ruido de ciudad, volumen y mixup."""
    b, n = x.shape
    corr = torch.randint(0, n, (b, 1), device=x.device)
    x = x.gather(1, (torch.arange(n, device=x.device)[None] + corr) % n)
    if ruido is not None:
        r = ruido[torch.randint(0, len(ruido), (b,), device=x.device)].float() / 32768
        snr = torch.rand(b, 1, device=x.device) * 20          # entre 0 y 20 dB
        px, pr = x.pow(2).mean(1, keepdim=True), r.pow(2).mean(1, keepdim=True) + 1e-9
        con = (torch.rand(b, 1, device=x.device) < 0.5).float()
        x = x + con * r * (px / pr / 10 ** (snr / 10)).sqrt()
    if np.random.rand() < 0.5:
        lam = float(np.random.beta(0.4, 0.4))
        otro = torch.randperm(b, device=x.device)
        x, y = lam * x + (1 - lam) * x[otro], lam * y + (1 - lam) * y[otro]
    return x, y


def tapar(m):
    """SpecAugment suave: tapa una franja de frecuencias y una de tiempo por trozo."""
    b, _, f, t = m.shape
    for eje, largo, maximo in ((2, f, 16), (3, t, 40)):
        ancho = torch.randint(0, maximo, (b, 1), device=m.device)
        ini = (torch.rand(b, 1, device=m.device) * (largo - ancho)).long()
        pos = torch.arange(largo, device=m.device)[None]
        tapa = (pos >= ini) & (pos < ini + ancho)
        m = m.masked_fill(tapa[:, None, :, None] if eje == 2 else tapa[:, None, None, :], 0)
    return m


@torch.no_grad()
def predecir_trozos(red, mel, trozos, idx, dev, amp, lote=64):
    red.eval()
    sal = []
    for i in range(0, len(idx), lote):
        m = mel(a_float(trozos[idx[i:i + lote]], dev))
        with torch.autocast("cuda", torch.float16, enabled=amp):
            sal.append(red(m).float().cpu())
    return torch.cat(sal)


def por_grabacion(prob, grabaciones, y):
    """Promedia los trozos de cada grabacion. Asi se mide: una respuesta por grabacion."""
    ids = list(dict.fromkeys(grabaciones))
    pos = {g: i for i, g in enumerate(ids)}
    g = np.array([pos[x] for x in grabaciones])
    p = np.zeros((len(ids), prob.shape[1]))
    np.add.at(p, g, prob)
    p /= np.bincount(g)[:, None]
    real = np.zeros(len(ids), int)
    real[g] = y
    return ids, p, real


def dibujar(hist, salida, nombre):
    ep = [h["epoca"] for h in hist]
    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    ax[0].plot(ep, [h["loss_entrena"] for h in hist], label="entrenamiento")
    ax[0].plot(ep, [h["loss_valida"] for h in hist], label="validación")
    ax[0].set(title=f"Loss · {nombre}", xlabel="época")
    ax[1].plot(ep, [h["top1"] for h in hist], label="top-1")
    ax[1].plot(ep, [h["top3"] for h in hist], label="top-3")
    ax[1].plot(ep, [h["f1"] for h in hist], label="F1 macro")
    ax[1].set(title="Validación por grabación", xlabel="época", ylim=(0, 1))
    for a in ax:
        a.legend()
        a.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(salida, dpi=140)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nombre", required=True)
    ap.add_argument("--red", default="efficientnet_b0")
    ap.add_argument("--desde-cero", action="store_true")
    ap.add_argument("--sin-ruido", action="store_true")
    ap.add_argument("--epocas", type=int, default=15)
    ap.add_argument("--lote", type=int, default=48)
    ap.add_argument("--lr", type=float, default=None)
    ap.add_argument("--semilla", type=int, default=42)
    ap.add_argument("--fp32", action="store_true")
    ap.add_argument("--partir-de", help="pesos nuestros de los que arranca; la capa final es nueva")
    ap.add_argument("--humo", action="store_true", help="2 epocas con el 10 % de los datos")
    args = ap.parse_args()

    torch.manual_seed(args.semilla)
    np.random.seed(args.semilla)
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    amp = dev == "cuda" and not args.fp32
    cero = args.desde_cero or args.red == "cnn"
    lr = args.lr or (1e-3 if cero else 5e-4)

    filas = leer_indice()
    trozos = np.load(DATOS / "trozos.npy", mmap_mode=None)
    especies = sorted({f["especie"] for f in filas if f["parte"] == "entrena"})
    num = {e: i for i, e in enumerate(especies)}
    tr = np.array([int(f["idx"]) for f in filas if f["parte"] == "entrena"])
    va = np.array([int(f["idx"]) for f in filas if f["parte"] == "valida"])
    if args.humo:
        args.epocas, tr, va = 2, tr[::10], va[::4]
    clase = np.array([num.get(f["especie"], -1) for f in filas])
    grab = [f["grabacion"] for f in filas]
    ruido = None
    if not args.sin_ruido:
        ir = [int(f["idx"]) for f in filas if f["parte"] == "entrena" and f["especie"] == SIN_AVE]
        ruido = torch.from_numpy(trozos[ir]).to(dev)
    # las especies con menos audios pesan mas en el sorteo de cada epoca
    cuenta = np.bincount(clase[tr], minlength=len(especies))
    pesos = torch.tensor(1 / np.sqrt(cuenta[clase[tr]]), dtype=torch.double)

    salida = RAIZ / "runs" / args.nombre
    salida.mkdir(parents=True, exist_ok=True)
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=RAIZ,
                            capture_output=True, text=True).stdout.strip()
    (salida / "config.json").write_text(json.dumps(
        {**vars(args), "lr": lr, "fp16": amp, "commit": commit, "especies": especies,
         "trozos_entrena": len(tr), "trozos_valida": len(va)}, indent=1, ensure_ascii=False), encoding="utf-8")

    mel = Mel().to(dev)
    red = crear_red(args.red, len(especies), cero)
    if args.partir_de:
        previos = torch.load(RAIZ / args.partir_de, map_location="cpu", weights_only=True)["pesos"]
        mios = red.state_dict()
        sirven = {k: v for k, v in previos.items() if k in mios and v.shape == mios[k].shape}
        red.load_state_dict(sirven, strict=False)
        print(f"parte de {args.partir_de}: {len(sirven)} de {len(mios)} tablas de pesos", flush=True)
    red = red.to(dev)
    print(f"{args.nombre} | {dev} fp16={amp} | {len(especies)} clases | {len(tr)} trozos entrenan, "
          f"{len(va)} validan | {sum(p.numel() for p in red.parameters()) / 1e6:.2f} M de pesos", flush=True)
    opt = torch.optim.AdamW(red.parameters(), lr=lr, weight_decay=1e-2)
    pasos = len(tr) // args.lote
    plan = torch.optim.lr_scheduler.OneCycleLR(opt, lr, total_steps=args.epocas * pasos + 1, pct_start=0.1)
    escala = torch.amp.GradScaler("cuda", enabled=amp)

    hist, mejor = [], -1.0
    for ep in range(1, args.epocas + 1):
        red.train()
        t0, suma = time.time(), 0.0
        orden = tr[torch.multinomial(pesos, len(tr), replacement=True).numpy()]
        for p in range(pasos):
            idx = orden[p * args.lote:(p + 1) * args.lote]
            x = a_float(trozos[idx], dev)
            y = F.one_hot(torch.from_numpy(clase[idx]).to(dev), len(especies)).float()
            x, y = aumentar(x, y, ruido)
            m = tapar(mel(x))
            with torch.autocast("cuda", torch.float16, enabled=amp):
                logits = red(m)
            loss = F.cross_entropy(logits.float(), y, label_smoothing=0.05)
            opt.zero_grad(set_to_none=True)
            escala.scale(loss).backward()          # backprop: de la loss a cada peso
            escala.unscale_(opt)
            nn.utils.clip_grad_norm_(red.parameters(), 5.0)
            escala.step(opt)
            escala.update()
            plan.step()
            suma += loss.item()
            if not np.isfinite(suma):
                raise SystemExit("La loss dio NaN. Repetir con --fp32")

        # en fp32: con redes mas grandes fp16 se desborda al validar
        logits = predecir_trozos(red, mel, trozos, va, dev, False)
        yv = clase[va]
        _, prob, real = por_grabacion(logits.softmax(1).numpy(), [grab[i] for i in va], yv)
        top = np.argsort(-prob, 1)
        h = {"epoca": ep, "loss_entrena": suma / pasos,
             "loss_valida": F.cross_entropy(logits, torch.from_numpy(yv)).item(),
             "top1": float((top[:, 0] == real).mean()),
             "top3": float((top[:, :3] == real[:, None]).any(1).mean()),
             "f1": float(f1_score(real, top[:, 0], average="macro", zero_division=0)),
             "segundos": round(time.time() - t0, 1)}
        hist.append(h)
        print(" | ".join(f"{k} {v:.3f}" if isinstance(v, float) else f"{k} {v}" for k, v in h.items()), flush=True)
        with open(salida / "metricas.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(h))
            w.writeheader()
            w.writerows(hist)
        dibujar(hist, salida / "curvas.png", args.nombre)
        if h["f1"] > mejor:
            mejor = h["f1"]
            torch.save({"red": args.red, "especies": especies, "pesos": red.state_dict()}, salida / "mejor.pt")
    print(f"Listo. Mejor F1 macro en validacion: {mejor:.3f}. Todo en {salida}")


if __name__ == "__main__":
    main()
