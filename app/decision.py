"""Qué responde la app: el ave, "no la conozco" o "no oigo ningún ave", y cuándo alerta.

Es la misma regla que se le pidió medir a Luis Ángel en evaluar.py: se toma la salida
de predecir() tal cual (sin volver a escalar) y se mira primero sin_ave, después el umbral.
"""
from dataclasses import dataclass

from especies import SIN_AVE

AMENAZADAS = {"VU", "EN", "CR"}


@dataclass(frozen=True)
class Resultado:
    estado: str                         # "ave", "no_la_conozco" o "sin_ave"
    top3: list

    @property
    def principal(self) -> tuple[str, float]:
        return self.top3[0]


@dataclass(frozen=True)
class Alerta:
    especie: str
    categoria: str
    provisional: bool


def decidir(pred, umbral: float, usa_sin_ave: bool = True) -> Resultado:
    """pred: [(nombre_cientifico, probabilidad)] de mayor a menor, como lo deja predecir()."""
    if not pred:
        raise ValueError("el modelo no devolvió ninguna predicción")
    top3 = list(pred[:3])
    nombre, prob = top3[0]
    if usa_sin_ave and nombre == SIN_AVE:
        return Resultado("sin_ave", top3)
    if prob < umbral:
        return Resultado("no_la_conozco", top3)
    return Resultado("ave", top3)


def alerta_para(r: Resultado, categoria: str | None, provisional: bool, umbral_alerta: float):
    """Alerta solo si hay un ave, sobre el umbral de alerta, y la UICN la da amenazada."""
    if r.estado != "ave" or r.principal[1] < umbral_alerta:
        return None
    if (categoria or "").upper() not in AMENAZADAS:
        return None
    return Alerta(r.principal[0], categoria.upper(), provisional)
