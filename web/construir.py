"""Arma la pagina publica en web/publico/. El modelo corre en el navegador de cada persona.

Pasa pesos/modelo.pt a ONNX, guarda los parametros del espectrograma que usa src/audio.py y
copia fichas, fotos y cantos de ejemplo. Al cambiar el modelo, se vuelve a correr y listo.

Uso: python web/construir.py --corrida R6-b0-mas-datos
"""
import argparse
import csv
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import torch
import torchaudio

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
from audio import SR, Mel  # noqa: E402
from entrenar import crear_red  # noqa: E402

WEB = RAIZ / "web"
PUB = WEB / "publico"
EJEMPLOS = ["XC783188", "XC912574", "XC387746", "XC571630", "XC568152", "XC911203"]


def leer(ruta):
    if not ruta.exists():
        return []
    with open(ruta, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def exportar(pesos):
    d = torch.load(pesos, map_location="cpu", weights_only=True)
    red = crear_red(d["red"], len(d["especies"]), desde_cero=True)
    red.load_state_dict(d["pesos"])
    red.eval()
    x = torch.randn(2, 1, 128, 313)
    torch.onnx.export(red, (x,), str(PUB / "modelo.onnx"), input_names=["mel"], output_names=["logits"],
                      dynamic_axes={"mel": {0: "n"}, "logits": {0: "n"}}, opset_version=17, dynamo=False)
    import onnxruntime as ort
    sal = ort.InferenceSession(str(PUB / "modelo.onnx"), providers=["CPUExecutionProvider"]).run(None, {"mel": x.numpy()})[0]
    with torch.no_grad():
        dif = float(np.abs(sal - red(x).numpy()).max())
    assert dif < 1e-3, f"el modelo exportado no da lo mismo: {dif}"
    print(f"modelo.onnx {(PUB / 'modelo.onnx').stat().st_size / 1e6:.1f} MB, diferencia maxima {dif:.1e}")
    return d["especies"], d["red"]


def exportar_fotos():
    """Modelo de fotos, con la foto y su espejo promediados igual que en imagen/predecir.py"""
    import timm
    d = torch.load(RAIZ / "pesos" / "imagen.pt", map_location="cpu", weights_only=True)
    red = timm.create_model(d["red"], pretrained=False, num_classes=len(d["especies"]))
    red.load_state_dict(d["pesos"])
    torch.onnx.export(red.eval(), (torch.randn(2, 3, 224, 224),), str(PUB / "fotos.onnx"), input_names=["foto"],
                      output_names=["logits"], opset_version=17, dynamo=False)
    r = json.loads((RAIZ / "imagen/resultados.json").read_text(encoding="utf-8"))
    return {"especies": d["especies"], "umbral": r["no_la_conozco"]["umbral"], "examen": r["pruebas"]["examen"]}


def filtros():
    """Banco mel disperso: donde empieza cada filtro y sus pesos."""
    fb = Mel().mel.mel_scale.fb.T.numpy()
    sal = []
    for f in fb:
        i = np.flatnonzero(f)
        sal.append([int(i[0]), [round(float(v), 7) for v in f[i[0]:i[-1] + 1]]] if len(i) else [0, []])
    return sal


def historia():
    """Las secciones de app/hackaton.md, el mismo archivo que muestra la app."""
    import html
    import re
    (PUB / "img").mkdir(exist_ok=True)

    def linea(s):
        return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html.escape(s, quote=False))

    sal = []
    for bloque in re.split(r"^## ", (RAIZ / "app/hackaton.md").read_text(encoding="utf-8"), flags=re.M)[1:]:
        titulo, cuerpo = bloque.split("\n", 1)
        h = []
        for b in re.split(r"\n\s*\n", cuerpo.strip()):
            m = re.fullmatch(r"!\[(.*)\]\(hackaton/(.+)\)", b)
            if m:
                shutil.copy(RAIZ / "app/hackaton" / m[2], PUB / "img" / m[2])
                h.append(f'<img src="img/{m[2]}" alt="{html.escape(m[1])}" loading="lazy">')
                continue
            parrafo = " ".join(x for x in b.split("\n") if not x.startswith("- "))
            puntos = [x[2:] for x in b.split("\n") if x.startswith("- ")]
            h += [f"<p>{linea(parrafo)}</p>"] if parrafo else []
            h += ["<ul>" + "".join(f"<li>{linea(x)}</li>" for x in puntos) + "</ul>"] if puntos else []
        sal.append({"titulo": titulo.strip(), "html": "".join(h)})
    return sal


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corrida", required=True)
    ap.add_argument("--pesos", type=Path)
    args = ap.parse_args()
    for c in ("fotos", "cantos", "ort"):
        (PUB / c).mkdir(parents=True, exist_ok=True)

    especies, red = exportar(args.pesos or RAIZ / "pesos" / "modelo.pt")
    umbral = json.loads((RAIZ / "runs/evaluacion/valida" / args.corrida / "umbral.json").read_text())["umbral"]
    fichas = json.loads((RAIZ / "app/fichas.json").read_text(encoding="utf-8"))
    comun = {x["nombre_cientifico"]: x["nombre_comun"] for x in leer(RAIZ / "especies.csv")}
    aves = {}
    for f in leer(RAIZ / "app/fotos/fotos.csv"):
        e = f["especie"]
        shutil.copy(RAIZ / "app/fotos" / f["archivo"], PUB / "fotos" / f["archivo"])
        aves[e] = {"comun": comun[e], "foto": f"fotos/{f['archivo']}", "credito": f["autor"], "url": f["url"],
                   "uicn": fichas[e]["categoria_uicn"], "fuente_uicn": fichas[e]["fuente_uicn"],
                   "datos": fichas[e]["datos_curiosos"]}
    assert set(aves) == set(especies) - {"sin_ave"}

    man = {x["id"]: x for x in leer(RAIZ / "data/manifiesto.csv")}
    cantos = []
    for i, rid in enumerate(EJEMPLOS, 1):
        m = man[rid]
        assert "nd" not in m["licencia"].lower(), rid
        destino = PUB / "cantos" / f"canto{i}.mp3"
        if not destino.exists():
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(RAIZ / m["archivo"]), "-t", "20",
                            "-map_metadata", "-1", "-b:a", "128k", str(destino)], check=True)
        cantos.append({"archivo": f"cantos/canto{i}.mp3", "especie": m["especie"], "autor": m["autor"],
                       "licencia": m["licencia"], "id": rid, "url": f"https://xeno-canto.org/{rid[2:]}"})

    resumen = {}
    for parte in ("valida", "examen", "calle"):
        x = next((r for r in leer(RAIZ / "runs/evaluacion" / parte / "resumen.csv") if r["corrida"] == args.corrida), None)
        if x:
            resumen[parte] = {k: float(x[k]) for k in ("top1", "top1_min", "top1_max", "top3", "f1")} | {"n": int(x["aves_n"])}
    ruido = {}
    for r in leer(RAIZ / "runs/evaluacion/valida/ruido.csv"):
        if r["corrida"] in (args.corrida, "R1-ajuste-ruido", "R3-sin-ruido"):
            ruido.setdefault(r["corrida"], []).append([r["ruido_db"], float(r["top1"])])

    (PUB / "datos.json").write_text(json.dumps({
        "corrida": args.corrida, "red": red, "especies": especies, "umbral": umbral, "sr": SR,
        "filtros": filtros(), "aves": aves, "cantos": cantos, "resultados": resumen,
        # R1 y R3 aprendieron con los mismos audios: lo unico que cambia es el ruido
        "ruido": {"con": ruido.get("R1-ajuste-ruido"), "sin": ruido.get("R3-sin-ruido"), "final": ruido.get(args.corrida)},
        "fotos": exportar_fotos(), "historia": historia(),
        "grabaciones": sum(x["grupo"] == "entrena" for x in man.values()), "personas": len({x["autor"] for x in man.values()}),
    }, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    for n in ("ort.wasm.min.js", "ort-wasm-simd-threaded.mjs", "ort-wasm-simd-threaded.wasm"):
        shutil.copy(WEB / "package/dist" / n, PUB / "ort" / n)
    pesado = [f"{p.name} {p.stat().st_size / 1e6:.0f} MB" for p in PUB.rglob("*") if p.is_file() and p.stat().st_size > 25 * 2**20]
    assert not pesado, f"Cloudflare no acepta archivos de mas de 25 MB: {pesado}"
    print(f"listo: {sum(p.stat().st_size for p in PUB.rglob('*') if p.is_file()) / 1e6:.0f} MB, {len(aves)} aves, resultados {list(resumen)}")


if __name__ == "__main__":
    main()
