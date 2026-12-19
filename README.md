# ¿Quién canta?

**Un modelo que reconoce 23 aves de Bogotá por su canto, entrenado en un día y en un portátil.**

BACKPROP Hackathon 2026 · Reto AI for Science · 19 de diciembre de 2026

Colombia es el país con más especies de aves del mundo, y muchas se oyen antes de verse. Este modelo oye un audio y dice qué ave canta. Si no está seguro, responde "no la conozco".

La pregunta que nos hicimos no fue solo cuánto acierta. Fue **cuánto aguanta cuando sale del laboratorio**: con ruido de fondo, con celulares de otras personas y con aves que nunca oyó.

## Resultados

<!-- RESULTADOS -->

Todas las cifras son por grabación, solo con aves, y de personas que el modelo nunca oyó al entrenar. Entre paréntesis va el intervalo del 95 %.

## Cómo funciona

1. El audio se corta en trozos de 5 segundos.
2. Cada trozo se convierte en un espectrograma mel: una imagen del sonido.
3. Una red EfficientNet, que partió de pesos de ImageNet, se ajustó completa con nuestros audios.
4. Se promedian las respuestas de los trozos y sale una sola por grabación.

El ciclo de entrenamiento es propio (`src/entrenar.py`): loss, backprop, ajuste de pesos y validación en cada época.

## Cómo evitamos engañarnos

- **Reparto por autor.** Nadie que haya grabado queda a la vez en entrenamiento y en prueba. Si no, el modelo podría reconocer el micrófono y no el canto.
- **El examen se mira una sola vez.** El modelo y el umbral se escogen con validación. `evaluar.py` no deja repetir el examen.
- **Aves que nunca oyó.** El "no la conozco" se prueba con especies que no están en el modelo.
- **Comparaciones.** El mismo modelo desde cero, sin ruido y contra una red pequeña.
- **Margen de error siempre a la vista.** En la calle se sortea por autor, porque una persona aportó casi la mitad de los audios.

## Reproducir

Requiere Python 3.12. Con GPU NVIDIA en Windows, instalar primero PyTorch con CUDA:

```
uv venv --python 3.12 .venv
uv pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu126
uv pip install -r requirements.txt
```

Los datos no están en el repositorio. Se bajan con su autor y su licencia:

```
python src/descargar.py                       # primera tanda de cantos, sin clave
curl -L -o data/ruido/esc50.zip --create-dirs https://github.com/karolpiczak/ESC-50/archive/refs/heads/master.zip
python src/descargar.py --max 220 --ampliar   # segunda tanda, solo para entrenar
python src/datos.py                           # trozos de 5 s y reparto por autor
```

Entrenar y medir:

```
python src/entrenar.py --nombre R1-ajuste-ruido
python src/evaluar.py                          # validación
python src/ruido.py                            # curva de ruido
python src/evaluar.py --parte examen --final   # una sola vez
```

Usar el modelo ya entrenado, en CPU y sin internet:

```
python src/predecir.py canto.wav
python app/app.py
```

## Qué hay en cada carpeta

| Carpeta | Contenido |
|---|---|
| `src/` | Descarga, preparación, entrenamiento y evaluación del modelo de sonido |
| `pesos/` | Pesos del modelo final |
| `runs/` | Configuración, métricas por época, curvas y evaluación de cada corrida |
| `scripts/` | Modelo de fotos |
| `app/` | Demo en Gradio |
| `data/` | Listas de audios con autor, licencia y reparto |

## Limitaciones

- Reconoce 23 aves. En Bogotá hay muchas más.
- Da una respuesta por audio. Si cantan varias aves a la vez, solo dice una.
- Golondrina, chamicero, los dos picaflores y chisga andina tienen pocos audios, y sus cifras son menos seguras.
- La prueba de la calle no tiene audios de paloma, petirrojo ni torcaza.
- El ruido de entrenamiento viene de ESC-50: trae tráfico, pero también lluvia, perros y sonidos de casa.

## Qué se hizo antes del evento

La víspera se armó un plan inicial, se instaló el entorno y se hizo un ensayo con audio sintético. Los datos, el código de este repositorio y los entrenamientos son del día del evento.

## Equipo

- **David Bajonero:** modelo de sonido.
- **Luis Ángel:** prueba de la calle y comparación con BirdNET.
- **Juan Manuel Triviño:** app y diseño.
- **Camilo Márquez:** modelo de fotos.

Los autores de cada grabación están en [CREDITOS.md](CREDITOS.md).
