"""El HTML de lo que ve la persona: tarjeta de resultado, alerta, estados vacío y error, aviso y pie.

Todo texto que viene de archivos pasa por html.escape. Los estilos viven en estilo.py
(las clases CSS de aquí son su contrato).
"""
import math
import re
from html import escape
from urllib.parse import quote

# Ruta con la que Gradio sirve archivos locales (se confirma contra la versión instalada en la Tarea 8)
PREFIJO_ARCHIVOS = "/gradio_api/file="

CATEGORIAS = {"VU": "vulnerable (VU)", "EN": "en peligro (EN)", "CR": "en peligro crítico (CR)"}
CONTACTOS = (
    ("318 712 5560", "tel:3187125560", ""),
    ("318 827 7733", "tel:3188277733", " (ambos también por WhatsApp)"),
    ("601 377 8854", "tel:6013778854", ""),
    ("fauna@ambientebogota.gov.co", "mailto:fauna@ambientebogota.gov.co", ""),
)
AYUDA_NO_LA_CONOZCO = {
    "sonido": "Acércate, graba 10 s más o sube una foto",
    "foto": "Prueba con otra foto más de cerca o graba su canto",
}
VACIA = {"sonido": "Sube un audio o elige un ejemplo.", "foto": "Sube una foto o tómala con la cámara."}
PIE = ("Modelo entrenado hoy por el equipo con pesos propios. Audios de Xeno-canto (CC BY-NC-SA y otras), "
       "fotos de iNaturalist con crédito a su autor.")


def porcentaje(p: float) -> str:
    if p < 0.005:
        return "<1 %"
    return f"{math.floor(p * 100 + 0.5)} %"


def autor_limpio(texto: str) -> str:
    """Deja solo el nombre: quita "(c) " y ", some rights reserved (CC ...)" que trae iNaturalist."""
    texto = re.sub(r"^\(c\)\s*", "", texto.strip())
    return re.sub(r",?\s*(some rights reserved|no rights reserved)?\s*\(?(CC[^)]*)?\)?$", "", texto).strip() or texto


def licencia_legible(texto: str) -> str:
    """cc-by-nc -> CC BY-NC, cc0 -> CC0."""
    u = texto.upper()
    return u.replace("-", " ", 1) if u.startswith("CC") else texto


def _e(texto) -> str:
    return escape(str(texto), quote=True)


def _enlace_seguro(url: str) -> str | None:
    return url if url.startswith(("http://", "https://")) else None


def _barra(p: float) -> str:
    ancho = max(1, round(min(max(p, 0), 1) * 100)) if p > 0 else 0
    return f'<div class="barra"><span style="width:{ancho}%"></span></div>'


def aviso_modelo(modelo) -> str:
    if modelo.real:
        return ""
    return (f'<div class="aviso-prueba"><b>MODELO DE PRUEBA</b> · estas respuestas no son de nuestro '
            f'modelo<br><small>{_e(modelo.detalle.removeprefix("MODELO DE PRUEBA: "))}</small></div>')


def _foto(ficha) -> str:
    if ficha.foto is None:
        return f'<div class="sin-foto"><span>{_e(ficha.comun)}</span></div>'
    f = ficha.foto
    credito = f"Foto: {_e(autor_limpio(f.autor))} · {_e(licencia_legible(f.licencia))}"
    if f.url and _enlace_seguro(f.url):
        credito = f'<a href="{_e(f.url)}">{credito}</a>'
    return (f'<figure class="foto"><img src="{PREFIJO_ARCHIVOS}{quote(str(f.ruta))}" alt="{_e(ficha.comun)}">'
            f'<figcaption>{credito}</figcaption></figure>')


def _ficha(ficha) -> str:
    filas = []
    for d in ficha.datos:
        enlaces = " ".join(f'<a href="{_e(u)}">fuente</a>' for u in d.fuentes if _enlace_seguro(u))
        filas.append(f"<li>{_e(d.texto)} {enlaces}</li>")
    datos = f'<ul class="datos">{"".join(filas)}</ul>' if filas else ""
    uicn = ""
    if ficha.uicn:
        uicn = f"UICN: {_e(ficha.uicn)}" + (" (por confirmar)" if ficha.uicn_provisional else "")
    estado = " · ".join(x for x in (uicn, f"Colombia: {_e(ficha.colombia)}") if x)
    return f'<div class="ficha">{datos}<p class="categorias">{estado}</p></div>'


def _alerta(alerta, ficha_de) -> str:
    if alerta is None:
        return ""
    nombre = _e(ficha_de(alerta.especie).comun)
    categoria = CATEGORIAS.get(alerta.categoria, _e(alerta.categoria))
    por_confirmar = " <small>(por confirmar)</small>" if alerta.provisional else ""
    contactos = " · ".join(f'<a href="{href}">{texto}</a>{extra}' for texto, href, extra in CONTACTOS)
    return (f'<div class="alerta" role="alert"><b>Posible {nombre}, especie {categoria} según la UICN</b>'
            f'{por_confirmar}<p>Confírmala con una foto antes de reportarla.</p>'
            f'<p>Secretaría Distrital de Ambiente: {contactos} · Línea 123</p>'
            f'<p><small>La app no envía nada ni guarda ubicaciones.</small></p></div>')


def _otras(items, clase="otras") -> str:
    filas = "".join(
        f'<div class="otra"><span class="nombre">{i}. {nombre}</span>'
        f'<span class="pct">{porcentaje(p)}</span>{_barra(p)}</div>'
        for i, (nombre, p) in items)
    return f'<div class="{clase}">{filas}</div>'


def tarjeta(r, ficha_de, alerta, modelo) -> str:
    cuerpo = _alerta(alerta, ficha_de) + aviso_modelo(modelo)
    if r.estado == "sin_ave":
        cuerpo += '<div class="estado"><h2>No oigo ningún ave</h2></div>'
    elif r.estado == "no_la_conozco":
        parecidas = [(i, f"{_e(ficha_de(c).comun)}", p) for i, (c, p) in enumerate(r.top3, 1)]
        cuerpo += ('<div class="estado"><h2>No la conozco</h2>'
                   f'<p>{AYUDA_NO_LA_CONOZCO[modelo.tipo]}</p><p class="parecida">se parece a…</p></div>'
                   + _otras([(i, (n, p)) for i, n, p in parecidas], "otras gris"))
    else:
        nombre, p = r.principal
        f = ficha_de(nombre)
        cuerpo += (f'<div class="principal">{_foto(f)}<div class="titulo"><h2>{_e(f.comun)}</h2>'
                   f'<i>{_e(nombre)}</i><div class="porcentaje">{porcentaje(p)}</div>{_barra(p)}</div></div>')
        resto = [(i, (_e(ficha_de(c).comun), q)) for i, (c, q) in enumerate(r.top3[1:], 2)]
        if resto:
            cuerpo += _otras(resto)
        cuerpo += _ficha(f)
    return f'<div class="tarjeta estado-{r.estado}">{cuerpo}</div>'


def tarjeta_vacia(tipo: str) -> str:
    return f'<div class="tarjeta vacia"><p>{VACIA[tipo]}</p></div>'


def tarjeta_error(mensaje: str) -> str:
    return f'<div class="tarjeta error"><p>{_e(mensaje)}</p></div>'


def pie(modelos) -> str:
    lineas = "".join(f'<li>{_e(m.tipo.capitalize())}: {_e(m.detalle)}</li>' for m in modelos)
    return f'<footer class="pie"><p>{PIE}</p><ul class="modelos">{lineas}</ul></footer>'
