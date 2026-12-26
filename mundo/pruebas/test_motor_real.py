"""La app contesta lo mismo que se midio: grabaciones y fotos de verdad pasan por el motor y se comparan con la cuenta de medir_*.py,
que sale de vectores guardados. Solo corre si estan los modelos y los archivos: python -m pytest mundo/pruebas/test_motor_real.py --real
"""
import numpy as np
import pytest

from calibrar import leer_calibracion
from comun import DATOS, RAIZ, aves, memoria_libre
from decidir import con_lugar, seguridad

pytestmark = pytest.mark.real
NUMERO = {x["nombre_cientifico"]: i for i, x in enumerate(aves())}


def comparar(r, p, real):
    """La respuesta de la app contra la seguridad por especie que da la medicion."""
    k = np.argsort(-p)[:5]
    assert r["lista"][0]["i"] == k[0] and abs(r["lista"][0]["p"] - p[k[0]]) < 0.03
    assert len({x["i"] for x in r["lista"]} & set(k.tolist())) >= 4
    return k[0] == real


def test_canto():
    from bajar_sonidos import ruta_de
    from entrenar_oido import VALIDA, fecha_util
    from medir_sonido import Oidas, las_de, lugares
    from motor import MotorSonido
    tabla, parte, carpeta = VALIDA[1]
    filas = [x for x in las_de(tabla, parte) if x["lat"]]
    filas = [filas[i] for i in np.random.default_rng(3).choice(len(filas), 12, replace=False)]
    o, c, motor, bien = Oidas(tabla, carpeta, filas), leer_calibracion("sonido"), MotorSonido(), 0
    s, g = o.puntajes()[0], lugares(o.filas)
    lista = o.en_la_lista(slice(None), g, c)["con_lugar"]
    for i, x in enumerate(o.filas):
        sitio = [(float(x["lat"]), float(x["lon"]))], fecha_util(x["fecha"])
        r = motor.responder(ruta_de(x, RAIZ / "data" / "mundo_sonido"), sitio)
        bien += comparar(r, seguridad(con_lugar(s[i], g[i], c), c["con_lugar"]["temperatura"]), o.real[i])
        if r["segundos"] <= 60:                                  # con mas, la app oye tambien lo que paso del primer minuto
            assert abs(len({m["i"] for m in r["momentos"]}) - lista[i, 1]) <= 1
    assert bien >= 6


@pytest.mark.parametrize("bloque", ["foto", "foto_grande"])
def test_foto(bloque):
    from fotos import ruta_foto
    from medir_foto import Vistas, lugares
    from motor import MotorFoto
    motor = MotorFoto()
    if bloque == "foto_grande" and not motor.grande:
        pytest.skip(f"el ojo grande no se abrio: hay {memoria_libre():.0f} MB libres")
    if bloque == "foto":
        motor.grande, motor.c = None, leer_calibracion("foto")
    v, bien = Vistas("fotos_mundo", "ajuste", ("mediano", "grande") if motor.grande else ("mediano",)), 0
    for i in np.random.default_rng(4).choice(len(v.filas), 12, replace=False):
        x = v.filas[i]
        s, g = v.puntajes(np.array([i]), motor.c)[0][0], lugares([x])[0]
        r = motor.responder(ruta_foto(x), ([(float(x["lat"]), float(x["lon"]))], x["fecha"]))
        bien += comparar(r, seguridad(con_lugar(s, g, motor.c), motor.c["con_lugar"]["temperatura"]), NUMERO[x["especie"]])
    assert bien >= 6
