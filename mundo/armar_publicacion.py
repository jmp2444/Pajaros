"""Junta en huggingface/mundo/ lo que iria a Hugging Face: los modelos enteros, nuestras capas y los numeros para usarlos.

No sube nada. La ficha (README.md) ya esta en esa carpeta y escribir_resultados.py le pone las cifras. Al final dice cuanto pesa.
Uso: python mundo/armar_publicacion.py
"""
import json
import shutil

from comun import CALCULOS, RAIZ

WEB, SALE = RAIZ / "web" / "publico" / "mundo", RAIZ / "huggingface" / "mundo"


def main():
    SALE.mkdir(parents=True, exist_ok=True)
    for cual in ("oido", "ojo", "lugar"):                          # la pagina los parte en trozos de menos de 25 MB
        d = json.loads((WEB / f"{cual}.json").read_text(encoding="utf-8"))
        b = b"".join((WEB / p).read_bytes() for p in d.pop("partes"))
        assert len(b) == d.pop("bytes"), f"a {cual} le faltan partes"
        if red := d.pop("red", None):                              # lugar: la red y, pegado detras, el mapa propio
            (SALE / "mapa.bin").write_bytes(b[red:])
        (SALE / f"{cual}.onnx").write_bytes(b[:red])
        (SALE / f"{cual}.json").write_text(json.dumps({k: v for k, v in d.items() if k not in ("huellas", "control", "lista")}, ensure_ascii=False), encoding="utf-8")
    for ruta in (*(CALCULOS / f"{x}.npz" for x in ("oido", "ojo", "ojo_grande")), RAIZ / "mundo" / "calibracion.json", WEB / "especies.json",
                 WEB / "licencia_birdnet.txt", RAIZ / "mundo" / "CREDITOS.md"):
        shutil.copy2(ruta, SALE)
    van = sorted(p for p in SALE.iterdir() if p.is_file())
    print("\n".join(f"{p.stat().st_size / 1e6:8.1f} MB  {p.name}" for p in van), f"\n{sum(p.stat().st_size for p in van) / 1e6:.0f} MB en total")


if __name__ == "__main__":
    main()
