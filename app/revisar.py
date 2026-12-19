"""Antes de la demo:  python app/revisar.py
Dice qué piezas encontró la app y si son reales, de prueba, provisionales o si faltan."""
import sys
from pathlib import Path

import config
import fichas
import hackaton
import modelos
import resultados
from acciones import leer_ejemplos
from especies import AVES


def revisar(raiz: Path = config.RAIZ) -> list:
    filas = []
    for nombre, m in (("Modelo de sonido", modelos.cargar_sonido()), ("Modelo de fotos", modelos.cargar_foto())):
        filas.append((nombre, "real" if m.real else "prueba", m.detalle))

    fs = fichas.leer_fichas()
    filas.append(("Fichas", "listo" if len(fs) >= len(AVES) else ("provisional" if fs else "falta"),
                  f"{len(fs)} fichas en app/fichas.json" if fs else "sin app/fichas.json: solo nombres, sin datos curiosos"))

    fotos = fichas.leer_fotos()
    filas.append(("Fotos", "listo" if len(fotos) == len(AVES) else ("provisional" if fotos else "falta"),
                  f"{len(fotos)} de {len(AVES)} aves con foto"))

    ejemplos = leer_ejemplos()
    casos = {e.caso for e in ejemplos}
    faltan = [c for c in ("ave", "amenazada", "desconocida", "ruido") if c not in casos]
    filas.append(("Ejemplos", "listo" if {"ave", "amenazada", "desconocida"} <= casos else ("provisional" if ejemplos else "falta"),
                  f"{len(ejemplos)} ejemplos; sin ejemplo: {', '.join(faltan) or 'ninguno'}"))

    res = resultados.cargar_resultados(raiz)
    con_json = [r for r in res if r.origen == "json" and r.pruebas.get("validacion") and r.pruebas["validacion"].top1 is not None]
    filas.append(("Resultados", "listo" if con_json else ("provisional" if res else "falta"),
                  f"{len(res)} modelos, {len(con_json)} con cifras de portada" if res else "sin resultados/*.json ni runs/*/metricas.csv"))

    cfg = config.leer_config()
    filas.append(("Umbrales", "listo" if not cfg["provisional"] else "provisional",
                  "sonido {umbral_sonido} · foto {umbral_foto} · alerta {umbral_alerta}".format(**cfg)
                  + (f" (provisionales: {', '.join(sorted(cfg['provisional']))})" if cfg["provisional"] else "")))

    texto = hackaton.leer_hackaton()
    pendientes, total = texto.count("*Pendiente*"), texto.count("\n## ") + texto.startswith("## ")
    filas.append(("Hackatón", "falta" if pendientes >= total else ("provisional" if pendientes else "listo"),
                  f"{total - pendientes} de {total} secciones rellenas"))
    return filas


def main() -> int:
    marcas = {"real": "OK  ", "listo": "OK  ", "prueba": "!!  ", "provisional": "~~  ", "falta": "XX  "}
    for pieza, estado, detalle in revisar():
        print(f"{marcas[estado]}{pieza:18} {estado:12} {detalle}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
