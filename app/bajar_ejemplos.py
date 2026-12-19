"""Deja en app/ejemplos/ los audios de la demo: solo cantos que el modelo NO vio al entrenar.

Baja varios candidatos de cada caso (aves comunes, amenazada, nunca entrenada, ruido), los pasa por
el modelo real con la misma regla y los mismos umbrales de la app, y se queda con uno que muestre
bien cada caso. No se cambian umbrales para que un caso salga. La app dice en pantalla que los
ejemplos fueron escogidos.  Uso: python app/bajar_ejemplos.py [--ruido archivo.wav] [--por-especie 2]
"""
import argparse
import csv
import random
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

import config
from decision import alerta_para, decidir
from especies import DESCONOCIDAS, ZONAS, SIN_AVE
from fichas import armar_ficha, leer_fichas

AMENAZADAS = ("Rallus semiplumbeus", "Cistothorus apolinari")


@dataclass(frozen=True)
class Candidato:
    archivo: Path
    especie: str
    caso: str            # ave, amenazada, desconocida, ruido
    origen: str
    autor: str
    licencia: str
    url: str


def _leer(ruta: Path) -> list:
    try:
        with open(ruta, encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))
    except OSError:
        return []


def candidatos(raiz: Path, por_especie: int = 2, semilla: int = 42) -> list:
    """Grabaciones de las partes valida y desconocida, más calle.csv y hoy.csv. Nunca entrena ni examen."""
    raiz = Path(raiz)
    parte = {f["grabacion"]: f["parte"] for f in _leer(raiz / "data/trozos.csv")}
    azar = random.Random(semilla)
    por = {}
    for r in _leer(raiz / "data/manifiesto.csv"):
        por.setdefault((r["especie"], parte.get(r["id"])), []).append(r)

    def tomar(especie, de_parte, n, caso, origen):
        filas = sorted(por.get((especie, de_parte), []), key=lambda r: r["id"])
        azar.shuffle(filas)
        return [Candidato(raiz / r["archivo"], especie, caso, origen, r["autor"], r["licencia"], r["url"])
                for r in filas[:n]]

    lista = []
    for especie in ZONAS["Calle"]:
        lista += tomar(especie, "valida", por_especie, "ave", "validación")
    for especie in AMENAZADAS:
        lista += tomar(especie, "valida", por_especie * 3, "amenazada", "validación")
    for especie in DESCONOCIDAS:
        lista += tomar(especie, "desconocida", por_especie, "desconocida", "nunca entrenada")
    for nombre, origen in (("calle.csv", "calle"), ("hoy.csv", "grabado hoy")):
        for r in _leer(raiz / "data" / nombre):
            ruta = raiz / r.get("archivo", "")
            if ruta.is_file():
                lista.append(Candidato(ruta, r["especie"], "ave", origen, r.get("autor", ""),
                                       r.get("licencia", ""), r.get("url", "")))
    return lista


def sirve(c: Candidato, pred, cfg: dict) -> bool:
    """¿Este audio muestra bien su caso con la regla de la app?"""
    r = decidir(pred, cfg["umbral_sonido"])
    if c.caso == "ave":
        return r.estado == "ave" and r.principal[0] == c.especie
    if c.caso == "amenazada":
        f = armar_ficha(c.especie, leer_fichas(), {})
        a = alerta_para(r, f.uicn, f.uicn_provisional, cfg["umbral_alerta"])
        return a is not None and r.principal[0] == c.especie
    if c.caso == "desconocida":
        return r.estado == "no_la_conozco"
    if c.caso == "ruido":
        return r.estado == "sin_ave"
    return False


def escoger(evaluados: list, cfg: dict) -> list:
    """Hasta 3 aves de especies distintas, 1 amenazada, 1 desconocida y 1 ruido, solo de los que sirven."""
    buenos = [c for c, p in evaluados if sirve(c, p, cfg)]
    elegidos, vistas = [], set()
    for c in buenos:
        if c.caso == "ave" and c.especie not in vistas and len(vistas) < 3:
            vistas.add(c.especie)
            elegidos.append(c)
    for caso in ("amenazada", "desconocida", "ruido"):
        primero = next((c for c in buenos if c.caso == caso), None)
        if primero:
            elegidos.append(primero)
    return elegidos


def _bajar(c: Candidato, filas_manifiesto: dict) -> bool:
    if c.archivo.exists():
        return True
    fila = filas_manifiesto.get(c.archivo.stem)
    if not fila:
        return False
    config.preparar_rutas()
    from descargar import bajar
    fila = {**fila, "segundos": int(fila["segundos"] or 20)}
    return bajar(fila)[1] in ("ok", "ya estaba")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ruido", type=Path, help="un audio de ruido de ciudad sin aves, para el caso 'No oigo ningún ave'")
    ap.add_argument("--por-especie", type=int, default=2)
    args = ap.parse_args(argv)

    import modelos
    modelo = modelos.cargar_sonido()
    if not modelo.real:
        print("No está el modelo real de sonido: sin él no se pueden escoger ejemplos.", file=sys.stderr)
        return 1
    cfg = config.leer_config()
    lista = candidatos(config.RAIZ, args.por_especie)
    if args.ruido and args.ruido.is_file():
        lista.append(Candidato(args.ruido.resolve(), SIN_AVE, "ruido", "ruido de ciudad", "", "", ""))
    manifiesto = {r["id"]: r for r in _leer(config.RAIZ / "data/manifiesto.csv")}

    evaluados = []
    for c in lista:
        if not _bajar(c, manifiesto):
            print(f"no se pudo bajar {c.archivo.name}")
            continue
        try:
            evaluados.append((c, modelo.predecir(str(c.archivo))))
        except Exception as e:  # noqa: BLE001
            print(f"no se pudo leer {c.archivo.name}: {type(e).__name__}")
    elegidos = escoger(evaluados, cfg)

    config.EJEMPLOS.mkdir(parents=True, exist_ok=True)
    filas = []
    for c in elegidos:
        nombre = f"{c.caso}_{c.especie.replace(' ', '_')}{c.archivo.suffix}"
        shutil.copy(c.archivo, config.EJEMPLOS / nombre)
        filas.append({"archivo": nombre, "especie": c.especie, "autor": c.autor, "licencia": c.licencia,
                      "url": c.url, "origen": c.origen, "caso": c.caso})
        print(f"ok  {c.caso:12} {c.especie}  ({c.origen})")
    with open(config.EJEMPLOS / "ejemplos.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["archivo", "especie", "autor", "licencia", "url", "origen", "caso"])
        w.writeheader()
        w.writerows(filas)
    vacios = [k for k in ("ave", "amenazada", "desconocida", "ruido") if k not in {c.caso for c in elegidos}]
    print(f"\n{len(filas)} ejemplos. Casos sin ejemplo: {', '.join(vacios) or 'ninguno'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
