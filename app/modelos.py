"""Carga los modelos del equipo. Si falta uno o falla, usa uno de prueba y lo dice."""
import hashlib
import importlib.util
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np

import config
from especies import AVES, SIN_AVE

AVISO = "MODELO DE PRUEBA"


@dataclass
class Modelo:
    tipo: str                                    # "sonido" o "foto"
    real: bool
    detalle: str
    predecir: Callable[[str], list]              # ruta -> [(nombre_cientifico, prob)] de mayor a menor


def prediccion_de_prueba(ruta: str, especies: list[str]) -> list[tuple[str, float]]:
    """Respuesta falsa pero estable: el mismo archivo da siempre lo mismo."""
    try:
        semilla = Path(ruta).read_bytes()
    except OSError:
        semilla = str(ruta).encode()
    rng = np.random.default_rng(int(hashlib.sha1(semilla).hexdigest()[:8], 16))
    p = rng.dirichlet(np.full(len(especies), 0.3))
    orden = np.argsort(-p)
    return [(especies[i], float(p[i])) for i in orden]


def _de_prueba(tipo: str, especies: list[str], causa: str) -> Modelo:
    return Modelo(tipo, False, f"{AVISO}: {causa}", lambda ruta: prediccion_de_prueba(ruta, especies))


def cargar_sonido(pesos: Path = config.PESOS_SONIDO) -> Modelo:
    salidas = AVES + [SIN_AVE]
    pesos = Path(pesos)
    if not pesos.exists():
        return _de_prueba("sonido", salidas, f"no está {pesos.name}")
    try:
        config.preparar_rutas()
        import torch
        from predecir import abrir, predecir

        _, especies, _ = abrir(pesos)                      # carga ahora: el primer audio no espera
        red = torch.load(pesos, map_location="cpu", weights_only=True)["red"]
        return Modelo("sonido", True, f"{red} · {len(especies)} salidas · pesos/{pesos.name}",
                      lambda ruta: predecir(ruta, pesos))
    except Exception as e:  # noqa: BLE001
        return _de_prueba("sonido", salidas, f"no se pudo abrir {pesos.name} ({type(e).__name__})")


def cargar_foto(carpeta: Path = config.IMAGEN) -> Modelo:
    archivo = Path(carpeta) / "predecir.py"
    if not archivo.exists():
        return _de_prueba("foto", AVES, "aún no hay imagen/predecir.py")
    try:
        config.preparar_rutas()
        for p in (str(carpeta), str(config.RAIZ)):         # al final: nunca tapa a src/predecir.py
            if p not in sys.path:
                sys.path.append(p)
        spec = importlib.util.spec_from_file_location("imagen_predecir", archivo)
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        return Modelo("foto", True, f"modelo de fotos · {archivo.parent.name}/predecir.py", modulo.predecir)
    except BaseException as e:  # noqa: BLE001  (incluye SystemExit de un script mal hecho)
        return _de_prueba("foto", AVES, f"no se pudo abrir imagen/predecir.py ({type(e).__name__})")
