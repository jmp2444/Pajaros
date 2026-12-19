"""Escribe resultados/<corrida>.json para la pestaña Resultados de la app (formato de app/DISENO.md).

No mide nada: copia lo que ya dejaron src/evaluar.py, src/rechazo_calle.py y src/calle_tope.py.
Lo que todavia no existe sale en null y la app muestra "pendiente". Se puede correr las veces que
haga falta: a las 2:45, despues del examen y la calle, se vuelve a correr y se llenan los null.

  python src/resultados_app.py
"""
import csv
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
EVAL = RAIZ / "runs" / "evaluacion"
DESCRIPCION = {
    "R1-ajuste-ruido": "EfficientNet-B0, ajuste fino con ruido de fondo",
    "R2-desde-cero": "EfficientNet-B0 desde cero, con ruido de fondo",
    "R3-sin-ruido": "EfficientNet-B0, ajuste fino sin ruido de fondo",
    "R4-cnn-camilo": "CNN pequeña de Camilo, desde cero",
    "R5-b2": "EfficientNet-B2, ajuste fino con ruido de fondo",
    "R6-b0-mas-datos": "EfficientNet-B0, ruido de fondo y el doble de audios (el elegido)",
}
PARTES = {"validacion": "valida", "examen": "examen", "calle": "calle"}


def leer_resumen(parte):
    ruta = EVAL / parte / "resumen.csv"
    if not ruta.exists():
        return {}
    with open(ruta, encoding="utf-8") as f:
        return {x["corrida"]: x for x in csv.DictReader(f)}


def numero(x):
    return float(x) if x not in (None, "") else None


def prueba(fila):
    if not fila:
        return {"top1": None, "top3": None, "f1_macro": None, "ic95_top1": None, "n": None}
    return {"top1": numero(fila["top1"]), "top3": numero(fila["top3"]), "f1_macro": numero(fila["f1"]),
            "ic95_top1": [numero(fila["top1_min"]), numero(fila["top1_max"])], "n": int(fila["aves_n"])}


def main():
    resumenes = {k: leer_resumen(v) for k, v in PARTES.items()}
    salida = RAIZ / "resultados"
    salida.mkdir(exist_ok=True)
    for corrida in sorted(resumenes["validacion"]):
        val = resumenes["validacion"][corrida]
        exa = resumenes["examen"].get(corrida, {})
        r = {"modelo": corrida, "tipo": "sonido", "descripcion": DESCRIPCION.get(corrida, corrida),
             "pruebas": {k: prueba(resumenes[k].get(corrida)) for k in PARTES},
             "no_la_conozco": {"umbral": numero(val.get("umbral")),
                               "rechaza_desconocidas": numero(exa.get("desconocidas_rechazadas")),
                               "n": int(exa["desconocidas_n"]) if exa.get("desconocidas_n") else None}}
        calle = RAIZ / "evaluacion" / "rechazo_calle" / corrida / "resumen.md"
        tope = RAIZ / "evaluacion" / "calle_tope5" / corrida / "resumen.json"
        if tope.exists():
            t = json.loads(tope.read_text(encoding="utf-8"))
            r["pruebas"]["calle_tope5"] = {"top1": t["top1"], "top3": t["top3"], "f1_macro": t["f1"],
                                           "ic95_top1": t["top1_ic_autores"], "n": t["grabaciones"]}
        if calle.exists():
            r["no_la_conozco"]["calle"] = str(calle.relative_to(RAIZ)).replace("\\", "/")
        figuras = [f"runs/{corrida}/curvas.png"]
        for parte in ("calle", "examen", "valida"):
            if (EVAL / parte / corrida / "confusion.png").exists():
                figuras.append(f"runs/evaluacion/{parte}/{corrida}/confusion.png")
                break
        r["figuras"] = figuras
        (salida / f"{corrida}.json").write_text(json.dumps(r, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"resultados/{corrida}.json")


if __name__ == "__main__":
    main()
