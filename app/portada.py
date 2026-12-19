"""Encabezado con tira de fotos de aves y las siluetas del fondo (dibujadas para este proyecto)."""
from html import escape
from urllib.parse import quote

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


def encabezado(fotos: dict) -> str:
    imagenes = "".join(
        f'<img src="{PREFIJO_ARCHIVOS}{quote(str(fotos[c].ruta))}" alt="{escape(nombre_comun(c))}">'
        for c in PORTADA if c in fotos)
    tira = f'<div class="tira">{imagenes}</div><div class="velo"></div>' if imagenes else ""
    credito = ('<small class="credito-portada">Fotos de iNaturalist · créditos en la pestaña Hackatón</small>'
               if imagenes else "")
    clase = "portada" if imagenes else "portada sola"
    return (f'<header class="{clase}">{tira}<div class="texto"><h1>¿Quién canta?</h1>'
            f'<p>{SUBTITULO}</p></div>{credito}</header>')
