"""Arma el oido que corre en el navegador: la red liviana de BirdNET con todas las aves de la lista.

La version podada oficial (72 MB) reconoce 9.788 aves con una sola cabeza lineal. Esa cabeza es un recorte de
la del modelo fuente, que tiene 10.952. Aqui se toma la red podada y se le pone una cabeza propia:
  - una salida por cada especie de AviList que se puede reconocer, en el orden de especies_mundo.csv
  - detras, las clases que no son aves de la version oficial (ranas, insectos, mamiferos, voces, motores)
Si existe calculos/cabeza_navegador.npz (la que entrena mundo/entrenar_navegador.py), usa esos pesos.

Deja en web/publico/mundo/: oido.onnx en partes de menos de 25 MB (limite de Cloudflare) y oido.json.
Uso: python mundo/armar_navegador.py
"""
import json
import sys

import numpy as np
import onnx
import onnxruntime as ort
from onnx import TensorProto, helper, numpy_helper

from comun import BASE, CALCULOS, DATOS, RAIZ, aves, leer

PODADO = BASE / "zenodo" / "birdnet_fp16_pruned.onnx"
FUENTE = BASE / "zenodo" / "x_source_checkpoint" / "BiophonyNET_26.10.1.onnx"
WEB = RAIZ / "web" / "publico" / "mundo"
PARTE = 24 * 1024 * 1024


def salidas():
    """(filas de la cabeza fuente, especie de cada una). Primero aves en orden de lista, despues lo demas."""
    por_especie = {}
    for x in leer(DATOS / "etiquetas_birdnet_fuente.csv"):
        e = int(x["avilist"])
        # si varias clases son la misma especie, manda la que se llama igual
        if e >= 0 and (e not in por_especie or x["regla"] == "nombre"):
            por_especie[e] = int(x["salida"])
    oficiales = {x["etiqueta"] for x in leer(DATOS / "etiquetas_birdnet.csv") if x["ave"] == "0"}
    otras = [(int(x["salida"]), x["etiqueta"]) for x in leer(DATOS / "etiquetas_birdnet_fuente.csv")
             if x["ave"] == "0" and x["etiqueta"] in oficiales]
    especies = sorted(por_especie)
    return [por_especie[e] for e in especies] + [s for s, _ in otras], especies, [n for _, n in otras]


def cambiar(grafo, nombre, valor):
    for i, ini in enumerate(grafo.initializer):
        if ini.name == nombre:
            grafo.initializer[i].CopyFrom(numpy_helper.from_array(valor, nombre))
            return
    raise KeyError(nombre)


def partir(ruta):
    b = ruta.read_bytes()
    for p in ruta.parent.glob(ruta.name + ".*"):
        p.unlink()
    partes = [b[i:i + PARTE] for i in range(0, len(b), PARTE)]
    for i, p in enumerate(partes):
        (ruta.parent / f"{ruta.name}.{i}").write_bytes(p)
    return len(b), [f"{ruta.name}.{i}" for i in range(len(partes))]


def main():
    filas, especies, otras = salidas()
    fuente = {i.name: i for i in onnx.load(FUENTE).graph.initializer}
    w = numpy_helper.to_array(fuente["head.weight"])[filas].astype(np.float16)
    b = numpy_helper.to_array(fuente["head.bias"])[filas].astype(np.float32)
    # la original se guarda aparte: con ella y los vectores se mide el navegador sin volver a oir nada
    n = len(especies)
    np.savez(CALCULOS / "cabeza_original.npz", w=w[:n], b=b[:n], especies=np.array(especies), w_otras=w[n:], b_otras=b[n:])
    propia = CALCULOS / "cabeza_navegador.npz"
    if propia.exists():
        z = np.load(propia)
        w, b = z["w"].astype(np.float16), z["b"].astype(np.float32)
        assert len(w) == len(filas)
    m = onnx.load(PODADO)
    viejo = next(list(i.dims) for i in m.graph.initializer if i.name == "head.bias")[0]
    cambiar(m.graph, "head.weight_stored_fp16", w)
    cambiar(m.graph, "head.bias", b)
    for i, ini in enumerate(m.graph.initializer):
        if ini.data_type == TensorProto.INT64 and np.prod(ini.dims or [1]) <= 8:
            v = numpy_helper.to_array(ini)
            if (v == viejo).any():
                m.graph.initializer[i].CopyFrom(numpy_helper.from_array(np.where(v == viejo, len(filas), v), ini.name))
    ultimo = m.graph.node[-1]
    assert ultimo.op_type == "Sigmoid" and ultimo.output[0] == "predictions"
    ultimo.op_type, ultimo.output[0] = "Identity", "logits"
    del m.graph.value_info[:]
    emb = [o for o in m.graph.output if o.name == "embeddings"]
    del m.graph.output[:]
    m.graph.output.extend([helper.make_tensor_value_info("logits", TensorProto.FLOAT, ["batch_size", len(filas)]), *emb])
    onnx.checker.check_model(m)
    WEB.mkdir(parents=True, exist_ok=True)
    ruta = WEB / "oido.onnx"
    onnx.save(m, ruta)

    sys.path.insert(0, str(RAIZ / "src"))
    from audio import cargar, cortar
    x = np.concatenate([cortar(cargar(a), 2) for a in sorted((RAIZ / "data" / "para_probar").iterdir())[:4]])
    a = ort.InferenceSession(str(ruta), providers=["CPUExecutionProvider"])
    la = a.run(["logits"], {a.get_inputs()[0].name: x})[0]
    if not propia.exists():
        o = ort.InferenceSession(str(PODADO), providers=["CPUExecutionProvider"])
        po = o.run(["predictions"], {o.get_inputs()[0].name: x})[0]
        of = {int(r["avilist"]): int(r["salida"]) for r in leer(DATOS / "etiquetas_birdnet.csv") if r["regla"] == "nombre"}
        k = [i for i, e in enumerate(especies) if e in of]
        dif = np.abs(1 / (1 + np.exp(-la[:, k])) - po[:, [of[especies[i]] for i in k]]).max()
        print(f"contra la version oficial, en {len(k)} aves comunes: diferencia maxima {dif:.1e}")
        assert dif < 5e-3
    total, partes = partir(ruta)
    ruta.unlink()
    (WEB / "oido.json").write_text(json.dumps({
        "partes": partes, "bytes": total, "sr": 32000, "muestras": 160000, "entrada": a.get_inputs()[0].name,
        "especies": especies, "otras": otras}, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    lista = aves()
    vivas = sum(lista[e]["extinta"] == "0" for e in especies)
    print(f"oido.onnx: {total / 1e6:.0f} MB en {len(partes)} partes, {vivas} aves vivas y {len(otras)} sonidos que no son aves")


if __name__ == "__main__":
    main()
