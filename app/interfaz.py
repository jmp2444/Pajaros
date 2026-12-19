"""La pantalla: pestañas y eventos. Toda la lógica vive en acciones.py y tarjetas.py."""
import os

os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")

import gradio as gr  # noqa: E402

import acciones  # noqa: E402
import hackaton  # noqa: E402
import portada  # noqa: E402
import resultados  # noqa: E402
import tarjetas  # noqa: E402

NOTA_EJEMPLOS = "Ejemplos escogidos para mostrar cada caso. El acierto real está en Resultados."


def construir(estado: acciones.Estado) -> gr.Blocks:
    ejemplos = acciones.leer_ejemplos()
    por_etiqueta = {acciones.etiqueta(e): str(e.archivo) for e in ejemplos}

    with gr.Blocks(title="¿Quién canta?") as demo:
        gr.HTML(portada.encabezado(estado.fotos))
        with gr.Tabs():
            with gr.Tab("Sonido"):
                with gr.Row():
                    with gr.Column(scale=2):
                        audio = gr.Audio(sources=["upload", "microphone"], type="filepath", label="Audio")
                        if por_etiqueta:
                            elegido = gr.Radio(list(por_etiqueta), label="Ejemplos", value=None)
                            gr.HTML(f'<p class="nota">{NOTA_EJEMPLOS}</p>')
                            elegido.input(lambda e: por_etiqueta.get(e), elegido, audio)
                    with gr.Column(scale=3):
                        espectro = gr.Image(label="Lo que oyó el modelo", elem_id="espectro",
                                            interactive=False, buttons=[], visible=False)
                        tarjeta_sonido = gr.HTML(tarjetas.tarjeta_vacia("sonido"))
                def sonido(ruta):
                    html, imagen = acciones.analizar_sonido(estado, ruta)
                    return html, gr.update(value=imagen, visible=imagen is not None)

                audio.change(sonido, audio, [tarjeta_sonido, espectro])
            with gr.Tab("Foto"):
                gr.HTML(portada.banda("foto"), visible=bool(portada.banda("foto")))
                with gr.Row():
                    with gr.Column(scale=2):
                        foto = gr.Image(sources=["upload", "webcam", "clipboard"], type="filepath", label="Foto")
                    with gr.Column(scale=3):
                        tarjeta_foto = gr.HTML(tarjetas.tarjeta_vacia("foto"))
                foto.change(lambda r: acciones.analizar_foto(estado, r), foto, tarjeta_foto)
            with gr.Tab("Resultados"):
                gr.HTML(portada.banda("resultados"), visible=bool(portada.banda("resultados")))
                def leer_resultados():
                    estado.recargar()
                    html = resultados.html_resultados(resultados.cargar_resultados(),
                                                      estado.config["modelo_principal"])
                    return html, resultados.figuras()

                html_resultados, galeria_datos = leer_resultados()
                tabla = gr.HTML(html_resultados)
                galeria = gr.Gallery(galeria_datos, label="Curvas y figuras", columns=3, height="auto",
                                     object_fit="contain", interactive=False, visible=bool(galeria_datos))
                recargar = gr.Button("Recargar", size="sm")
                recargar.click(lambda: (lambda h, g: (h, gr.update(value=g, visible=bool(g))))(*leer_resultados()),
                               None, [tabla, galeria])
            with gr.Tab("Hackatón"):
                gr.HTML(portada.banda("hackaton"), visible=bool(portada.banda("hackaton")))
                texto = gr.Markdown(hackaton.leer_hackaton(), elem_id="hackaton")
                aves = gr.HTML(hackaton.cuadricula_aves(estado.fotos))
                releer = gr.Button("Recargar", size="sm")

                def leer_hackaton():
                    estado.recargar()
                    return hackaton.leer_hackaton(), hackaton.cuadricula_aves(estado.fotos)

                releer.click(leer_hackaton, None, [texto, aves])
        gr.HTML(tarjetas.pie([estado.sonido, estado.foto]))
    return demo
