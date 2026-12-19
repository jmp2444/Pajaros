"""Fichas de las aves y fotos con crédito. Tolerante: lo que falte se omite, nada lanza.

Formato de fichas.json: el de la sección U1 de docs/PLAN_QUIEN_CANTA.md (ver app/DISENO.md).
Un dato curioso solo se muestra si tiene fuente. Lo de "por_verificar" nunca se muestra.
"""
import csv
import json
from dataclasses import dataclass
from pathlib import Path

import config
from especies import AMENAZA_PROVISIONAL, nombre_comun


@dataclass(frozen=True)
class Dato:
    texto: str
    fuentes: tuple


@dataclass(frozen=True)
class Foto:
    ruta: Path
    autor: str
    licencia: str
    url: str


@dataclass(frozen=True)
class Ficha:
    cientifico: str
    comun: str
    datos: tuple
    uicn: str | None
    uicn_provisional: bool
    colombia: str
    foto: Foto | None


def leer_fichas(ruta: Path = config.FICHAS) -> dict:
    """{nombre_cientifico: ficha}. Acepta una lista de fichas o un objeto con clave por nombre."""
    try:
        datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if isinstance(datos, list):
        return {f["nombre_cientifico"]: f for f in datos
                if isinstance(f, dict) and f.get("nombre_cientifico")}
    if isinstance(datos, dict):
        return {k: v for k, v in datos.items() if isinstance(v, dict)}
    return {}


def leer_fotos(carpeta: Path = config.FOTOS) -> dict:
    """{nombre_cientifico: Foto} desde carpeta/fotos.csv. Omite las filas cuyo archivo no existe."""
    carpeta = Path(carpeta)
    try:
        with open(carpeta / "fotos.csv", encoding="utf-8", newline="") as f:
            filas = list(csv.DictReader(f))
    except OSError:
        return {}
    fotos = {}
    for r in filas:
        archivo = carpeta / (r.get("archivo") or "")
        if r.get("especie") and archivo.is_file():
            fotos[r["especie"]] = Foto(archivo, r.get("autor", ""), r.get("licencia", ""), r.get("url", ""))
    return fotos


def _lista(valor) -> tuple:
    if isinstance(valor, str):
        valor = [valor]
    return tuple(v for v in (valor or []) if isinstance(v, str) and v)


def _datos(ficha: dict) -> tuple:
    compartidas = _lista(ficha.get("fuentes"))
    datos = []
    for d in ficha.get("datos_curiosos") or []:
        if isinstance(d, dict):
            texto = d.get("texto")
            fuentes = _lista(d.get("fuente") or d.get("fuentes"))
        else:
            texto, fuentes = d, compartidas
        if isinstance(texto, str) and texto.strip() and fuentes:
            datos.append(Dato(texto.strip(), fuentes))
    return tuple(datos)


def _foto_de_ficha(ficha: dict) -> Foto | None:
    ruta = ficha.get("foto")
    if not isinstance(ruta, str) or "://" in ruta:
        return None
    archivo = config.APP / ruta
    if not archivo.is_file() or not ficha.get("credito_foto") or not ficha.get("licencia_foto"):
        return None
    return Foto(archivo, str(ficha["credito_foto"]), str(ficha["licencia_foto"]), "")


def armar_ficha(cientifico: str, fichas: dict, fotos: dict) -> Ficha:
    f = fichas.get(cientifico) or {}
    uicn = f.get("categoria_uicn")
    provisional = False
    if isinstance(uicn, str) and uicn.strip():
        uicn = uicn.strip().upper()
    elif cientifico in AMENAZA_PROVISIONAL:
        uicn, provisional = AMENAZA_PROVISIONAL[cientifico], True
    else:
        uicn = None
    return Ficha(
        cientifico=cientifico,
        comun=f.get("nombre_comun") or nombre_comun(cientifico),
        datos=_datos(f),
        uicn=uicn,
        uicn_provisional=provisional,
        colombia=f.get("categoria_colombia") or "por verificar",
        foto=fotos.get(cientifico) or _foto_de_ficha(f),
    )
