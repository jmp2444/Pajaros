"""Lo que comparten los scripts del modelo mundial: rutas, tablas y lectura de audio."""
import csv
import ctypes
import gc
import gzip
import shutil
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
BASE = RAIZ / "modelos_base"
DATOS = RAIZ / "mundo" / "datos"
CALCULOS = RAIZ / "mundo" / "calculos"
CABECERA = {"User-Agent": "bird-song-student-project/0.2"}
SR, SEGUNDOS = 32000, 5
N = SR * SEGUNDOS


def leer(ruta):
    """Filas de un CSV. Si solo esta comprimido (.csv.gz, como las listas grandes en git), abre ese."""
    ruta = Path(ruta)
    if not ruta.exists() and ruta.with_name(ruta.name + ".gz").exists():
        ruta = ruta.with_name(ruta.name + ".gz")
    with (gzip.open if ruta.suffix == ".gz" else open)(ruta, "rt", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def escribir(ruta, filas, campos=None):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos or list(filas[0]), extrasaction="ignore")
        w.writeheader()
        w.writerows(filas)


class _Memoria(ctypes.Structure):
    _fields_ = [("largo", ctypes.c_ulong), ("uso", ctypes.c_ulong)] + [(k, ctypes.c_ulonglong) for k in (
        "total", "libre", "total_pagina", "libre_pagina", "total_virtual", "libre_virtual", "extra")]


def memoria_libre():
    """MB de memoria sin usar en el computador."""
    if sys.platform != "win32":
        return 1e9
    m = _Memoria()
    m.largo = ctypes.sizeof(m)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.libre / 2**20


@lru_cache(maxsize=1)
def aves():
    """Las 11.131 especies de AviList, en orden. La posicion en esta lista es el numero de la especie."""
    return leer(DATOS / "especies_mundo.csv")


@lru_cache(maxsize=8)
def mapa(modelo):
    """(salidas, especies): que salidas del modelo son aves y a que especie corresponde cada una."""
    f = [x for x in leer(DATOS / f"etiquetas_{modelo}.csv") if int(x["avilist"]) >= 0]
    return np.array([int(x["salida"]) for x in f]), np.array([int(x["avilist"]) for x in f])


@lru_cache(maxsize=8)
def _plan(modelo):
    """La primera salida de cada especie por un lado y las repetidas por otro."""
    salidas, especies = mapa(modelo)
    _, uno = np.unique(especies, return_index=True)
    rep = np.setdiff1d(np.arange(len(especies)), uno)
    return salidas[uno], especies[uno], list(zip(salidas[rep].tolist(), especies[rep].tolist()))


def a_especies(valores, modelo, vacio=-30.0):
    """(n, salidas del modelo) -> (n, 11131). Si varias salidas son la misma especie, gana la mayor."""
    salidas, especies, repetidas = _plan(modelo)
    sale = np.full((len(valores), len(aves())), vacio, np.float32)
    sale[:, especies] = valores[:, salidas]
    for s, e in repetidas:
        sale[:, e] = np.maximum(sale[:, e], valores[:, s])
    return sale


@lru_cache(maxsize=1)
def ffmpeg():
    ruta = shutil.which("ffmpeg")
    if not ruta:            # recien instalado con winget: las ventanas ya abiertas no lo ven en el PATH
        ruta = next((str(p) for p in (Path.home() / "AppData/Local/Microsoft/WinGet/Packages").glob(
            "Gyan.FFmpeg*/ffmpeg-*/bin/ffmpeg.exe")), None)
    if not ruta:
        raise SystemExit("Falta ffmpeg: winget install Gyan.FFmpeg")
    return ruta


class ArchivoMalo(ValueError):
    """El archivo no se puede abrir o no trae nada util. Lo demas es una falla nuestra."""


def abrir_audio(ruta, max_s=60):
    """Audio mono a 32 kHz. Abre mp3, wav, m4a, ogg, webm y lo que traiga un celular.

    Usa las librerias de ffmpeg dentro de Python (paquete av): arrancar ffmpeg.exe por cada archivo cuesta un segundo.
    """
    try:
        import av
    except ImportError:
        y = _con_programa(ruta, max_s)
    else:
        try:
            y = _con_libreria(av, ruta, max_s)
        except (av.error.FFmpegError, IndexError) as e:
            raise ArchivoMalo(f"no pude abrir el audio: {type(e).__name__}") from e
        finally:
            gc.collect(1)            # av deja 8 hilos vivos por archivo hasta que Python recoge lo que sobro
    if len(y) < SR // 2:
        raise ArchivoMalo("sin audio util")
    return np.nan_to_num(y.astype(np.float32)).copy()


def _con_libreria(av, ruta, max_s):
    partes, van = [], 0
    with av.open(str(ruta)) as c:
        a32 = av.AudioResampler(format="flt", layout="mono", rate=SR)
        try:
            for cuadro in c.decode(c.streams.audio[0]):
                for q in a32.resample(cuadro):
                    partes.append(q.to_ndarray().ravel())
                    van += partes[-1].size
                if van >= max_s * SR:
                    break
            partes += [q.to_ndarray().ravel() for q in a32.resample(None)]
        except av.error.FFmpegError:
            if not partes:                # un archivo cortado a la mitad sirve hasta donde llegue
                raise
    return np.concatenate(partes)[:max_s * SR] if partes else np.zeros(0, np.float32)


def _con_programa(ruta, max_s):
    p = subprocess.run([ffmpeg(), "-v", "error", "-t", str(max_s), "-i", str(ruta), "-ac", "1", "-ar", str(SR),
                        "-f", "f32le", "-"], capture_output=True)
    return np.frombuffer(p.stdout, np.float32)


def partir(y, salto=SEGUNDOS):
    """(tramos de 5 s tal como suenan, segundo en que empieza cada uno)"""
    if len(y) < N:
        y = np.pad(y, (0, N - len(y)))
    ini = list(range(0, len(y) - N + 1, int(salto * SR)))
    if len(y) - (ini[-1] + N) >= 2 * SR:
        ini.append(len(y) - N)
    return np.stack([y[i:i + N] for i in ini]), np.array(ini) / SR


def energia(x):
    """Que tan fuerte suena cada tramo entre 1 y 10 kHz, donde cantan casi todas las aves."""
    frec = np.fft.rfftfreq(N, 1 / SR)
    return (np.abs(np.fft.rfft(x)[:, (frec > 1000) & (frec < 10000)]) ** 2).sum(1)


def ventanas(y, maximo=6, salto=SEGUNDOS):
    """(ventanas de 5 s con el volumen emparejado, segundo en que empieza cada una). Si hay tope, las que suenan mas fuerte."""
    x, ini = partir(y, salto)
    if maximo and len(x) > maximo:
        quedan = np.sort(np.argsort(energia(x))[-maximo:])
        x, ini = x[quedan], ini[quedan]
    x = x / np.maximum(np.abs(x).max(1, keepdims=True), 1e-6) * 0.9
    return x.astype(np.float32), ini
