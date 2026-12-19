"""Pestaña Hackatón. El contenido sobre el modelo y el proyecto lo escribe el equipo en app/hackaton.md;
la app solo lo muestra. Una sección sin rellenar se ve como "Pendiente" (las líneas "> Ayuda:" no se muestran)."""
import re
from html import escape
from pathlib import Path
from urllib.parse import quote

import config
from especies import ZONAS, nombre_comun
from tarjetas import PREFIJO_ARCHIVOS, autor_limpio, licencia_legible

AYUDA = "> Ayuda:"
SIN_ARCHIVO = "Pendiente: aquí va cómo se hizo el proyecto."
_IMAGEN = re.compile(r"(!\[[^\]]*\]\()([^)\s]+)(\))")


def _ruta_servida(base: Path):
    def cambiar(m):
        destino = m.group(2)
        if "://" in destino or destino.startswith(("/", "#", "data:")):
            return m.group(0)
        return f"{m.group(1)}{PREFIJO_ARCHIVOS}{quote(str((base / destino).resolve()))}{m.group(3)}"
    return cambiar


def leer_hackaton(ruta: Path = config.HACKATON_MD) -> str:
    ruta = Path(ruta)
    try:
        texto = ruta.read_text(encoding="utf-8")
    except OSError:
        return SIN_ARCHIVO
    secciones, actual = [], []
    for linea in texto.splitlines():
        if linea.startswith("## ") and actual:
            secciones.append(actual)
            actual = []
        actual.append(linea)
    secciones.append(actual)
    salida = []
    for lineas in secciones:
        cuerpo = [l for l in lineas if not l.startswith(AYUDA)]
        if lineas and lineas[0].startswith("## ") and not any(l.strip() for l in cuerpo[1:]):
            cuerpo = [cuerpo[0], "", "*Pendiente*"]
        salida.append("\n".join(cuerpo))
    return _IMAGEN.sub(_ruta_servida(ruta.parent), "\n\n".join(salida)).strip() or SIN_ARCHIVO


def cuadricula_aves(fotos: dict) -> str:
    """Las 23 aves por zona, con foto y crédito, nombre común y nombre científico."""
    bloques, creditos = [], []
    for zona, aves in ZONAS.items():
        celdas = []
        for c in aves:
            f = fotos.get(c)
            nombre = escape(nombre_comun(c))
            if f:
                autor = f"{escape(autor_limpio(f.autor))} · {escape(licencia_legible(f.licencia))}"
                enlace = f'<a href="{escape(f.url, quote=True)}">{autor}</a>' if f.url.startswith("http") else autor
                creditos.append(f"<li><b>{nombre}</b>: {enlace}</li>")
                imagen = (f'<img src="{PREFIJO_ARCHIVOS}{quote(str(f.ruta))}" alt="{nombre}" loading="lazy">')
            else:
                imagen = f'<div class="sin-foto"><span>{nombre}</span></div>'
            celdas.append(f'<figure class="ave">{imagen}<figcaption><b>{nombre}</b><i>{escape(c)}</i></figcaption></figure>')
        bloques.append(f'<section class="zona"><h3>{escape(zona)}</h3><div class="aves">{"".join(celdas)}</div></section>')
    detalle = (f'<details class="creditos"><summary>Créditos de las fotos</summary><ul>{"".join(creditos)}</ul></details>'
               if creditos else "")
    return f'<div class="cuadricula"><h2>Las 23 aves</h2>{"".join(bloques)}{detalle}</div>'
