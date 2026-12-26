"""El motor completo en este computador: BirdNET y Perch para el canto, Bio-DINO para la foto, con nuestras cabezas.

  .venv-gpu/Scripts/python mundo/servidor.py            -> http://127.0.0.1:7890/mundo/

Sirve la misma pagina de web/publico y ademas responde en api/. Nada sale de este computador: escucha solo en
127.0.0.1, no guarda los archivos que recibe y no los manda a ninguna parte.
"""
import argparse
import json
import tempfile
import threading
import traceback
from datetime import date
from pathlib import Path

import numpy as np
import uvicorn
from fastapi import FastAPI, File, Form, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from comun import RAIZ, ArchivoMalo

PUBLICO = RAIZ / "web" / "publico"
TOPE_BYTES = 80 * 1024 * 1024
app = FastAPI(title="Quien canta, aves del mundo", docs_url=None, redoc_url=None, openapi_url=None)
motores, candado = {}, threading.RLock()                   # contesta de a uno: los motores no aguantan dos pedidos a la vez


def motor(cual):
    """Los modelos se abren la primera vez que se usan."""
    with candado:
        if cual not in motores:
            from motor import MotorFoto, MotorSonido
            motores[cual] = (MotorSonido if cual == "sonido" else MotorFoto)()
        return motores[cual]


def sitio(lat, lon, fecha, puntos=""):
    """([(lat, lon), ...], fecha) si sirven; None si falta el lugar o no es valido. Un pais de la lista trae varios puntos."""
    try:
        p = [(float(la), float(lo)) for la, lo in (json.loads(puntos) if puntos else [(lat, lon)])]
    except (TypeError, ValueError):
        return None
    if not 0 < len(p) <= 50 or not all(-90 <= la <= 90 and -180 <= lo <= 180 for la, lo in p):      # nan tampoco pasa
        return None
    try:
        f = date.fromisoformat((fecha or "")[:10]).isoformat()
    except ValueError:
        f = date.today().isoformat()
    return p, f


def cuadro(caja):
    """El cuadro que escogio la persona, "x,y,lado" en fracciones de la foto; None si no movio nada o no es valido."""
    try:
        x, y, l = (float(v) for v in caja.split(","))
    except ValueError:
        return None
    return (x, y, l) if 0 <= x < 1 and 0 <= y < 1 and 0.02 <= l <= 1 else None


@app.middleware("http")
async def aislada(pedido, seguir):
    """Con estas dos cabeceras el navegador deja usar varios nucleos: cada tramo tarda cerca de la tercera parte."""
    r = await seguir(pedido)
    r.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    r.headers["Cross-Origin-Embedder-Policy"] = "credentialless"
    return r


def contestar(cual, cosa, lugar, caja):
    with candado, np.errstate(over="ignore"):
        if cual == "foto":
            return motor("foto").responder(cosa, lugar, cuadro(caja))
        with tempfile.TemporaryDirectory() as t:           # ffmpeg necesita una ruta; se borra al terminar
            ruta = Path(t) / "audio"
            ruta.write_bytes(cosa)
            return motor("sonido").responder(ruta, lugar)


async def atender(cual, archivo, lugar, caja=""):
    cosa = await archivo.read(TOPE_BYTES + 1)
    if not cosa or len(cosa) > TOPE_BYTES:
        return JSONResponse({"error": "El archivo esta vacio o pesa mas de 80 MB."}, 413)
    try:
        return await run_in_threadpool(contestar, cual, cosa, lugar, caja)      # aparte: mientras piensa, la pagina se sigue sirviendo
    except ArchivoMalo:
        return JSONResponse({"error": "No pude abrir ese archivo."}, 415)
    except Exception:
        traceback.print_exc()                              # la causa queda en esta ventana, no en la pagina
        return JSONResponse({"error": "El motor fallo con ese archivo."}, 500)


@app.get("/api/estado")
@app.get("/mundo/api/estado")
def estado():
    from motor import con_el_ojo_grande, disponible
    ojo = motores.get("foto")                              # si ya se abrio, el que de verdad quedo
    return {"motor": "completo", **disponible(), "ojo_grande": bool(ojo.grande) if ojo else con_el_ojo_grande()}


@app.post("/api/sonido")
@app.post("/mundo/api/sonido")
async def sonido(archivo: UploadFile = File(...), lat: str = Form(""), lon: str = Form(""), fecha: str = Form(""), puntos: str = Form("")):
    return await atender("sonido", archivo, sitio(lat, lon, fecha, puntos))


@app.post("/api/foto")
@app.post("/mundo/api/foto")
async def foto(archivo: UploadFile = File(...), lat: str = Form(""), lon: str = Form(""), fecha: str = Form(""), puntos: str = Form(""),
               caja: str = Form("")):
    return await atender("foto", archivo, sitio(lat, lon, fecha, puntos), caja)


@app.get("/")
def raiz():
    return RedirectResponse("/mundo/")


app.mount("/", StaticFiles(directory=PUBLICO, html=True), name="pagina")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--puerto", type=int, default=7890)
    uvicorn.run(app, host="127.0.0.1", port=ap.parse_args().puerto, log_level="warning")
