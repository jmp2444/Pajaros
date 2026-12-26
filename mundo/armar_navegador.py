"""Arma el oido que corre en el navegador: dos redes livianas y encima nuestra cabeza, en un solo archivo.

  BirdNET liviano (podado oficial, 43 MB)  -> vector de 1.280 numeros --+
    y sus bloques de atencion (25 MB)      -> un numero por especie   --+--> una salida por especie, y al final
  Perch 2 (solo el vector, 25 MB)          -> vector de 1.536 numeros --+     lo que no es un ave

La cabeza es la que entrena mundo/entrenar_oido.py y los bloques salen de mundo/atencion.py. Los bloques y el corrector de la cabeza van en
4 bits; las redes y la recta de cada especie, en 8, con una escala por fila. Al final se comprueba que la respuesta sea la misma.

Deja en web/publico/mundo/: oido.onnx en partes de menos de 25 MB (limite de Cloudflare) y oido.json.
Uso: python mundo/armar_navegador.py [--salida carpeta]
     python mundo/armar_navegador.py --original       solo saca la cabeza original de BirdNET, que usa el entrenamiento
"""
import argparse
import json
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
from onnx import TensorProto, helper, numpy_helper

import atencion
from comun import BASE, CALCULOS, DATOS, RAIZ, abrir_audio, aves, leer, ventanas
from decidir import CABEZA_SONIDO, S, cabeza, conoce, huella
from liviano import a_fp16, a_int4, a_int8, con_4_bits

PODADO = BASE / "zenodo" / "birdnet_fp16_pruned.onnx"
FUENTE = BASE / "zenodo" / "x_source_checkpoint" / "BiophonyNET_26.10.1.onnx"
PERCH = BASE / "perch" / "vector_fp32.onnx"
WEB = RAIZ / "web" / "publico" / "mundo"
PARTE = 24 * 1024 * 1024
TROZOS = 8                  # la cabeza va partida: al correr, sus pesos pasan de 8 a 32 bits de a un trozo y no todos a la vez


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
    filas, especies, otras = salidas()
    fuente = {i.name: i for i in onnx.load(FUENTE).graph.initializer if i.name.startswith("head.")}
    w = numpy_helper.to_array(fuente["head.weight"])[filas].astype(np.float16)
    b = numpy_helper.to_array(fuente["head.bias"])[filas].astype(np.float32)
    n = len(especies)
    np.savez(CALCULOS / "cabeza_original.npz", w=w[:n], b=b[:n], especies=np.array(especies), w_otras=w[n:], b_otras=b[n:], otras=np.array(otras))


def nuestra():
    """(especies que conoce alguna de las dos redes, piezas de la cabeza)"""
    c, sirve = cabeza(), np.flatnonzero(conoce("birdnet") | conoce("perch"))
    return sirve, {k: c[k][sirve] if k in ("w", "b") else c[k] for k in ("w", "b", "baja", "baja_b", "sube", "w_otras", "b_otras")} | {
        "atencion": c.get("atencion", 0)}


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


def armar():
    especies, c = nuestra()
    a = sin_fp16(onnx.load(PODADO))
    nodos, pesos = con_prefijo(*hasta(a, "embeddings"), "b/", {"input": "audio", atencion.MAPA_LIVIANO: "mapa"})
    atento = c.pop("atencion")
    if atento:
        donde = np.where(np.isin(especies, atencion.especies()), np.searchsorted(atencion.especies(), especies), -1)
        for n, p in (atencion.camino_a_h(), atencion.bloques(donde, TROZOS)):
            nodos, pesos = nodos + n, pesos + p
        pesos.append(numpy_helper.from_array(np.float32(atento), "cabeza.atencion"))
    n, p = con_prefijo(*hasta(onnx.load(PERCH), "embedding"), "p/", {"inputs": "audio"})
    partida = {f"{k}.{i}": x for k in ("w", "b") for i, x in enumerate(np.array_split(c.pop(k), TROZOS))}
    pesos += p + [numpy_helper.from_array(np.ascontiguousarray(x, np.float32), f"cabeza.{k}") for k, x in (c | partida).items()]
    recta = lambda x, w, b, sale: helper.make_node("Gemm", [x, w, b], [sale], transB=1)
    nodos += n + [
        helper.make_node("Concat", ["b/embeddings", "p/embedding"], ["vector"], axis=1),
        recta("vector", "cabeza.baja", "cabeza.baja_b", "medio"),
        helper.make_node("Sigmoid", ["medio"], ["puerta"]),
        helper.make_node("Mul", ["medio", "puerta"], ["silu"]),
        recta("silu", "cabeza.sube", "vector", "movido"),
        *[recta("movido", f"cabeza.w.{i}", f"cabeza.b.{i}", f"rectas.{i}" if atento else f"aves.{i}") for i in range(TROZOS)],
        *[x for i in range(TROZOS if atento else 0) for x in (helper.make_node("Mul", [f"atencion.{i}", "cabeza.atencion"], [f"atenta.{i}"]),
                                                             helper.make_node("Add", [f"rectas.{i}", f"atenta.{i}"], [f"aves.{i}"]))],
        recta("b/embeddings", "cabeza.w_otras", "cabeza.b_otras", "otras"),
        helper.make_node("Concat", [*(f"aves.{i}" for i in range(TROZOS)), "otras"], ["logits"], axis=1)]
    g = helper.make_graph(nodos, "oido", [helper.make_tensor_value_info("audio", TensorProto.FLOAT, ["n", 160000])],
                          [helper.make_tensor_value_info("logits", TensorProto.FLOAT, ["n", len(especies) + len(c["w_otras"])])], pesos)
    m = con_4_bits(helper.make_model(g, opset_imports=a.opset_import, ir_version=a.ir_version))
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
    ap.add_argument("--original", action="store_true")
    ap.add_argument("--salida", type=Path, default=WEB)
    args = ap.parse_args()
    guardar_original()
    if args.original:
        return
    m, especies = armar()
    args.salida.mkdir(parents=True, exist_ok=True)
    ruta, entero = args.salida / "oido.onnx", args.salida / "oido_32.onnx"
    onnx.save(m, entero)
    # la recta de cada especie en 4 bits pierde 0,7 puntos: ahi unas columnas pesan mucho mas que otras. El corrector no pierde nada
    onnx.save(a_fp16(a_int8(a_int4(m, ("cabeza.baja", "cabeza.sube")))), ruta)
    x = np.concatenate([ventanas(abrir_audio(a), 2)[0] for a in sorted((RAIZ / "data" / "para_probar").iterdir())[:8]])
    corre = lambda r: (lambda s: np.concatenate([s.run(None, {"audio": x[i:i + 1]})[0] for i in range(len(x))]))(
        ort.InferenceSession(str(r), providers=["CPUExecutionProvider"]))
    uno, dos = corre(entero), corre(ruta)
    n = len(especies)
    k = np.argsort(-uno[:, :n], 1)[:, :5]
    print(f"el de la pagina contra 32 bits en {len(x)} ventanas: misma primera respuesta en {(uno[:, :n].argmax(1) == dos[:, :n].argmax(1)).mean():.0%}, "
          f"diferencia media en los cinco mejores {np.abs(np.take_along_axis(uno, k, 1) - np.take_along_axis(dos, k, 1)).mean():.3f}")
    entero.unlink()
    total, partes = partir(ruta)
    ruta.unlink()
    (args.salida / "oido.json").write_text(json.dumps({
        "cabeza": huella(CABEZA_SONIDO), "partes": partes, "bytes": total, "sr": 32000, "muestras": 160000, "entrada": "audio",
        "especies": [int(e) for e in especies], "otras": salidas()[2]}, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    lista = aves()
    print(f"oido.onnx: {total / 1e6:.0f} MB en {len(partes)} partes, {sum(lista[e]['extinta'] == '0' for e in especies)} aves vivas de {S}")


if __name__ == "__main__":
    main()
