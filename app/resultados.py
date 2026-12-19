"""Lee las métricas que entrega el equipo y arma la pestaña Resultados.

Fuentes (todas opcionales; lo que falte se muestra como "pendiente"):
  resultados/*.json        Luis Ángel (formato en app/DISENO.md)
  imagen/resultados.json   Camilo, modelo de fotos
  runs/*/metricas.csv      David: solo se usa en la tabla de corridas (validación, con ruido de ciudad)
Las cifras de portada ("Del internet a la calle") solo usan resultados de un .json: nunca de metricas.csv.
"""
import csv
import json
from dataclasses import dataclass, field
from html import escape
from pathlib import Path

import config
from tarjetas import porcentaje

PRUEBAS = ("validacion", "examen", "calle")
ROTULOS = {"validacion": "Validación", "examen": "Examen", "calle": "Calle"}
NOTA_CSV = "validación, incluye ruido de ciudad"


@dataclass(frozen=True)
class Prueba:
    top1: float | None = None
    top3: float | None = None
    f1_macro: float | None = None
    ic95_top1: tuple | None = None
    n: int | None = None


@dataclass
class ResultadoModelo:
    modelo: str
    tipo: str
    descripcion: str
    pruebas: dict
    no_la_conozco: dict = field(default_factory=dict)
    figuras: list = field(default_factory=list)
    origen: str = "json"


def _num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _prueba(d) -> Prueba:
    d = d if isinstance(d, dict) else {}
    ic = d.get("ic95_top1")
    ic = (float(ic[0]), float(ic[1])) if isinstance(ic, (list, tuple)) and len(ic) == 2 and all(_num(x) is not None for x in ic) else None
    n = d.get("n")
    return Prueba(_num(d.get("top1")), _num(d.get("top3")), _num(d.get("f1_macro")), ic,
                  int(n) if isinstance(n, int) and not isinstance(n, bool) else None)


def _de_json(ruta: Path, raiz: Path, tipo_por_defecto: str):
    try:
        d = json.loads(ruta.read_text(encoding="utf-8"))
        if not isinstance(d, dict):
            return None
        pruebas = d.get("pruebas") if isinstance(d.get("pruebas"), dict) else {}
        figs = [raiz / f for f in d.get("figuras", []) if isinstance(f, str)]
        return ResultadoModelo(
            modelo=str(d.get("modelo") or ruta.stem), tipo=str(d.get("tipo") or tipo_por_defecto),
            descripcion=str(d.get("descripcion") or ""), pruebas={k: _prueba(pruebas.get(k)) for k in PRUEBAS},
            no_la_conozco=d.get("no_la_conozco") if isinstance(d.get("no_la_conozco"), dict) else {},
            figuras=figs, origen="json")
    except (OSError, ValueError, TypeError, KeyError, IndexError):
        return None


def _de_metricas(carpeta: Path):
    try:
        with open(carpeta / "metricas.csv", encoding="utf-8", newline="") as f:
            filas = list(csv.DictReader(f))
        mejor = max(filas, key=lambda r: float(r["f1"]))
        red = ""
        try:
            red = json.loads((carpeta / "config.json").read_text(encoding="utf-8")).get("red", "")
        except (OSError, ValueError):
            pass
        prueba = Prueba(float(mejor["top1"]), float(mejor["top3"]), float(mejor["f1"]))
        return ResultadoModelo(carpeta.name, "sonido", red, {"validacion": prueba, "examen": Prueba(), "calle": Prueba()},
                               figuras=sorted(carpeta.glob("*.png")), origen="metricas.csv")
    except (OSError, ValueError, KeyError):
        return None


def cargar_resultados(raiz: Path = config.RAIZ) -> list:
    raiz = Path(raiz)
    lista = [r for r in (_de_json(p, raiz, "sonido") for p in sorted((raiz / "resultados").glob("*.json"))) if r]
    foto = _de_json(raiz / "imagen" / "resultados.json", raiz, "foto")
    if foto:
        foto.tipo = "foto"
        lista.append(foto)
    conocidos = {r.modelo for r in lista}
    for carpeta in sorted((raiz / "runs").glob("*/")):
        if carpeta.name not in conocidos and (carpeta / "metricas.csv").exists():
            r = _de_metricas(carpeta)
            if r:
                lista.append(r)
    return lista


def figuras(raiz: Path = config.RAIZ) -> list:
    raiz = Path(raiz)
    rutas = [p for d in sorted((raiz / "runs").glob("*/")) for p in sorted(d.glob("*.png"))]
    for carpeta in ("resultados", "imagen"):
        rutas += sorted((raiz / carpeta).glob("*.png")) + sorted((raiz / carpeta).glob("*.jpg"))
    return [(str(p), f"{p.parent.name} · {p.name}") for p in rutas]


# ---------- HTML ----------

def _e(t) -> str:
    return escape(str(t))


def _pct(v) -> str:
    return porcentaje(v) if v is not None else "pendiente"


def _f1(v) -> str:
    return f"{v:.3f}".replace(".", ",") if v is not None else "pendiente"


def _intervalo(ic) -> str:
    return f"{round(ic[0] * 100)}–{round(ic[1] * 100)} %" if ic else ""


def _columna(rotulo: str, p: Prueba | None) -> str:
    if p is None or p.top1 is None:
        return f'<div class="prueba"><h3>{rotulo}</h3><div class="valor pendiente">pendiente</div></div>'
    ancho = max(1, round(p.top1 * 100))
    n = f'<small>n = {p.n}</small>' if p.n is not None else ""
    return (f'<div class="prueba"><h3>{rotulo}</h3><div class="valor">{porcentaje(p.top1)}</div>'
            f'<div class="ic">{_intervalo(p.ic95_top1)}</div>{n}'
            f'<div class="barra"><span style="width:{ancho}%"></span></div></div>')


def _cifras(lista: list, principal: str) -> str:
    r = next((x for x in lista if x.modelo == principal and x.origen == "json"), None)
    cols = "".join(_columna(ROTULOS[k], r.pruebas.get(k) if r else None) for k in PRUEBAS)
    nlc = (r.no_la_conozco if r else {}) or {}
    if _num(nlc.get("rechaza_desconocidas")) is not None:
        n = f' (n = {nlc["n"]})' if isinstance(nlc.get("n"), int) else ""
        linea = f'"No la conozco": rechaza el {porcentaje(nlc["rechaza_desconocidas"])} de las aves nunca entrenadas{n}'
    else:
        linea = '"No la conozco": pendiente'
    return (f'<section class="cifras"><h2>Del internet a la calle · modelo de sonido {_e(principal)}</h2>'
            f'<div class="pruebas">{cols}</div><p class="nlc">{linea}</p></section>')


def _fila(r: ResultadoModelo) -> str:
    p = r.pruebas.get("validacion") or Prueba()
    nota = "validación" if r.origen == "json" else NOTA_CSV
    return (f"<tr><td>{_e(r.modelo)}</td><td>{_e(r.descripcion)}</td><td>{_pct(p.top1)}</td>"
            f"<td>{_pct(p.top3)}</td><td>{_f1(p.f1_macro)}</td><td>{nota}</td></tr>")


def _corridas(lista: list) -> str:
    filas = "".join(_fila(r) for r in lista if r.tipo != "foto")
    if not filas:
        return '<section class="corridas"><h2>Comparación de corridas</h2><p class="pendiente">pendiente</p></section>'
    return ('<section class="corridas"><h2>Comparación de corridas</h2><table><thead><tr><th>Corrida</th><th>Red</th>'
            f'<th>top-1</th><th>top-3</th><th>F1 macro</th><th>Prueba</th></tr></thead><tbody>{filas}</tbody></table></section>')


def _fotos(lista: list) -> str:
    modelos = [r for r in lista if r.tipo == "foto"]
    if not modelos:
        return '<section class="fotos"><h2>Modelo de fotos</h2><p class="pendiente">pendiente</p></section>'
    cuerpo = "".join(
        f'<h3>{_e(m.modelo)} <small>{_e(m.descripcion)}</small></h3><div class="pruebas">'
        + "".join(_columna(ROTULOS[k], m.pruebas.get(k)) for k in PRUEBAS) + "</div>" for m in modelos)
    return f'<section class="fotos"><h2>Modelo de fotos</h2>{cuerpo}</section>'


def html_resultados(lista: list, principal: str) -> str:
    return f'<div class="resultados">{_cifras(lista, principal)}{_corridas(lista)}{_fotos(lista)}</div>'
