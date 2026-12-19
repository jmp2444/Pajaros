"""Cola de GPU: corre los entrenamientos de comparacion uno detras de otro.

Uso: python src/cola.py
"""
import subprocess
import sys
import time

from datos import RAIZ

CORRIDAS = [
    # desde cero aprende mas lento: se le dan mas epocas para que la comparacion sea justa
    ["--nombre", "R2-desde-cero", "--desde-cero", "--epocas", "25"],
    ["--nombre", "R3-sin-ruido", "--sin-ruido"],
    ["--nombre", "R4-cnn-camilo", "--red", "cnn", "--epocas", "25"],
]


def main():
    # espera a que R1 termine: solo hay una GPU
    r1 = RAIZ / "R1.log"
    while r1.exists() and "Listo." not in r1.read_text(encoding="utf-8", errors="ignore"):
        if time.time() - r1.stat().st_mtime > 600:
            sys.exit("R1 lleva 10 minutos sin avanzar. Revisar antes de seguir.")
        time.sleep(5)
    for args in CORRIDAS:
        print(f"== {args[1]} {time.strftime('%H:%M')}", flush=True)
        r = subprocess.run([sys.executable, "-X", "utf8", "-u", "src/entrenar.py", *args], cwd=RAIZ)
        print(f"== fin {args[1]} codigo {r.returncode} {time.strftime('%H:%M')}", flush=True)


if __name__ == "__main__":
    main()
