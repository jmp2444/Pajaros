"""El motor completo en este computador: BirdNET + Perch para el canto, BioCLIP 2.5 + Bio-DINO para la foto.

  .venv-gpu/Scripts/python mundo/servidor.py            -> http://127.0.0.1:7890/mundo/

Sirve la misma pagina de web/publico y ademas responde en api/. Nada sale de este computador: escucha solo en
127.0.0.1, no guarda los archivos que recibe y no los manda a ninguna parte.
"""
import argparse
import math
import tempfile
import threading
from datetime import date
from pathlib import Path

import numpy as np
import uvicorn
from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from comun import RAIZ

PUBLICO = RAIZ / "web" / "publico"
TOPE_BYTES = 80 * 1024 * 1024
app = FastAPI(title="Quien canta, aves del mundo", docs_url=None, redoc_url=None, openapi_url=None)
motores, candado = {}, threading.Lock()


def motor(cual):
    """Los modelos se abren la primera vez que se usan."""
    with candado:
        if cual not in motores:
            from motor import MotorFoto, MotorSonido
            motores[cual] = (MotorSonido if cual == "sonido" else MotorFoto)()
        return motores[cual]


def sitio(lat, lon, fecha):
    """(lat, lon, fecha) si sirven; None si falta el lugar o no es valido."""
    try:
        la, lo = float(lat), float(lon)
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(la) and math.isfinite(lo) and -90 <= la <= 90 and -180 <= lo <= 180):
        return None
    try:
        f = date.fromisoformat((fecha or "")[:10]).isoformat()
    except ValueError:
        f = date.today().isoformat()
    return la, lo, f


async def atender(cual, archivo, lat, lon, fecha):
    cosa = await archivo.read(TOPE_BYTES + 1)
    if not cosa or len(cosa) > TOPE_BYTES:
        return JSONResponse({"error": "El archivo esta vacio o pesa mas de 80 MB."}, 413)
    try:
        if cual == "foto":
            return motor("foto").responder(cosa, sitio(lat, lon, fecha))
        with tempfile.TemporaryDirectory() as t:           # ffmpeg necesita una ruta; se borra al terminar
            ruta = Path(t) / "audio"
            ruta.write_bytes(cosa)
            return motor("sonido").responder(ruta, sitio(lat, lon, fecha))
    except (ValueError, OSError, SyntaxError):
        return JSONResponse({"error": "No pude abrir ese archivo."}, 415)


@app.get("/api/estado")
@app.get("/mundo/api/estado")
def estado():
    from motor import disponible
    return {"motor": "completo", **disponible()}


@app.post("/api/sonido")
@app.post("/mundo/api/sonido")
async def sonido(archivo: UploadFile = File(...), lat: str = Form(""), lon: str = Form(""), fecha: str = Form("")):
    return await atender("sonido", archivo, lat, lon, fecha)


@app.post("/api/foto")
@app.post("/mundo/api/foto")
async def foto(archivo: UploadFile = File(...), lat: str = Form(""), lon: str = Form(""), fecha: str = Form("")):
    return await atender("foto", archivo, lat, lon, fecha)


@app.get("/")
def raiz():
    return RedirectResponse("/mundo/")


app.mount("/", StaticFiles(directory=PUBLICO, html=True), name="pagina")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--puerto", type=int, default=7890)
    np.seterr(over="ignore")
    uvicorn.run(app, host="127.0.0.1", port=ap.parse_args().puerto, log_level="warning")
