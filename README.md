<div align="center">

# ¿Quién canta?

**Reconocimiento de 23 aves de Bogotá por su canto y por foto, entrenado en un día y en un portátil.**

![BACKPROP Hackathon 2026](https://img.shields.io/badge/BACKPROP_Hackathon-2026-1f6feb)
![Reto](https://img.shields.io/badge/Reto-AI_for_Science-2ea44f)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-EfficientNet--B0-EE4C2C?logo=pytorch&logoColor=white)
![Hugging Face](https://img.shields.io/badge/Hugging_Face-modelos-FFD21E?logo=huggingface&logoColor=black)

[**Probar la demo**](https://quiencanta.davidbajonero.com) · [**Modelos en Hugging Face**](https://huggingface.co/RicardoDRBC/quien-canta) · [**Créditos de los datos**](CREDITOS.md)

</div>

---

## Resumen

Colombia es el país con más especies de aves del mundo, y muchas se oyen antes de verse. **¿Quién canta?** oye un audio, o mira una foto, y dice cuál de 23 aves de Bogotá es. Si no está seguro, responde **«no la conozco»**.

La pregunta del proyecto no fue solo cuánto acierta, sino **cuánto aguanta cuando sale del laboratorio**: con ruido de fondo, con celulares de otras personas y con aves que nunca oyó.

| | |
|---|---|
| **Evento** | BACKPROP Hackathon 2026 · 19 de diciembre de 2026 |
| **Reto** | AI for Science |
| **Especies** | 23 aves de Bogotá (+ clase «sin ave») · ver [`especies.csv`](especies.csv) |
| **Datos** | 3.441 cantos de Xeno-canto · 394 audios de la calle (iNaturalist) · 2.968 fotos (iNaturalist) |
| **Modelos** | EfficientNet-B0 para sonido (espectrogramas mel) y para fotos |
| **Demo** | Web: los dos modelos corren en el navegador con ONNX · App local en Gradio |

## Contenido

- [Resultados principales](#resultados-principales)
- [Cómo funciona](#cómo-funciona)
- [Cómo evitamos engañarnos](#cómo-evitamos-engañarnos)
- [Demo](#demo)
- [Reproducir](#reproducir)
- [Estructura del repositorio](#estructura-del-repositorio)
- [Limitaciones y trabajo futuro](#limitaciones-y-trabajo-futuro)
- [Equipo](#equipo)
- [Créditos y reconocimientos](#créditos-y-reconocimientos)

## Resultados principales

> Cifras de sonido por grabación, solo con aves y de personas que el modelo nunca oyó al entrenar. Entre paréntesis, el intervalo de confianza del 95 %.

### Modelo de sonido (R6, el elegido)

| Prueba | Grabaciones | Acierta a la primera | Entre las 3 primeras | F1 macro |
|---|---|---|---|---|
| Validación, para escoger el modelo | 244 | 82,8 % (77,9 a 87,3) | 91,0 % | 0,798 |
| **Examen, mirado una sola vez** | 267 | **78,6 %** (73,8 a 83,5) | 89,5 % | 0,757 |
| **La calle, celulares en Bogotá** | 394 | **65,0 %** (58,5 a 69,7) | 83,5 % | 0,565 |

Como referencia, BirdNET (Universidad de Cornell) acierta el 83,8 % en los mismos audios de la calle. Aprendió con muchísimos más datos y pudo haber oído algunos de ellos; no es un modelo nuestro.

### Qué aportó cada decisión (examen)

| Corrida | Descripción | Acierta a la primera | F1 macro |
|---|---|---|---|
| **R6** | **Fine-tuning, ruido y el doble de audios (el elegido)** | **78,6 %** | **0,757** |
| R1 | Fine-tuning con ruido | 75,7 % | 0,733 |
| R3 | Fine-tuning sin ruido | 67,4 % | 0,638 |
| R2 | Desde cero, con ruido | 65,5 % | 0,597 |
| R4 | CNN pequeña, desde cero | 25,5 % | 0,228 |

### El hallazgo: entrenar con ruido

R1 y R3 aprendieron con los mismos audios; solo cambia que R1 los oyó mezclados con ruido de fondo. En validación limpia quedan cerca (78,3 % y 75,4 %). **Con el ruido más fuerte que el canto, R1 acierta el 71 % y R3 el 34 %.** En el examen, sin ruido añadido, R1 también gana: 75,7 % contra 67,4 %.

<p align="center"><img src="runs/evaluacion/valida/ruido.png" alt="Acierto de cada modelo a medida que sube el ruido" width="640"></p>

### «No la conozco»

Con aves que nunca oyó, el modelo se abstiene en el 46,7 % de las grabaciones de Xeno-canto (90) y en el 61,5 % de las de la calle (143). Es su punto más débil: todavía confunde muchas aves nuevas con alguna de las suyas.

### Modelo de fotos

EfficientNet-B0 ajustada con 1.783 fotos, la mitad dañadas a propósito (baja resolución, compresión y cambios de luz) para que aguante fotos de celular.

| Versión | Examen (468 fotos) | Validación |
|---|---|---|
| **Red completa con aumentación de baja calidad** | **70,3 %** (67,9 a 85,2) | 77,0 % |
| Primera versión, solo la última capa | 60,0 % | — |

La segunda versión se entrenó después de ver el 60,0 %, pero se escogió solo con validación. Curvas y matriz de confusión en [`imagen/`](imagen/).

### Extra: 50 aves

Un modelo aparte, que partió del de 23 aves, reconoce 50 y acierta a la primera el 76,2 % (72,8 a 79,8) de 593 grabaciones de validación. No tiene examen y no es el de la demo.

## Cómo funciona

```
audio ──► trozos de 5 s ──► espectrograma mel ──► EfficientNet-B0 ──► promedio por grabación ──► ave o «no la conozco»
foto  ──────────────────────────────────────────► EfficientNet-B0 ──────────────────────────────► ave
```

1. El audio se corta en trozos de 5 segundos.
2. Cada trozo se convierte en un espectrograma mel: una imagen del sonido.
3. Una EfficientNet, que partió de pesos de ImageNet, se ajustó completa con nuestros audios mezclados con ruido de ciudad (ESC-50).
4. Se promedian las respuestas de los trozos y sale una sola por grabación. Si la confianza no supera el umbral medido en validación, responde «no la conozco».

El ciclo de entrenamiento es propio ([`src/entrenar.py`](src/entrenar.py)): loss, backprop, ajuste de pesos y validación en cada época.

<p align="center"><img src="runs/asi_ve_el_modelo.png" alt="Espectrogramas mel: así ve el modelo cada canto" width="720"></p>

## Cómo evitamos engañarnos

- **Reparto por autor.** Nadie que haya grabado o fotografiado queda a la vez en entrenamiento y en prueba. Si no, el modelo podría reconocer el micrófono o el lugar y no el ave.
- **El examen se mira una sola vez.** El modelo y el umbral se escogen con validación. [`src/evaluar.py`](src/evaluar.py) no deja repetir el examen.
- **La calle.** 394 audios grabados en Bogotá por 76 personas en iNaturalist, nunca usados para entrenar.
- **Aves que nunca oyó.** El «no la conozco» se prueba con especies que no están en el modelo (barranquero, guacharaca colombiana, tucán, entre otras).
- **Comparaciones.** El mismo modelo desde cero, sin ruido y contra una red pequeña.
- **Margen de error siempre a la vista.** En la calle el intervalo se sortea por autor, porque una persona aportó casi la mitad de los audios.

## Demo

- **Web pública:** [quiencanta.davidbajonero.com](https://quiencanta.davidbajonero.com). Los dos modelos corren en el navegador; ni el audio ni la foto salen del dispositivo.
- **App local (Gradio):** muestra las tres aves más probables, su foto, datos curiosos con fuente y una alerta si la especie está amenazada (UICN). Ver [`app/LEEME.md`](app/LEEME.md).

## Reproducir

### Entorno

Requiere Python 3.12. Con GPU NVIDIA en Windows, instalar primero PyTorch con CUDA:

```bash
uv venv --python 3.12 .venv
uv pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu126
uv pip install -r requirements.txt
```

### Datos

Los datos no están en el repositorio. Se descargan con su autor y su licencia:

```bash
python src/descargar.py                       # primera tanda de cantos, sin clave
curl -L -o data/ruido/esc50.zip --create-dirs https://github.com/karolpiczak/ESC-50/archive/refs/heads/master.zip
python src/descargar.py --max 220 --ampliar   # segunda tanda, solo para entrenar
python src/datos.py                           # trozos de 5 s y reparto por autor
```

### Entrenar y medir

```bash
python src/entrenar.py --nombre R6-b0-mas-datos
python src/evaluar.py                          # validación
python src/ruido.py                            # curva de ruido
python src/evaluar.py --parte examen --final   # una sola vez
```

### Usar el modelo entrenado (CPU, sin internet)

```bash
python src/predecir.py canto.wav
python app/app.py
```

### Armar la página pública

Necesita `npm pack onnxruntime-web` descomprimido en `web/package`:

```bash
python web/construir.py --corrida R6-b0-mas-datos
```

## Estructura del repositorio

| Carpeta | Contenido |
|---|---|
| [`src/`](src/) | Descarga, preparación, entrenamiento y evaluación del modelo de sonido |
| [`pesos/`](pesos/) | Pesos del modelo final |
| [`runs/`](runs/) | Configuración, métricas por época, curvas y evaluación de cada corrida |
| [`imagen/`](imagen/) | Modelo de fotos: entrenamiento, lista con autores y resultados |
| [`notebooks/`](notebooks/), [`scripts/`](scripts/) | Descarga, reparto y primera versión del modelo de fotos |
| [`evaluacion/`](evaluacion/) | Prueba de la calle y comparación con BirdNET |
| [`resultados/`](resultados/) | Resultados por modelo para la app |
| [`web/`](web/) | Página pública: los dos modelos corren en el navegador |
| [`app/`](app/) | Demo en Gradio |
| [`data/`](data/) | Listas de audios con autor, licencia y reparto |
| [`artes/`](artes/) | Guion de la presentación y QR de la demo |

## Limitaciones y trabajo futuro

**Limitaciones**

- Reconoce 23 aves. En Bogotá hay muchas más.
- Da una respuesta por audio. Si cantan varias aves a la vez, solo dice una.
- Golondrina, chamicero, los dos picaflores y chisga andina tienen pocos audios, y sus cifras son menos seguras.
- La prueba de la calle no tiene audios de paloma, petirrojo ni torcaza.
- El ruido de entrenamiento viene de ESC-50: trae tráfico, pero también lluvia, perros y sonidos de casa.

**Trabajo futuro**

- Llevar el modelo de 50 aves a examen y a la demo.
- Mejorar el «no la conozco».
- Distinguir varias aves que cantan al mismo tiempo.
- Analizar grabaciones largas de parques y humedales.
- Llevar las observaciones confirmadas a eBird, siempre con la aprobación de la persona.

## Equipo

<p align="center"><img src="app/hackaton/equipo.jpg" alt="El equipo en la hackatón" width="560"></p>

| Integrante | GitHub | Aporte |
|---|---|---|
| **David Bajonero** | [@davidricardobc](https://github.com/davidricardobc) | Modelo de sonido, entrenamientos y página web |
| **Luis Ángel** | [@onls294](https://github.com/onls294) | Prueba de la calle, comparación con BirdNET y fichas de cada ave con sus fuentes |
| **Juan Manuel Triviño** | [@jmp2444](https://github.com/jmp2444) | App de la demo y diseño visual |
| **Juan Camilo Márquez** | [@Camilo-COL](https://github.com/Camilo-COL) | Modelo de fotos: propuso unir sonido e imagen, armó el dataset de fotos y la aumentación con fotos dañadas |

## Créditos y reconocimientos

- **Cantos:** [Xeno-canto](https://xeno-canto.org). **Audios de la calle y fotos:** [iNaturalist](https://www.inaturalist.org). Los autores y licencias de cada archivo están en [CREDITOS.md](CREDITOS.md).
- **Ruido de fondo:** [ESC-50](https://github.com/karolpiczak/ESC-50).
- **Referencia:** [BirdNET](https://birdnet.cornell.edu), Universidad de Cornell.

**Qué se hizo antes del evento.** La víspera se armó un plan inicial, se instaló el entorno y se hizo un ensayo con audio sintético. Los datos, el código de este repositorio y los entrenamientos son del día del evento.

Usamos Claude Code como apoyo para programar. Los modelos los entrenamos nosotros.
