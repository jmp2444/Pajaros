"""Ensena al ojo liviano a ubicar el ave dentro de la foto, para recortar solo.

El ojo parte la foto en 18 x 18 pedazos y a cada uno le saca 512 numeros. Aqui se entrena una recta que dice si en
ese pedazo hay ave, con las cajas de aves que anoto COCO (sin las fotos cuya licencia prohibe obras derivadas).
No pesa nada en el navegador: son 512 numeros mas.

  python mundo/entrenar_recorte.py bajar                  las fotos con aves de COCO (unos 400 MB)
  .venv-gpu/Scripts/python mundo/entrenar_recorte.py ver  los pedazos de cada foto
  python mundo/entrenar_recorte.py entrenar               -> mundo/calculos/recorte.npz
Antes: annotations_trainval2017.zip en modelos_base/coco/.
"""
import argparse
import json
import re
import zipfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from comun import BASE, CABECERA, CALCULOS, RAIZ

COCO = BASE / "coco"
FOTOS = RAIZ / "data" / "coco_aves"
CAJAS = FOTOS / "cajas.json"
AVE, LADO, G = 16, 252, 18
SIN_DERIVADAS = {3, 6}          # licencias NoDerivs en la tabla de COCO


def buscar(zf, nombre, patron, traslape=4000):
    """Recorre un JSON enorme por pedazos: abrirlo entero pide 3 GB de memoria."""
    with zf.open(nombre) as f:
        cola = b""
        while True:
            b = f.read(8 << 20)
            if not b:
                break
            t = cola + b
            fin = 0
            for m in re.finditer(patron, t):
                yield m
                fin = m.end()
            cola = t[max(fin, len(t) - traslape):]


def bajar():
    import requests
    cajas, fotos = defaultdict(list), {}
    with zipfile.ZipFile(COCO / "annotations_trainval2017.zip") as z:
        for parte in ("train2017", "val2017"):
            n = f"annotations/instances_{parte}.json"
            for m in buscar(z, n, rb'"iscrowd": (\d),"image_id": (\d+),"bbox": \[([^\]]+)\],"category_id": 16,'):
                cajas[int(m[2])].append([float(v) for v in m[3].split(b",")] + [int(m[1])])
            for m in buscar(z, n, rb'\{"license": (\d+),"file_name": "([^"]+)","coco_url": "([^"]+)","height": (\d+),"width": (\d+),[^{}]*?"id": (\d+)\}'):
                i = int(m[6])
                if i in cajas and int(m[1]) not in SIN_DERIVADAS:
                    fotos[i] = {"parte": parte, "url": m[3].decode(), "alto": int(m[4]), "ancho": int(m[5]), "licencia": int(m[1]), "cajas": cajas[i]}
    print(len(cajas), "fotos con aves,", len(fotos), "con licencia util", flush=True)
    FOTOS.mkdir(parents=True, exist_ok=True)
    s = requests.Session()
    s.headers.update(CABECERA)

    def una(i):
        p = FOTOS / f"{i}.jpg"
        if not p.exists():
            r = s.get(fotos[i]["url"], timeout=40)
            if r.ok:
                p.write_bytes(r.content)
        return p.exists()
    with ThreadPoolExecutor(16) as ex:
        ok = dict(zip(fotos, ex.map(una, fotos)))
    CAJAS.write_text(json.dumps({i: x for i, x in fotos.items() if ok[i]}), encoding="utf-8")
    print("LISTO", sum(ok.values()))


def marco(ancho, alto):
    """El mismo recorte del centro que hace ojo.encuadrar: (x0, y0, lado)."""
    m = min(ancho, alto)
    return (ancho - m) / 2, (alto - m) / 2, m


def rejilla(x):
    """Que tanto de cada pedazo cae dentro de una caja de ave: (18, 18) entre 0 y 1; -1 donde la caja es un grupo sin separar."""
    x0, y0, m = marco(x["ancho"], x["alto"])
    r, paso = np.zeros((G, G), np.float32), m / G
    for cx, cy, w, h, junto in x["cajas"]:
        ax = np.clip((np.minimum(x0 + (np.arange(G) + 1) * paso, cx + w) - np.maximum(x0 + np.arange(G) * paso, cx)) / paso, 0, 1)
        ay = np.clip((np.minimum(y0 + (np.arange(G) + 1) * paso, cy + h) - np.maximum(y0 + np.arange(G) * paso, cy)) / paso, 0, 1)
        q = np.outer(ay, ax)
        r = np.where((q > 0.1) & (junto == 1), -1, np.maximum(r, q))
    return r


def ver():
    import onnxruntime as ort
    from ojo import a_entrada, abrir, encuadrar
    o = ort.SessionOptions()
    o.enable_mem_pattern, o.intra_op_num_threads, o.log_severity_level = False, 2, 3
    o.add_session_config_entry("session.intra_op.allow_spinning", "0")
    red = ort.InferenceSession(str(BASE / "biodino" / "rope_deit3_m14_dino-v2-dist-bio" / "visual_mapa_fp16.onnx"), o,
                               providers=[("DmlExecutionProvider", {"disable_metacommands": "true"}), "CPUExecutionProvider"])
    datos = json.loads(CAJAS.read_text(encoding="utf-8"))
    ids, ped, rej = [], [], []
    for n, (i, x) in enumerate(datos.items(), 1):
        ped.append(red.run(["pedazos"], {"foto": a_entrada([encuadrar(abrir(FOTOS / f"{i}.jpg"), LADO)], "mediano")})[0][0])
        rej.append(rejilla(x))
        ids.append(int(i))
        if n % 500 == 0:
            print(n, "de", len(datos), flush=True)
    np.savez(CALCULOS / "recorte_pedazos.npz", ids=np.array(ids), pedazos=np.stack(ped), rejilla=np.stack(rej),
             val=np.array([x["parte"] == "val2017" for x in datos.values()]))
    print("VISTOS", len(ids))


def entrenar():
    import torch
    import torch.nn.functional as F
    torch.manual_seed(0)
    z = np.load(CALCULOS / "recorte_pedazos.npz")
    p, r, val = torch.from_numpy(z["pedazos"].astype(np.float32)), torch.from_numpy(z["rejilla"]).flatten(1), torch.from_numpy(z["val"])
    cuantas = val.sum().item()
    if cuantas < 60:                     # pocas de validacion: se aparta ademas una de cada diez
        val = val | (torch.arange(len(val)) % 10 == 0)
    media, desv = p[~val].mean((0, 1)), p[~val].std((0, 1)).clamp_min(1e-4)
    z1 = (p - media) / desv
    w, b = torch.zeros(p.shape[2], requires_grad=True), torch.zeros(1, requires_grad=True)
    x, y = z1[~val].flatten(0, 1), r[~val].flatten()
    # el borde de la caja no se sabe: solo cuentan los pedazos claros
    ok = (y >= 0) & ((y > 0.6) | (y < 0.05))
    x, y = x[ok], (y[ok] > 0.6).float()
    opt = torch.optim.LBFGS([w, b], max_iter=120, line_search_fn="strong_wolfe")

    def paso():
        opt.zero_grad()
        e = F.binary_cross_entropy_with_logits(x @ w + b, y) + 1e-4 * w.pow(2).sum()
        e.backward()
        return e
    opt.step(paso)
    with torch.no_grad():
        s = (z1[val] @ w + b).flatten()
        t = r[val].flatten()
        ok = (t >= 0) & ((t > 0.6) | (t < 0.05))
        s, t = s[ok], t[ok] > 0.6
        for c in (-1.0, 0.0, 1.0):
            print(f"corte {c:+.0f}: de los pedazos con ave encuentra {(s[t] > c).float().mean():.1%}; de los que marca, {t[s > c].float().mean():.1%} son ave")
    w = (w / desv).detach()
    np.savez(CALCULOS / "recorte.npz", w=w.numpy(), b=(b.detach() - (media * w).sum()).numpy())
    print("guardado recorte.npz con", (~val).sum().item(), "fotos")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("paso", choices=["bajar", "ver", "entrenar"])
    globals()[ap.parse_args().paso]()
