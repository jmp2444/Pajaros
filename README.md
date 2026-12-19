# ¿Quién canta?

**Un modelo que reconoce 23 aves de Bogotá por su canto, entrenado en un día y en un portátil.**

BACKPROP Hackathon 2026 · Reto AI for Science · 19 de diciembre de 2026

- **Pruébalo:** https://quiencanta.davidbajonero.com
- **Modelos en Hugging Face:** https://huggingface.co/RicardoDRBC/quien-canta

Colombia es el país con más especies de aves del mundo, y muchas se oyen antes de verse. Este modelo oye un audio y dice qué ave canta. Si no está seguro, responde "no la conozco".

La pregunta que nos hicimos no fue solo cuánto acierta. Fue **cuánto aguanta cuando sale del laboratorio**: con ruido de fondo, con celulares de otras personas y con aves que nunca oyó.

## Resultados

### Modelo de sonido

| Prueba | Grabaciones | Acierta a la primera | Entre las 3 primeras | F1 macro |
|---|---|---|---|---|
| Validación, para escoger el modelo | 244 | 82,8 % (77,9 a 87,3) | 91,0 % | 0,798 |
| **Examen, mirado una sola vez** | 267 | **78,6 %** (73,8 a 83,5) | 89,5 % | 0,757 |
| **La calle, celulares en Bogotá** | 394 | **65,0 %** (58,5 a 69,7) | 83,5 % | 0,565 |

BirdNET, el modelo de la Universidad de Cornell, acierta el 83,8 % en los mismos audios de la calle. Aprendió con muchísimos más datos y pudo haber oído algunos. Es una referencia, no un modelo nuestro.

### Qué aportó cada decisión, en el examen

| Modelo | Acierta a la primera | F1 macro |
|---|---|---|
| **R6: fine-tuning, ruido y el doble de audios (el elegido)** | **78,6 %** | **0,757** |
| R1: fine-tuning con ruido | 75,7 % | 0,733 |
| R3: fine-tuning sin ruido | 67,4 % | 0,638 |
| R2: desde cero, con ruido | 65,5 % | 0,597 |
| R4: CNN pequeña, desde cero | 25,5 % | 0,228 |

### El hallazgo: entrenar con ruido

R1 y R3 aprendieron con los mismos audios. Solo cambia que R1 los oyó mezclados con ruido de fondo. En validación limpia quedan cerca: 78,3 % y 75,4 %. Con el ruido más fuerte que el canto, R1 acierta el 71 % y R3 el 34 %. En el examen, sin ruido añadido, R1 también gana: 75,7 % contra 67,4 %.

![Curva de ruido](runs/evaluacion/valida/ruido.png)

### «No la conozco»

Con aves que nunca oyó, el modelo se abstiene en el 46,7 % de las grabaciones de Xeno-canto (90) y en el 61,5 % de las de la calle (143). Es su punto más débil: todavía confunde muchas aves nuevas con alguna de las suyas.

### Modelo de fotos

Acierta a la primera el 70,3 % (67,9 a 85,2) de 468 fotos de examen y el 77,0 % en validación. Una primera versión, que solo entrenaba la última capa, dio 60,0 % en ese mismo examen. La segunda se entrenó después de ver ese número; se escogió solo con validación.


Las cifras de sonido son por grabación, solo con aves, y de personas que el modelo nunca oyó al entrenar. Entre paréntesis va el intervalo del 95 %.

### Extra: 50 aves

Un modelo aparte, que partió del de 23 aves, reconoce 50. Acierta a la primera el 76,2 % (72,8 a 79,8) de 593 grabaciones de validación. No tiene examen y no es el de la demo.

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
python src/entrenar.py --nombre R6-b0-mas-datos
python src/evaluar.py                          # validación
python src/ruido.py                            # curva de ruido
python src/evaluar.py --parte examen --final   # una sola vez
```

Usar el modelo ya entrenado, en CPU y sin internet:

```
python src/predecir.py canto.wav
python app/app.py
```

Armar la página pública (necesita `npm pack onnxruntime-web` descomprimido en `web/package`):

```
python web/construir.py --corrida R6-b0-mas-datos
```

## Qué hay en cada carpeta

| Carpeta | Contenido |
|---|---|
| `src/` | Descarga, preparación, entrenamiento y evaluación del modelo de sonido |
| `pesos/` | Pesos del modelo final |
| `runs/` | Configuración, métricas por época, curvas y evaluación de cada corrida |
| `imagen/` | Modelo de fotos: entrenamiento, lista con autores y resultados |
| `notebooks/`, `scripts/` | Descarga, reparto y primera versión del modelo de fotos |
| `web/` | Página pública: los dos modelos corren en el navegador |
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

Usamos Claude Code como apoyo para programar. Los modelos los entrenamos nosotros.

Los autores de cada grabación están en [CREDITOS.md](CREDITOS.md).
