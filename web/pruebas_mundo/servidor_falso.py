"""El servidor de verdad (mundo/servidor.py) con las redes de la pagina en vez de las suyas. Lo arranca p_servidor.cjs.

Asi se prueba todo el camino, de la pagina al motor y de vuelta, sin abrir los modelos grandes: con las mismas redes, el
motor completo y la pagina tienen que responder lo mismo. El ojo es el falso de falsos.py.
Con "real" no cambia nada: es el servidor tal cual, con sus propias redes. Necesita .venv-gpu y mas memoria.
Se apaga solo cuando quien lo arranco cierra su entrada.

Uso: python web/pruebas_mundo/servidor_falso.py 7891 [real]
"""
import json
import os
import sys
import threading

import numpy as np
import uvicorn

from referencia import AQUI, MUNDO, abrir, sin_cabeza
import decidir
import motor
import ojo
import servidor

C = json.loads((MUNDO / "calibracion.json").read_text(encoding="utf-8"))
C["sonido"].setdefault("volumen", 0.35)             # para probarlo aunque todavia no este medido. p_servidor.cjs hace lo mismo en la pagina


def a_lista(logits, especies):
    """(n, especies del modelo) -> (n, 11131). Las que el modelo no conoce quedan muy abajo."""
    s = np.repeat(logits.min(1, keepdims=True) - 5, decidir.S, 1)
    s[:, especies] = logits
    return s


class Sonido(motor.MotorSonido):
    def __init__(self):
        self.c, self.oido = C["sonido"], self
        self.red, d = abrir("oido")
        self.entrada = d["entrada"]
        n, especies = len(d["especies"]), d["especies"]
        motor.oir_ventanas = lambda v: a_lista(v["todo"][:, :n], especies)
        motor.otras_cosas = lambda v: v["todo"][:, n:]
        motor.cabeza = lambda: {"otras": np.array(d["otras"])}

    def oir(self, x):
        return {"todo": {"vector": np.concatenate([self.red.run(["logits"], {self.entrada: v[None]})[0] for v in x])}}


class OjoFalso(ojo.Ojo):
    def __init__(self):
        self.red, d = abrir("ojo", AQUI / "falsos")
        sin_cabeza(d["especies"])

    def correr(self, x):
        return self.red.run(["logits", "mapa"], {"foto": x})


class Foto(motor.MotorFoto):
    def __init__(self):
        self.c, self.ojo, self.grande = C["foto"], OjoFalso(), None


if __name__ == "__main__":
    if "real" not in sys.argv:
        motor.MotorSonido, motor.MotorFoto, motor.disponible = Sonido, Foto, lambda: {"sonido": True, "foto": True}
    threading.Thread(target=lambda: (sys.stdin.read(), os._exit(0)), daemon=True).start()
    uvicorn.run(servidor.app, host="127.0.0.1", port=int(sys.argv[1]), log_level="warning")
