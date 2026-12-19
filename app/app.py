"""Arranque de la demo:  python app/app.py [--red-local] [--compartir] [--puerto 7860]"""
import os

os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")

import argparse  # noqa: E402
import socket  # noqa: E402

import config  # noqa: E402


def parsear(argv=None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="¿Quién canta? Demo de la hackatón")
    ap.add_argument("--compartir", action="store_true", help="enlace público de Gradio (necesita internet)")
    ap.add_argument("--red-local", action="store_true", help="abrir la app a la red, para el celular")
    ap.add_argument("--puerto", type=int, default=7860)
    return ap.parse_args(argv)


def ip_local() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))          # no envía nada: solo escoge la interfaz
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def rutas_permitidas() -> list[str]:
    return [str(p) for p in (config.FOTOS, config.HACKATON_DIR, config.EJEMPLOS, config.FONDOS, config.RUNS,
                             config.RESULTADOS, config.IMAGEN)]


def main(argv=None) -> None:
    args = parsear(argv)
    from acciones import Estado
    from estilo import CSS, tema
    from interfaz import construir

    demo = construir(Estado())
    if args.red_local:
        print(f"Abre en el celular: http://{ip_local()}:{args.puerto}", flush=True)
    demo.launch(inbrowser=True, theme=tema(), css=CSS, allowed_paths=rutas_permitidas(),
                share=args.compartir, server_name="0.0.0.0" if args.red_local else "127.0.0.1",
                server_port=args.puerto, footer_links=[])


if __name__ == "__main__":
    main()
