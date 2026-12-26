"""Las capas de atencion de BirdNET+ completo, comprimidas para que quepan en un navegador.

El BirdNET+ liviano oficial contesta con una sola recta por especie sobre el promedio de los 5 segundos. El completo tiene ademas
dos bloques: para cada especie, uno escoge en que instante fijarse y el otro en que tono.

  completo = 0,4 x recta + 0,35 x bloque de los instantes + 0,25 x bloque de los tonos
  cada bloque: h = relu(fc x mapa de la red);  suma entre momentos de softmax(att x h) x (cla x h)

Las cuatro matrices (att y cla de cada bloque) son de 11.014 aves x 1.024. En 8 bits pesan 45 MB; aqui van en 4, con una escala por
fila, y pesan 23. Se probo tambien pasar cada una por un cuello de 256 numeros (12 MB): en promedio se parece, pero le baja casi un
punto justo a la especie que mas suena, y asi la atencion en vez de ayudar estorba.

Nuestra cabeza (entrenar_oido.py) ya trae la recta, corregida. Se le suma lo que el completo sabe de mas:
  s = nuestra + cuanto x peso de BirdNET x (bloques - 0,6 x recta)
La resta de la recta se dobla dentro de nuestra misma cabeza, y queda solo una suma: s = nueva cabeza + atencion x bloques.

  python mundo/atencion.py --comprimir              modelos_base/birdnet/birdnet_atento.onnx
  python mundo/atencion.py --oir valida [--hilos 6] lo que dicen los bloques en cada tramo: calculos/atencion/<id>.npy
  python mundo/atencion.py --oir examen
  python mundo/atencion.py --juntar                 escoge cuanto, con las personas que validan: de oido_base.npz a oido.npz
"""
import argparse
import json
import shutil
import time
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

import numpy as np

from comun import BASE, CALCULOS, DATOS, RAIZ, abrir_audio, leer, mapa, ventanas
from liviano import abrir_4_bits, con_4_bits, en_cuatro_bits

RECTA = 0.4                                                     # lo que pesa la recta en el completo
BLOQUES = {"h1": ("att_block", 0.35), "h2": ("att_block2", 0.25)}
COMPLETO, LIVIANO = BASE / "birdnet" / "birdnet_mundo.onnx", BASE / "zenodo" / "birdnet_fp16_pruned.onnx"
ATENTO, CARPETA = BASE / "birdnet" / "birdnet_atento.onnx", CALCULOS / "atencion"
BASE_NUESTRA = CALCULOS / "oido_base.npz"
MAPA, MAPA_LIVIANO = "/encoder/bn2/act/Mul_output_0", "silu_101"   # el mismo mapa (1.280 x 7 x 15) en los dos archivos
SALIDAS_H = {"/Transpose_1_output_0": "h1", "/Transpose_3_output_0": "h2"}


@lru_cache(maxsize=1)
def especies():
    """Las aves que BirdNET conoce, en el orden en que quedan las columnas de atencion."""
    return np.unique(mapa("birdnet_fuente")[1])


def camino_a_h():
    """(nodos, pesos) que llevan del mapa de la red a h1 y h2: vienen solo en el modelo completo."""
    import onnx

    from armar_navegador import con_prefijo, hasta
    m = onnx.load(COMPLETO)
    vector = {o for n in hasta(m, "embeddings")[0] for o in n.output}
    nodos, pesos, ya = [], {}, set()
    for h in SALIDAS_H:
        n, p = hasta(m, h)
        nodos += [x for x in n if not set(x.output) & (vector | ya)]
        ya |= {o for x in n for o in x.output}
        pesos |= {x.name: x for x in p}
    usan = {i for n in nodos for i in n.input}
    return con_prefijo(nodos, [p for k, p in pesos.items() if k in usan], "c/", {MAPA: "mapa"} | SALIDAS_H)


@lru_cache(maxsize=1)
def piezas():
    """{"h1.att": (matriz en 4 bits, escala, sesgo)...}, con las aves en el orden de especies()."""
    import onnx
    from onnx import numpy_helper

    from armar_navegador import salidas
    fuente = {i.name: i for i in onnx.load(COMPLETO).graph.initializer if i.name.startswith("att_block")}
    filas, especie, _ = salidas()                       # las mismas filas que la recta de nuestra cabeza
    salida, c = np.array(filas[:len(especie)]), {}
    assert (especies() == especie).all()
    for h, (nombre, _) in BLOQUES.items():
        for p in ("att", "cla"):
            w, b = (numpy_helper.to_array(fuente[f"{nombre}.{p}.{k}"])[salida].astype(np.float32) for k in ("weight", "bias"))
            c[f"{h}.{p}"] = *en_cuatro_bits(w[:, :, 0]), b
    return c


def bloques(donde, trozos=1):
    """(nodos, pesos) que van de h1 y h2 a lo que dicen los bloques. donde: para cada salida, su ave en el orden de especies(); -1, un ave
    que BirdNET no conoce y queda en cero. Salen partidos: "atencion.0", "atencion.1"... con unas aves cada uno. Las matrices se guardan en
    4 bits y pasan a 32 al correr, de a un trozo y no todas a la vez."""
    from onnx import helper, numpy_helper
    nodos, pesos, c = [], [], piezas()
    for nombre, v in (("menos", -10.0), ("mas", 10.0)):
        pesos.append(numpy_helper.from_array(np.float32(v), nombre + "_10"))
    pesos.append(numpy_helper.from_array(np.array([-1], np.int64), "ultimo"))
    for i, f in enumerate(np.array_split(np.asarray(donde), trozos)):
        partes = []
        for h, (_, peso) in BLOQUES.items():
            for p in ("att", "cla"):
                n = f"{h}.{p}.{i}"
                q, escala, b = (np.where((f >= 0).reshape(-1, *[1] * (x.ndim - 1)), x[f], x.dtype.type(0)) for x in c[f"{h}.{p}"])
                abre, suyos = abrir_4_bits(n + ".w", q, escala, [*q.shape, 1])
                pesos += [*suyos, numpy_helper.from_array(b, n + ".b")]
                nodos += [abre, helper.make_node("Conv", [h, n + ".w", n + ".b"], [n], kernel_shape=[1])]
            pesos.append(numpy_helper.from_array(np.float32(peso), f"{h}.peso.{i}"))
            nodos += [helper.make_node("Clip", [f"{h}.att.{i}", "menos_10", "mas_10"], [f"{h}.topado.{i}"]),
                      helper.make_node("Softmax", [f"{h}.topado.{i}"], [f"{h}.donde.{i}"], axis=-1),
                      helper.make_node("Mul", [f"{h}.donde.{i}", f"{h}.cla.{i}"], [f"{h}.dice.{i}"]),
                      helper.make_node("ReduceSum", [f"{h}.dice.{i}", "ultimo"], [f"{h}.suma.{i}"], keepdims=0),
                      helper.make_node("Mul", [f"{h}.suma.{i}", f"{h}.peso.{i}"], [f"{h}.{i}"])]
            partes.append(f"{h}.{i}")
        nodos.append(helper.make_node("Add", partes, [f"atencion.{i}"]))
    return nodos, pesos


def modelo(salidas, mas=(), sus=()):
    """El BirdNET+ liviano con el camino a h1 y h2, y encima los nodos que se le agreguen. salidas: {nombre: forma}"""
    import onnx
    from onnx import TensorProto, helper

    from armar_navegador import con_prefijo, hasta, sin_fp16
    a = sin_fp16(onnx.load(LIVIANO))
    cuerpo, pesos = con_prefijo(*hasta(a, "embeddings"), "b/", {"input": "input", MAPA_LIVIANO: "mapa", "embeddings": "embeddings"})
    n, p = camino_a_h()
    g = helper.make_graph([*cuerpo, *n, *mas], "atento", [helper.make_tensor_value_info("input", TensorProto.FLOAT, ["n", 160000])],
                          [helper.make_tensor_value_info(s, TensorProto.FLOAT, ["n", *f]) for s, f in salidas.items()], [*pesos, *p, *sus])
    m = con_4_bits(helper.make_model(g, opset_imports=a.opset_import, ir_version=a.ir_version))
    onnx.checker.check_model(m)
    return m


def armar_atento():
    """El modelo que usan la medicion y el servidor: el vector de siempre y lo que dicen los dos bloques."""
    import onnx
    mas, sus = bloques(np.arange(len(especies())))
    mas[-1].output[0] = "atencion"
    onnx.save(modelo({"embeddings": [1280], "atencion": [len(especies())]}, mas, sus), ATENTO)
    print(f"{ATENTO.name}: {ATENTO.stat().st_size / 1e6:.0f} MB. Sigue --oir: lo que se oyo con otro modelo ya no cuenta")


def revisar_carpeta():
    """Lo guardado en CARPETA tiene que ser de este modelo: lleva su huella. Si es de otro, se borra y hay que oir otra vez."""
    from decidir import huella
    marca, esta = CARPETA / "modelo.txt", huella(ATENTO)
    if CARPETA.exists() and (not marca.exists() or marca.read_text() != esta):
        shutil.rmtree(CARPETA)
    CARPETA.mkdir(exist_ok=True)
    marca.write_text(esta)


def de(quien):
    """(tramos, las aves que conoce BirdNET): lo que dicen los bloques en cada tramo de una grabacion que ya se oyo."""
    return np.load(CARPETA / f"{quien}.npy").astype(np.float32)


def oir(partes, hilos):
    """Los mismos tramos con que se mide (los de mas energia, hasta VENTANAS por grabacion) o con que se entrena (hasta 6)."""
    from bajar_sonidos import ruta_de
    from decidir import VENTANAS
    from entrenar_oido import ENTRENA, para_entrenar
    from limpieza import para_validar
    from oido import OidoLiviano
    revisar_carpeta()
    entrena = {x["id"]: x for t, p, _ in ENTRENA for x in leer(DATOS / f"{t}.csv") if x["parte"] == p and para_entrenar(x)} if "entrena" in partes else {}
    filas = dict(entrena)
    for t in ("prueba_sonido", "comunes_sonido", "prueba_no_aves", "prueba_ruido"):
        for x in leer(DATOS / f"{t}.csv"):
            valida = x["parte"] in ("ajuste", "valida") and (t.startswith("prueba_no") or t == "prueba_ruido" or para_validar(x["autor"]))
            if ("valida" in partes and valida) or ("examen" in partes and x["parte"] == "examen"):
                filas[x["id"]] = x
    listas = [x for x in filas.values() if not (CARPETA / f"{x['id']}.npy").exists() and ruta_de(x, RAIZ / "data" / "mundo_sonido").exists()]
    print(f"{len(filas)} grabaciones, faltan {len(listas)}", flush=True)
    oido, inicio, total = OidoLiviano(("birdnet",), hilos=1), time.time(), 0

    def una(x):
        try:
            v = ventanas(abrir_audio(ruta_de(x, RAIZ / "data" / "mundo_sonido")), 6 if x["id"] in entrena else VENTANAS)[0]
        except (ValueError, OSError):
            return 0
        a = np.concatenate([oido.escuchar("birdnet", v[i:i + 1])["atencion"] for i in range(len(v))])
        parcial = CARPETA / f"{x['id']}.tmp"
        with open(parcial, "wb") as f:
            np.save(f, a.astype(np.float16))
        parcial.replace(CARPETA / f"{x['id']}.npy")
        return len(v)
    with ThreadPoolExecutor(hilos) as ex:
        for k, n in enumerate(ex.map(una, listas), 1):
            total += n
            if k % 200 == 0 or k == len(listas):
                va = time.time() - inicio
                print(f"{k}/{len(listas)}, {total / va:.1f} ventanas/s, faltan {va / k * (len(listas) - k) / 60:.0f} min", flush=True)


def doblar(c, numeros, wb, bb, cuanto):
    """Nuestra cabeza sin la parte de la recta que reemplazan los bloques: s = esta + numeros["atencion"] x bloques.

    s = nuestra + cuanto x p x (bloques - (1 - RECTA) x recta), con recta = wb x vector + bb. La recta ya esta dentro de nuestra w,
    multiplicada por p, y sobre un vector que nuestra correccion movio. Al encoger w se agranda lo que mueve la correccion, y da igual."""
    p, n = numeros["peso"]["birdnet"], wb.shape[1]
    k = 1 - cuanto * (1 - RECTA)
    c = {q: v.copy() for q, v in c.items()}
    c["w"][:, :n] *= k
    c["sube"][:n] /= k
    c["b"][especies()] -= (cuanto * (1 - RECTA) * p * bb)[especies()]
    return c, numeros | {"atencion": cuanto * p, "cuanta_atencion": cuanto}


def con_cada_dosis(v, atencion, c, numeros, wb, bb, cuantas):
    """{cuanto: puntaje de cada tramo}: lo que contestaria doblar(..., cuanto), con las dos cuentas largas hechas una sola vez."""
    from decidir import puntuar
    p, n, esp = numeros["peso"]["birdnet"], wb.shape[1], especies()
    nuestra, suya = puntuar(v, c), v[:, :n] @ c["w"][:, :n].T
    sale = {}
    for q in cuantas:
        sale[q] = nuestra - q * (1 - RECTA) * suya
        sale[q][:, esp] += q * p * (atencion - (1 - RECTA) * bb[esp])
    return sale


def juntar_con_la_nuestra(cuantas=(0.0, 0.5, 0.75, 1.0, 1.25)):
    """Escoge cuanto con las dos listas que validan, sin lugar y con lugar, y guarda la cabeza final."""
    from calibrar import error
    from decidir import REDES, S, con_lugar, juntar
    from entrenar_oido import VALIDA, cabeza_birdnet
    from medir_sonido import NOMBRES, Oidas, las_de, lugares
    with np.load(BASE_NUESTRA) as z:
        entreno, numeros = z["entreno"], json.loads(str(z["numeros"]))
        c = {k: z[k] for k in z if k not in ("entreno", "numeros")}
    wb, bb = cabeza_birdnet()
    datos = []
    lugar = {k: numeros[k] for k in ("lugar_peso", "lugar_piso", "lugar_desconocida")}
    for nombre, (t, parte, carpeta) in zip(NOMBRES, VALIDA):
        o = Oidas(t, carpeta, las_de(t, parte))
        s = {q: np.zeros((len(o.filas), S), np.float16) for q in cuantas}
        for a in range(0, len(o.filas), 100):
            cuales = range(a, min(a + 100, len(o.filas)))
            at, corte = [de(o.filas[i]["id"]) for i in cuales], [0]
            for i, x in zip(cuales, at):
                assert len(o.v[i]["birdnet"]) == len(x), f"{o.filas[i]['id']}: {len(o.v[i]['birdnet'])} tramos de vector y {len(x)} de atencion"
                corte.append(corte[-1] + len(x))
            v = np.concatenate([np.concatenate([o.v[i][m].astype(np.float32) for m in REDES], 1) for i in cuales])
            for q, z in con_cada_dosis(v, np.concatenate(at), c, numeros, wb, bb, cuantas).items():
                for i, d, h in zip(cuales, corte, corte[1:]):
                    s[q][i] = juntar(z[d:h], numeros["filo"], o.fuerte[i], numeros["volumen"])
        peso = 1 / np.bincount(o.real)[o.real] if nombre == "parejo" else np.ones(len(o.filas))
        datos.append((s, lugares(o.filas), o.real, peso / peso.sum()))
        print(f"{nombre}: {len(o.filas)} grabaciones", flush=True)
    notas = {}
    for q in cuantas:
        dice, notas[q] = [], 0
        for modo in ("sin", "con"):
            p = [(con_lugar(s[q].astype(np.float32), g if modo == "con" else None, lugar), real, peso) for s, g, real, peso in datos]
            e = min(sum(error(x / t, real, peso) for x, real, peso in p) / 2 for t in (0.8, 1.0, 1.2, 1.5))
            uno = [np.average(x.argmax(1) == real, weights=peso) for x, real, peso in p]
            cinco = [np.average((np.argpartition(-x, 5, 1)[:, :5] == real[:, None]).any(1), weights=peso) for x, real, peso in p]
            dice.append(f"{modo} lugar: especie {uno[0]:.1%} (5: {cinco[0]:.1%}) comunes {uno[1]:.1%} (5: {cinco[1]:.1%}) error {e:.3f}")
            notas[q] += e
        print(f"atencion x{q:<5} {' | '.join(dice)} | suma {notas[q]:.3f}", flush=True)
    mejor = min(notas, key=notas.get)
    c, numeros = doblar(c, numeros, wb, bb, mejor)
    np.savez(CALCULOS / "oido.npz", numeros=json.dumps(numeros | {"notas_atencion": {str(k): v for k, v in notas.items()}}), entreno=entreno, **c)
    print(f"guardado oido.npz, con atencion x{mejor}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--comprimir", action="store_true")
    ap.add_argument("--oir", nargs="+", choices=("valida", "examen", "entrena"), default=[])
    ap.add_argument("--juntar", action="store_true")
    ap.add_argument("--hilos", type=int, default=6)
    args = ap.parse_args()
    if args.comprimir:
        armar_atento()
    if args.oir:
        oir(args.oir, args.hilos)
    if args.juntar:
        juntar_con_la_nuestra()


if __name__ == "__main__":
    main()
