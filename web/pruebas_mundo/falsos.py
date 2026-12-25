"""Arma en web/pruebas_mundo/falsos/ lo que usan las pruebas: audios, fotos y un modelo de foto de mentira.

El modelo falso mira 9 zonas de la foto (3 x 3) y sus 3 colores. Cada especie tiene su propio dibujo de colores,
simetrico de izquierda a derecha, asi que se sabe de antemano que especie debe salir de cada imagen. Su ultima salida,
"ave", es alta si la foto tiene colores fuertes y baja si es gris: con eso se prueba "eso no parece un ave". Otra salida,
"mapa", dice lo mismo de cada pedazo de 14 pixeles: con eso se prueba que el cuadro se acerque solo al ave.
Nada de esto se sube: son audios de ESC-50 (CC BY-NC) y fotos de otras personas.

Uso: python web/pruebas_mundo/falsos.py
     python web/pruebas_mundo/falsos.py real    en falsos/real/ deja la red de fotos de verdad. Si nuestra cabeza todavia no
                                                existe, la pone al azar: sirve para medir tiempo, memoria y recorte
"""
import csv
import io
import json
import subprocess
import sys
import wave
import zipfile
from pathlib import Path

import numpy as np
import onnx
import onnxruntime
from onnx import TensorProto, helper, numpy_helper
from PIL import Image

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent
SALE = AQUI / "falsos"
CANTOS = RAIZ / "web" / "publico" / "cantos"
sys.path[:0] = [str(RAIZ / "mundo"), str(RAIZ / "web")]
from comun import aves, ffmpeg  # noqa: E402
from construir_mundo import foto_fija  # noqa: E402
from decidir import que_tan_comun  # noqa: E402

LADO, ESPECIES = 252, 9000
CONTRATO = {"entrada": "foto", "lado": LADO, "media": [.5] * 3, "desv": [.5] * 3, "rejilla": 18, "peso_recorte": 0.666667}


# ---------- modelo de foto
def dibujos():
    """(ESPECIES, 3 filas, 2 columnas, 3 colores) con 1 y -1, todos distintos. La columna 0 se repite al otro lado."""
    k = np.random.default_rng(7).permutation(2**18)[:ESPECIES]
    return (k[:, None] >> np.arange(18) & 1).reshape(-1, 3, 2, 3) * 2 - 1


def comunes(especies):
    return [round(float(v), 2) for v in que_tan_comun()[especies]]


def ojo():
    d, especies = dibujos(), sorted(np.random.default_rng(3).permutation(len(aves()))[:ESPECIES].tolist())
    completo = d[:, :, [0, 1, 0]].transpose(3, 1, 2, 0).reshape(27, ESPECIES).astype(np.float32)      # colores, filas, columnas
    red = helper.make_model(helper.make_graph([
        helper.make_node("AveragePool", ["foto"], ["zonas"], kernel_shape=[84, 84], strides=[84, 84]),
        helper.make_node("Flatten", ["zonas"], ["plano"]),
        helper.make_node("MatMul", ["plano", "dibujos"], ["especies"]),
        helper.make_node("Abs", ["plano"], ["fuerza"]),
        helper.make_node("Gemm", ["fuerza", "pesos_ave", "base_ave"], ["ave"]),
        helper.make_node("Concat", ["especies", "ave"], ["logits"], axis=1),
        helper.make_node("Abs", ["foto"], ["color"]),
        helper.make_node("AveragePool", ["color"], ["pedazos"], kernel_shape=[14, 14], strides=[14, 14]),
        helper.make_node("ReduceMean", ["pedazos"], ["cuanto"], axes=[1], keepdims=0),
        helper.make_node("Mul", ["cuanto", "doce"], ["alto"]),
        helper.make_node("Sub", ["alto", "seis"], ["z"]),
        helper.make_node("Sigmoid", ["z"], ["mapa"]),
    ], "ojo_falso", [helper.make_tensor_value_info("foto", TensorProto.FLOAT, ["n", 3, LADO, LADO])],
        [helper.make_tensor_value_info("logits", TensorProto.FLOAT, ["n", ESPECIES + 1]),
         helper.make_tensor_value_info("mapa", TensorProto.FLOAT, ["n", LADO // 14, LADO // 14])],
        [numpy_helper.from_array(completo, "dibujos"), numpy_helper.from_array(np.full((27, 1), 20 / 27, np.float32), "pesos_ave"),
         numpy_helper.from_array(np.array([-2], np.float32), "base_ave"),
         numpy_helper.from_array(np.float32(12), "doce"), numpy_helper.from_array(np.float32(6), "seis")]), opset_imports=[helper.make_opsetid("", 17)], ir_version=9)
    onnx.checker.check_model(red)
    b = red.SerializeToString()
    mitad = len(b) // 2
    (SALE / "ojo.onnx.0").write_bytes(b[:mitad])
    (SALE / "ojo.onnx.1").write_bytes(b[mitad:])
    s = onnxruntime.InferenceSession(b, providers=["CPUExecutionProvider"])
    sal = s.run(["logits"], {"foto": foto_fija(LADO)})[0][0]
    k = np.linspace(0, ESPECIES, 40).astype(int).tolist()
    (SALE / "ojo.json").write_text(json.dumps({"partes": ["ojo.onnx.0", "ojo.onnx.1"], "bytes": len(b), **CONTRATO, "especies": especies, "comun": comunes(especies),
                                               "control": {"salidas": k, "logits": [float(sal[i]) for i in k]}}))
    return d, especies


def ojo_real():
    import armar_ojo
    import construir_mundo
    destino = SALE / "real"
    destino.mkdir(exist_ok=True)
    if not (RAIZ / "mundo" / "calculos" / "ojo.npz").exists():
        n, al = 10900, lambda ancho, *forma, azar=np.random.default_rng(1): azar.normal(0, ancho, forma).astype(np.float32)
        c = {"w": al(3, n, 1024), "b": np.zeros(n, np.float32), "especies": np.arange(n), "w_ave": al(1, 1024), "b_ave": np.zeros(1, np.float32),
             "baja": al(1, 1024, 1024), "baja_b": al(1, 1024), "sube": al(0.001, 1024, 1024)}
        armar_ojo.cabeza_foto = lambda: c
    m, c = armar_ojo.armar()
    ruta = destino / "ojo.onnx"
    onnx.save(armar_ojo.a_fp16(armar_ojo.a_int8(m)), ruta)
    total, partes = armar_ojo.partir(ruta)
    ruta.unlink()
    (destino / "ojo.json").write_text(json.dumps({"partes": partes, "bytes": total, **CONTRATO, "especies": [int(e) for e in c["especies"]],
                                                  "comun": comunes(c["especies"])}))
    construir_mundo.PUB = destino                                           # el control se arma igual que el de la pagina
    construir_mundo.control("ojo")


def pintar(dibujo, lado):
    """La imagen de colores que corresponde a una especie."""
    zonas = ((dibujo[:, [0, 1, 0]] + 1) * 127.5).astype(np.uint8)
    return Image.fromarray(zonas).resize((lado, lado), Image.NEAREST)


def fotos(d, especies):
    k = [100, 200, 300, 400]
    # 1. la especie llena la foto. 2. chiquita y a un lado: hay que acercar. 3. girada, con la rotacion en EXIF. 4. muy grande
    pintar(d[k[0]], 900).save(SALE / "llena.png")
    fondo = Image.new("RGB", (1600, 1200), (128, 128, 128))
    fondo.paste(pintar(d[k[1]], 300), (1120, 180))
    fondo.save(SALE / "chiquita.png")
    ancha = Image.new("RGB", (1200, 900), (128, 128, 128))
    ancha.paste(pintar(d[k[2]], 900), (150, 0))
    exif = Image.Exif()
    exif[0x0112] = 6                                          # "girala 90 grados a la derecha para verla"
    ancha.rotate(90, expand=True).save(SALE / "girada.jpg", quality=92, exif=exif)
    pintar(d[k[3]], 5400).save(SALE / "enorme.jpg", quality=88)
    # la primera otra vez, con donde y cuando se tomo guardado adentro, como hacen los celulares; y otra solo con la fecha
    for nombre, donde in (("sidney", {1: "S", 2: (33.0, 52.0, 7.68), 3: "E", 4: (151.0, 12.0, 33.48)}), ("con_fecha", {})):
        exif = Image.Exif()
        exif.get_ifd(0x8825).update(donde)
        exif.get_ifd(0x8769)[0x9003] = "2019:11:30 06:00:00"
        pintar(d[k[0]], 900).save(SALE / f"{nombre}.jpg", quality=92, exif=exif)
    Image.new("RGB", (800, 600), (128, 128, 128)).save(SALE / "gris.png")                # nada: no parece un ave
    (SALE / "rota.jpg").write_bytes(b"esto no es una foto" * 50)
    real = next((RAIZ / "data" / "fotos" / "Zonotrichia_capensis").glob("*.jpg"))
    Image.open(real).convert("RGB").save(SALE / "ave_real.jpg", quality=92)
    return {n: especies[i] for n, i in zip(("llena", "chiquita", "girada", "enorme"), k)}


# ---------- audios
def wav(nombre, y, sr=32000):
    with wave.open(str(SALE / nombre), "wb") as f:
        f.setnchannels(1), f.setsampwidth(2), f.setframerate(sr)
        f.writeframes((np.clip(y, -1, 1) * 32767).astype("<i2").tobytes())


def convertir(*args):
    subprocess.run([ffmpeg(), "-v", "error", "-y", *map(str, args)], check=True)


def audios():
    azar = np.random.default_rng(5)
    wav("silencio.wav", np.zeros(32000 * 8))
    wav("corto.wav", 0.5 * np.sin(np.arange(9000) / 3))
    (SALE / "no_es_audio.mp3").write_bytes(b"hola, no soy un audio " * 200)
    with zipfile.ZipFile(RAIZ / "data" / "ruido" / "esc50.zip") as z:
        filas = list(csv.DictReader(io.TextIOWrapper(z.open("ESC-50-master/meta/esc50.csv"), "utf-8")))
        for clase in ("dog", "frog", "crickets", "insects", "cat", "cow", "engine", "chainsaw", "siren", "rain", "wind", "laughing", "footsteps"):
            n = next(f["filename"] for f in filas if f["category"] == clase)
            (SALE / f"esc_{clase}.wav").write_bytes(z.read(f"ESC-50-master/audio/{n}"))
    cantos = [CANTOS / f"canto{i}.mp3" for i in range(1, 7)]
    wav("pausa.wav", 0.002 * azar.standard_normal(32000 * 10))
    # los seis cantos con pausas, dos veces: 5 minutos y 12 segundos
    pistas = [p for c in cantos * 2 for p in (c, SALE / "pausa.wav")]
    entra = [x for p in pistas for x in ("-i", p)]
    union = "".join(f"[{i}:a]aresample=32000,aformat=channel_layouts=mono[a{i}];" for i in range(len(pistas)))
    union += "".join(f"[a{i}]" for i in range(len(pistas))) + f"concat=n={len(pistas)}:v=0:a=1"
    convertir(*entra, "-filter_complex", union, "-b:a", "96k", SALE / "largo.mp3")
    convertir("-stream_loop", 1, "-i", SALE / "largo.mp3", "-t", 420, "-b:a", "64k", SALE / "siete_minutos.mp3")
    convertir("-f", "lavfi", "-i", "anoisesrc=d=1500:a=0.05:r=16000", "-b:a", "24k", SALE / "veinticinco_minutos.mp3")
    convertir("-f", "lavfi", "-i", "color=c=green:s=320x240:r=10", "-i", cantos[3], "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
              "-c:a", "aac", SALE / "video.mp4")
    convertir("-i", cantos[2], "-c:a", "aac", SALE / "canto3.m4a")
    convertir("-i", cantos[5], "-ac", 1, "-ar", 48000, SALE / "microfono.wav")


if __name__ == "__main__":
    SALE.mkdir(exist_ok=True)
    if "real" in sys.argv:
        sys.exit(ojo_real())
    clave = fotos(*ojo())
    (SALE / "clave.json").write_text(json.dumps(clave))
    audios()
    print("falsos listos:", {n: aves()[i]["nombre_cientifico"] for n, i in clave.items()})
