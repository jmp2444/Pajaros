"""Lo que hace cada evento de la pantalla. Nada de lo que falle llega a la persona como excepción:
siempre vuelve una tarjeta, con el mensaje de error si hace falta."""
import csv
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import config
import fichas as fichas_mod
import modelos
import tarjetas
from decision import alerta_para, decidir
from especies import nombre_comun

ERROR_SONIDO = "No pude leer este archivo. Prueba con un .wav, .mp3 o .m4a."
ERROR_FOTO = "No pude leer este archivo. Prueba con una foto .jpg o .png."
LEGIBLES = {".wav", ".mp3", ".flac", ".ogg"}


class Estado:
    """Lo que la app tiene cargado. recargar() vuelve a leer todo sin reiniciar."""

    def __init__(self):
        self.recargar()

    def recargar(self) -> None:
        self.config = config.leer_config()
        self.sonido = modelos.cargar_sonido()
        self.foto = modelos.cargar_foto()
        self.fichas = fichas_mod.leer_fichas()
        self.fotos = fichas_mod.leer_fotos()

    def ficha(self, cientifico: str):
        return fichas_mod.armar_ficha(cientifico, self.fichas, self.fotos)


def _a_wav_si_hace_falta(ruta: str, temporal: Path) -> str:
    """Notas de voz del celular (.m4a y otros): se pasan a WAV con ffmpeg si está instalado."""
    if Path(ruta).suffix.lower() in LEGIBLES or shutil.which("ffmpeg") is None:
        return ruta
    destino = temporal / "audio.wav"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", ruta, "-t", "60", "-ac", "1",
                    "-ar", "32000", str(destino)], check=True, timeout=60)
    return str(destino)


def _responder(estado: Estado, modelo, ruta: str, umbral: float, usa_sin_ave: bool) -> str:
    pred = modelo.predecir(ruta)
    r = decidir(pred, umbral, usa_sin_ave)
    f = estado.ficha(r.principal[0])
    alerta = alerta_para(r, f.uicn, f.uicn_provisional, estado.config["umbral_alerta"])
    return tarjetas.tarjeta(r, estado.ficha, alerta, modelo)


def analizar_sonido(estado: Estado, ruta: str | None):
    """-> (html de la tarjeta, imagen del espectrograma o None)"""
    if not ruta:
        return tarjetas.tarjeta_vacia("sonido"), None
    if not estado.sonido.real:
        estado.sonido = modelos.cargar_sonido()               # por si ya llegaron los pesos
    with tempfile.TemporaryDirectory() as tmp:
        try:
            audio = _a_wav_si_hace_falta(ruta, Path(tmp))
            html = _responder(estado, estado.sonido, audio, estado.config["umbral_sonido"], True)
        except Exception:  # noqa: BLE001
            return tarjetas.tarjeta_error(ERROR_SONIDO), None
        try:
            from espectrograma import espectrograma
            return html, espectrograma(audio)
        except Exception:  # noqa: BLE001
            return html, None


def analizar_foto(estado: Estado, ruta: str | None) -> str:
    if not ruta:
        return tarjetas.tarjeta_vacia("foto")
    if not estado.foto.real:
        estado.foto = modelos.cargar_foto()                   # por si Camilo ya dejó su modelo
    try:
        from PIL import Image
        with Image.open(ruta) as im:
            im.verify()
        return _responder(estado, estado.foto, ruta, estado.config["umbral_foto"], False)
    except Exception:  # noqa: BLE001
        return tarjetas.tarjeta_error(ERROR_FOTO)


@dataclass(frozen=True)
class Ejemplo:
    archivo: Path
    especie: str
    caso: str
    origen: str
    autor: str
    licencia: str


def leer_ejemplos(carpeta: Path = config.EJEMPLOS) -> list[Ejemplo]:
    carpeta = Path(carpeta)
    try:
        with open(carpeta / "ejemplos.csv", encoding="utf-8", newline="") as f:
            filas = list(csv.DictReader(f))
    except OSError:
        return []
    return [Ejemplo(carpeta / r["archivo"], r.get("especie", ""), r.get("caso", ""), r.get("origen", ""),
                    r.get("autor", ""), r.get("licencia", ""))
            for r in filas if r.get("archivo") and (carpeta / r["archivo"]).is_file()]


def etiqueta(e: Ejemplo) -> str:
    return f"{nombre_comun(e.especie)} · {e.origen}"
