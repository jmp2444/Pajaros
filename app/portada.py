"""Encabezado con tira de fotos de aves y las siluetas del fondo (dibujadas para este proyecto)."""
from html import escape
from pathlib import Path
from urllib.parse import quote

import config
from especies import nombre_comun
from tarjetas import PREFIJO_ARCHIVOS

# Fotos de la tira, en este orden. Solo se usan las que existan en app/fotos.
PORTADA = ("Pyrocephalus rubinus", "Thraupis episcopus", "Icterus chrysater",
           "Colibri coruscans", "Rallus semiplumbeus", "Vanellus chilensis")

_POSADA = ('<g><ellipse cx="50" cy="52" rx="26" ry="17" transform="rotate(-15 50 52)"/>'
           '<circle cx="76" cy="36" r="11"/><polygon points="86,33 99,38 86,42"/>'
           '<polygon points="30,58 4,76 8,83 36,67"/>'
           '<path d="M47 66v18M57 64v20" stroke="#1F4D3A" stroke-opacity="0.07" stroke-width="3" fill="none"/>'
           '<path d="M18 84H92" stroke="#1F4D3A" stroke-opacity="0.07" stroke-width="3" fill="none"/></g>')
_VUELO = '<path d="M0 30Q18 0 36 26Q54 0 72 30Q54 18 36 40Q18 18 0 30Z"/>'

_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" width="440" height="440" fill="#1F4D3A" fill-opacity="0.07">'
        f'<g transform="translate(36 56)">{_POSADA}</g>'
        f'<g transform="translate(262 210) scale(1.1)">{_VUELO}</g>'
        f'<g transform="translate(300 40) scale(.6)">{_VUELO}</g>'
        f'<g transform="translate(110 290) scale(.75)">{_POSADA}</g>'
        f'<g transform="translate(20 200) scale(.5)">{_VUELO}</g></svg>')
SILUETAS = "data:image/svg+xml," + quote(_SVG)

SUBTITULO = "23 aves de Bogotá, reconocidas por un modelo entrenado hoy."


POR_CONFIRMAR = "Foto del equipo · autor por confirmar"
# Sonido no lleva franja: el encabezado ya es esa imagen.
# pestaña -> (archivo, parte de la imagen que se ve, frase corta, crédito)
BANDAS = {
    "foto": ("colibri.jpg", "50% 56%", "O muéstrale una foto", POR_CONFIRMAR),
    "resultados": ("hero.jpg", "50% 88%", "Lo que mide el modelo", "Imagen del proyecto"),
    "hackaton": ("jilguero.jpg", "50% 36%", "Cómo lo hicimos", POR_CONFIRMAR),
}


def _src(ruta: Path) -> str:
    return f"{PREFIJO_ARCHIVOS}{quote(str(ruta))}"


def encabezado(fotos: dict, fondos: Path = config.FONDOS) -> str:
    """Con app/fondos/hero.jpg: imagen grande con el título sobre una tarjeta. Sin ella: tira de fotos."""
    hero = Path(fondos) / "hero.jpg"
    if hero.is_file():
        return (f'<header class="portada hero"><div class="imagen"><img src="{_src(hero)}" '
                f'alt="Aves cantando frente a los cerros de Bogotá"></div>'
                f'<div class="texto"><h1>¿Quién canta?</h1><p>{SUBTITULO}</p></div></header>')
    imagenes = "".join(
        f'<img src="{_src(fotos[c].ruta)}" alt="{escape(nombre_comun(c))}">' for c in PORTADA if c in fotos)
    tira = f'<div class="tira">{imagenes}</div><div class="velo"></div>' if imagenes else ""
    credito = ('<small class="credito-portada">Fotos de iNaturalist · créditos en la pestaña Hackatón</small>'
               if imagenes else "")
    clase = "portada" if imagenes else "portada sola"
    return (f'<header class="{clase}">{tira}<div class="texto"><h1>¿Quién canta?</h1>'
            f'<p>{SUBTITULO}</p></div>{credito}</header>')


def banda(pestana: str, fondos: Path = config.FONDOS) -> str:
    """Franja con imagen al inicio de cada pestaña. Vacía si falta el archivo."""
    if pestana not in BANDAS:
        return ""
    archivo, posicion, frase, credito = BANDAS[pestana]
    ruta = Path(fondos) / archivo
    if not ruta.is_file():
        return ""
    return (f'<div class="banda"><img src="{_src(ruta)}" alt="" style="object-position:{posicion}">'
            f'<span class="frase">{escape(frase)}</span><small class="credito">{escape(credito)}</small></div>')
