"""El examen no se puede colar en el entrenamiento: por persona, por identidad ni por dia y sitio."""
import pytest

from fotos import leer_lista
from comun import DATOS, leer
from entrenar_oido import ENTRENA, VALIDA, para_entrenar
from limpieza import choca, limpiar, para_validar
from listar_sonido import persona

EXAMEN = [{"especie": "Turdus fuscater", "fecha": "2026-05-01", "lat": "4.71", "lon": "-74.07"},
          {"especie": "Colibri coruscans", "fecha": "2026-06-02", "lat": "", "lon": ""}]


def fila(e, f, la, lo):
    return {"especie": e, "fecha": f, "lat": la, "lon": lo}


def test_choca():
    casos = [(fila("Turdus fuscater", "2026-05-01", "4.70", "-74.06"), True),      # el amigo que grabo al lado
             (fila("Turdus fuscater", "2026-05-02", "4.70", "-74.06"), False),     # otro dia
             (fila("Turdus fuscater", "2026-05-01", "6.20", "-75.50"), False),     # otra ciudad
             (fila("Turdus merula", "2026-05-01", "4.71", "-74.07"), False),       # otra especie
             (fila("Turdus fuscater", "2026-05-01", "", ""), True),                # sin sitio: por si acaso, fuera
             (fila("Colibri coruscans", "2026-06-02", "4.7", "-74"), True)]
    assert choca([c for c, _ in casos], EXAMEN) == [r for _, r in casos]
    assert len(limpiar([c for c, _ in casos], EXAMEN)) == 3


def test_nadie_del_examen_de_sonido_entrena_ni_valida():
    quien = lambda filas: {persona(x["autor"]) for x in filas}
    leidas = {t: leer(DATOS / f"{t}.csv") for t in ("prueba_sonido", "comunes_sonido", "nuevas_sonido", "escuela_sonido")}
    examen = [x for t in ("prueba_sonido", "comunes_sonido") for x in leidas[t] if x["parte"] == "examen"]
    entrenan = [x for t, p, _ in ENTRENA for x in leidas[t] if x["parte"] == p and para_entrenar(x)]
    valida = [x for t, p, _ in VALIDA for x in leidas[t] if x["parte"] == p and para_validar(x["autor"])]
    assert len(examen) > 6000 and len(entrenan) > 20000 and len(valida) > 3000
    assert not quien(examen) & quien(entrenan) and not quien(examen) & quien(valida) and not quien(valida) & quien(entrenan)
    assert not {x["id"] for x in examen} & {x["id"] for x in entrenan + valida}
    assert all(x["fecha"] >= "2026-04-01" for x in examen + valida)
    assert not any("ND" in x["licencia"].upper().replace("-", " ").split() for x in entrenan)
    assert not any(choca(limpiar(entrenan, examen), examen))


@pytest.mark.parametrize("campo", ["foto", "persona"])
def test_fotos_sin_repetidos_entre_partes(campo):
    f = leer_lista()
    por = {p: {x[campo] for x in f if x["parte"] == p} for p in ("entrena", "ajuste", "examen")}
    assert not por["entrena"] & por["examen"] and not por["entrena"] & por["ajuste"] and not por["ajuste"] & por["examen"]
    assert all(x["fecha"] >= "2026-03-01" for x in f if x["parte"] != "entrena")
