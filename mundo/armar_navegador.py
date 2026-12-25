"""Arma el oido que corre en el navegador: una o dos redes livianas y encima nuestra cabeza, en un solo archivo.

  BirdNET liviano (podado oficial, 43 MB)  -> vector de 1.280 numeros --+
                                                                         +--> una salida por especie, y al final
  Perch 2 (solo el vector, 25 MB)          -> vector de 1.536 numeros --+     lo que no es un ave
  (solo si la cabeza es "doble")

La cabeza es la que entrena mundo/entrenar_oido.py; si todavia no existe, la original de BirdNET. Los pesos grandes
se guardan en 8 bits con una escala por fila, y se comprueba que la respuesta sea la misma.

Deja en web/publico/mundo/: oido.onnx en partes de menos de 25 MB (limite de Cloudflare) y oido.json.
Uso: python mundo/armar_navegador.py [doble | navegador | original] [--salida carpeta]
"""
import argparse
import json
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
from onnx import TensorProto, helper, numpy_helper

from comun import BASE, CALCULOS, DATOS, RAIZ, abrir_audio, aves, leer, ventanas
from decidir import S, cabeza, conoce
from liviano import a_fp16, a_int8, peso_mb

PODADO = BASE / "zenodo" / "birdnet_fp16_pruned.onnx"
FUENTE = BASE / "zenodo" / "x_source_checkpoint" / "BiophonyNET_26.10.1.onnx"
PERCH = BASE / "perch" / "vector_fp32.onnx"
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


def guardar_original():
    """La cabeza original de BirdNET, ordenada por especie: es el punto de partida de la nuestra."""
    filas, especies, _ = salidas()
    fuente = {i.name: i for i in onnx.load(FUENTE).graph.initializer if i.name.startswith("head.")}
    w = numpy_helper.to_array(fuente["head.weight"])[filas].astype(np.float16)
    b = numpy_helper.to_array(fuente["head.bias"])[filas].astype(np.float32)
    n = len(especies)
    np.savez(CALCULOS / "cabeza_original.npz", w=w[:n], b=b[:n], especies=np.array(especies), w_otras=w[n:], b_otras=b[n:])


def nuestra(nombre):
    """(especies, piezas de la cabeza que va al navegador): w, b, w_otras, b_otras y, si tiene adaptador, baja, baja_b y v."""
    with np.load(CALCULOS / "cabeza_original.npz") as z:
        o = {k: z[k] for k in z}
    if nombre == "original":
        return o["especies"], {k: o[k].astype(np.float32) for k in ("w", "b", "w_otras", "b_otras")}
    c = cabeza(nombre)
    # quedan las que ya conocia BirdNET, las que copia de Perch y las que aprendio de la escuela
    sirve = np.flatnonzero(c["conocia"] | conoce("perch") & (nombre == "doble") | (np.abs(c["w"]).max(1) > 1e-3))
    return sirve, {k: c[k][sirve] if k in ("w", "b", "v") else c[k] for k in ("w", "b", "v", "baja", "baja_b", "w_otras", "b_otras") if k in c}


def sin_fp16(m):
    """Los pesos guardados en 16 bits vuelven a 32 y se quitan sus conversiones."""
    ini = {i.name: k for k, i in enumerate(m.graph.initializer)}
    cambia, quedan = {}, []
    for n in m.graph.node:
        k = ini.get(n.input[0]) if n.op_type == "Cast" else None
        if k is not None and m.graph.initializer[k].data_type == TensorProto.FLOAT16:
            cambia[k] = n.output[0]
        else:
            quedan.append(n)
    for k, nombre in cambia.items():
        m.graph.initializer[k].CopyFrom(numpy_helper.from_array(numpy_helper.to_array(m.graph.initializer[k]).astype(np.float32), nombre))
    del m.graph.node[:]
    m.graph.node.extend(quedan)
    return m


def hasta(m, salida):
    """Deja solo lo que hace falta para esa salida."""
    de = {o: n for n in m.graph.node for o in n.output}
    pila, vistos, sirven = [salida], set(), set()
    while pila:
        x = pila.pop()
        if x not in vistos:
            vistos.add(x)
            if x in de:
                sirven.add(id(de[x]))
                pila += [i for i in de[x].input if i]
    return [n for n in m.graph.node if id(n) in sirven], [i for i in m.graph.initializer if i.name in vistos]


def con_prefijo(nodos, pesos, prefijo, cambios):
    nombre = lambda x: cambios.get(x, prefijo + x) if x else x
    nuevos = []
    for n in nodos:
        q = helper.make_node(n.op_type, [nombre(x) for x in n.input], [nombre(x) for x in n.output], name=prefijo + n.name, domain=n.domain)
        q.attribute.extend(n.attribute)
        nuevos.append(q)
    for p in pesos:
        p.name = nombre(p.name)
    return nuevos, pesos


def armar(nombre):
    especies, c = nuestra(nombre)
    a = sin_fp16(onnx.load(PODADO))
    nodos, pesos = con_prefijo(*hasta(a, "embeddings"), "b/", {"input": "audio"})
    vector = "b/embeddings"
    if c["w"].shape[1] > 1280:
        n, p = con_prefijo(*hasta(onnx.load(PERCH), "embedding"), "p/", {"inputs": "audio"})
        nodos, pesos, vector = nodos + n, pesos + p, "vector"
        nodos.append(helper.make_node("Concat", ["b/embeddings", "p/embedding"], [vector], axis=1))
    pesos += [numpy_helper.from_array(np.ascontiguousarray(x, np.float32), f"cabeza.{k}") for k, x in c.items()]
    recta = lambda x, w, b, sale: helper.make_node("Gemm", [x, f"cabeza.{w}", f"cabeza.{b}"], [sale], transB=1)
    nodos += [recta("b/embeddings", "w_otras", "b_otras", "otras"), recta(vector, "w", "b", "aves.propia")]
    aves_ = "aves.propia"
    if "v" in c:
        nodos += [recta(vector, "baja", "baja_b", "medio"), helper.make_node("Sigmoid", ["medio"], ["puerta"]),
                  helper.make_node("Mul", ["medio", "puerta"], ["silu"]),
                  helper.make_node("Gemm", ["silu", "cabeza.v", "aves.propia"], ["aves"], transB=1)]
        aves_ = "aves"
    nodos.append(helper.make_node("Concat", [aves_, "otras"], ["logits"], axis=1))
    g = helper.make_graph(nodos, "oido", [helper.make_tensor_value_info("audio", TensorProto.FLOAT, ["n", 160000])],
                          [helper.make_tensor_value_info("logits", TensorProto.FLOAT, ["n", len(especies) + len(c["w_otras"])])], pesos)
    m = helper.make_model(g, opset_imports=a.opset_import, ir_version=a.ir_version)
    onnx.checker.check_model(m)
    return m, especies


def partir(ruta):
    b = ruta.read_bytes()
    for p in ruta.parent.glob(ruta.name + ".*"):
        p.unlink()
    partes = [b[i:i + PARTE] for i in range(0, len(b), PARTE)]
    for i, p in enumerate(partes):
        (ruta.parent / f"{ruta.name}.{i}").write_bytes(p)
    return len(b), [f"{ruta.name}.{i}" for i in range(len(partes))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("nombre", nargs="?", default="doble", choices=["doble", "navegador", "original"])
    ap.add_argument("--salida", type=Path, default=WEB)
    args = ap.parse_args()
    guardar_original()
    m, especies = armar(args.nombre)
    args.salida.mkdir(parents=True, exist_ok=True)
    ruta, entero = args.salida / "oido.onnx", args.salida / "oido_32.onnx"
    onnx.save(m, entero)
    onnx.save(a_fp16(a_int8(m)), ruta)
    x = np.concatenate([ventanas(abrir_audio(a), 2)[0] for a in sorted((RAIZ / "data" / "para_probar").iterdir())[:8]])
    corre = lambda r: (lambda s: np.concatenate([s.run(None, {"audio": x[i:i + 1]})[0] for i in range(len(x))]))(
        ort.InferenceSession(str(r), providers=["CPUExecutionProvider"]))
    uno, dos = corre(entero), corre(ruta)
    n = len(especies)
    k = np.argsort(-uno[:, :n], 1)[:, :5]
    print(f"8 bits contra 32 bits en {len(x)} ventanas: misma primera respuesta en {(uno[:, :n].argmax(1) == dos[:, :n].argmax(1)).mean():.0%}, "
          f"diferencia media en los cinco mejores {np.abs(np.take_along_axis(uno, k, 1) - np.take_along_axis(dos, k, 1)).mean():.3f}")
    entero.unlink()
    total, partes = partir(ruta)
    ruta.unlink()
    (args.salida / "oido.json").write_text(json.dumps({
        "partes": partes, "bytes": total, "sr": 32000, "muestras": 160000, "entrada": "audio", "cabeza": args.nombre,
        "especies": [int(e) for e in especies], "otras": salidas()[2]}, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    lista = aves()
    print(f"oido.onnx: {total / 1e6:.0f} MB en {len(partes)} partes, {sum(lista[e]['extinta'] == '0' for e in especies)} aves vivas de {S}")


if __name__ == "__main__":
    main()
