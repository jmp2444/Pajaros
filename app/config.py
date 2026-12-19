"""Rutas del repo y umbrales de la app. Los umbrales se cambian en app/config.json."""
import json
import sys
from pathlib import Path

APP = Path(__file__).resolve().parent
RAIZ = APP.parent
SRC = RAIZ / "src"
PESOS_SONIDO = RAIZ / "pesos" / "modelo.pt"
IMAGEN = RAIZ / "imagen"
RUNS = RAIZ / "runs"
RESULTADOS = RAIZ / "resultados"
FOTOS = APP / "fotos"
EJEMPLOS = APP / "ejemplos"
FONDOS = APP / "fondos"
FICHAS = APP / "fichas.json"
CONFIG = APP / "config.json"
HACKATON_MD = APP / "hackaton.md"
HACKATON_DIR = APP / "hackaton"

POR_DEFECTO = {
    "umbral_sonido": 0.40,
    "umbral_foto": 0.40,
    "umbral_alerta": 0.60,
    "modelo_principal": "R1-ajuste-ruido",
}
UMBRALES = ("umbral_sonido", "umbral_foto", "umbral_alerta")


def leer_config(ruta: Path = CONFIG) -> dict:
    """Valores del archivo sobre los de por defecto. Un umbral es provisional si el
    archivo no lo trae o lo lista en "provisional". Un archivo roto da los de por defecto."""
    try:
        datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
        if not isinstance(datos, dict):
            datos = {}
    except (OSError, ValueError):
        datos = {}
    c = {**POR_DEFECTO, **{k: v for k, v in datos.items() if k in POR_DEFECTO}}
    listados = set(datos.get("provisional", [])) if isinstance(datos.get("provisional"), list) else set()
    c["provisional"] = {k for k in UMBRALES if k not in datos or k in listados}
    return c


def preparar_rutas() -> None:
    """Deja importar src/ (audio.py, predecir.py) una sola vez."""
    for p in (str(SRC), str(RAIZ)):
        if p not in sys.path:
            sys.path.insert(0, p)
