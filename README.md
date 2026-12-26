<div align="center">

# ¿Quién canta?

**Sistema de clasificación bioacústica y visual de 23 especies de aves de Bogotá, desarrollado y entrenado en una jornada sobre hardware de consumo.**

![BACKPROP Hackathon 2026](https://img.shields.io/badge/BACKPROP_Hackathon-2026-1f6feb)
![Reto](https://img.shields.io/badge/Reto-AI_for_Science-2ea44f)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-EfficientNet--B0-EE4C2C?logo=pytorch&logoColor=white)
![Hugging Face](https://img.shields.io/badge/Hugging_Face-modelos-FFD21E?logo=huggingface&logoColor=black)

[**Probar la página (aves del mundo)**](https://quiencanta.davidbajonero.com) · [**Demo de la hackatón (23 aves)**](https://quiencanta.davidbajonero.com/hackathon/) · [**Modelos en Hugging Face**](https://huggingface.co/RicardoDRBC/quien-canta) · [**Créditos de los datos**](CREDITOS.md)

</div>

---

## Resumen

Colombia alberga la mayor diversidad de aves del planeta, y una fracción considerable de ellas se detecta antes por su vocalización que por observación directa. **¿Quién canta?** es un sistema de clasificación multimodal que identifica, a partir de una grabación de audio o de una fotografía, a cuál de 23 especies de aves de Bogotá corresponde la muestra. El clasificador acústico incorpora un mecanismo de **rechazo por confianza** (*open-set recognition*): cuando la probabilidad máxima no supera un umbral calibrado, el sistema responde **«no la conozco»** en lugar de forzar una predicción.

El objetivo del proyecto no se limita a maximizar la exactitud en condiciones controladas, sino a **cuantificar la robustez del modelo ante cambio de dominio**: ruido ambiental, dispositivos de captura heterogéneos (teléfonos móviles de terceros) y especies ausentes del conjunto de entrenamiento.

| | |
|---|---|
| **Evento** | BACKPROP Hackathon 2026 · 19 de diciembre de 2026 |
| **Reto** | AI for Science |
| **Clases** | 23 especies de aves de Bogotá (+ clase de fondo «sin ave») · ver [`especies.csv`](especies.csv) |
| **Datos** | 3.441 grabaciones de Xeno-canto · 394 grabaciones de campo (iNaturalist) · 2.968 fotografías (iNaturalist) |
| **Arquitectura** | EfficientNet-B0 preentrenada en ImageNet, ajustada por completo (*full fine-tuning*) para espectrogramas mel y para imágenes RGB |
| **Despliegue** | Inferencia en el navegador mediante ONNX Runtime Web · aplicación local en Gradio |

## Contenido

- [Resultados principales](#resultados-principales)
- [Arquitectura y pipeline](#arquitectura-y-pipeline)
- [Protocolo de evaluación](#protocolo-de-evaluación)
- [Demo](#demo)
- [Reproducibilidad](#reproducibilidad)
- [Estructura del repositorio](#estructura-del-repositorio)
- [Limitaciones y trabajo futuro](#limitaciones-y-trabajo-futuro)
- [Extensión: aves del mundo](#extensión-aves-del-mundo)
- [Equipo y contribuciones](#equipo-y-contribuciones)
- [Créditos y reconocimientos](#créditos-y-reconocimientos)

## Resultados principales

> Métricas acústicas agregadas por grabación, restringidas a especies conocidas y calculadas sobre autores no vistos durante el entrenamiento. Entre paréntesis se indica el intervalo de confianza del 95 % estimado por *bootstrap*.

### Modelo acústico (R6, configuración seleccionada)

| Partición | Grabaciones | Exactitud top-1 | Exactitud top-3 | F1 macro |
|---|---|---|---|---|
| Validación (selección de modelo) | 244 | 82,8 % (77,9 a 87,3) | 91,0 % | 0,798 |
| **Prueba (evaluación única)** | 267 | **78,6 %** (73,8 a 83,5) | 89,5 % | 0,757 |
| **Campo: grabaciones móviles en Bogotá** | 394 | **65,0 %** (58,5 a 69,7) | 83,5 % | 0,565 |

Como línea base externa, BirdNET (Cornell Lab of Ornithology) alcanza una exactitud top-1 del 83,8 % sobre el mismo conjunto de campo. Dicho modelo fue entrenado con un volumen de datos varios órdenes de magnitud mayor y no puede descartarse que parte de estas grabaciones forme parte de su conjunto de entrenamiento; se reporta únicamente como referencia.

### Estudio de ablación (partición de prueba)

| Corrida | Configuración | Exactitud top-1 | F1 macro |
|---|---|---|---|
| **R6** | **Fine-tuning + aumentación con ruido + conjunto de entrenamiento ampliado (seleccionada)** | **78,6 %** | **0,757** |
| R1 | Fine-tuning + aumentación con ruido | 75,7 % | 0,733 |
| R3 | Fine-tuning sin aumentación con ruido | 67,4 % | 0,638 |
| R2 | Entrenamiento desde inicialización aleatoria, con ruido | 65,5 % | 0,597 |
| R4 | CNN convolucional ligera (3 bloques), desde cero | 25,5 % | 0,228 |

### Hallazgo principal: aumentación con ruido ambiental

R1 y R3 comparten datos, arquitectura e hiperparámetros; la única diferencia es que R1 se entrena con mezcla de ruido de fondo a una relación señal-ruido (SNR) aleatoria entre 0 y 20 dB. En validación sin ruido ambos modelos presentan un desempeño cercano (78,3 % y 75,4 %). **Bajo condiciones de SNR negativa (ruido de mayor energía que la vocalización), R1 conserva una exactitud del 71 %, mientras que R3 desciende al 34 %.** En la partición de prueba, sin ruido añadido, R1 también supera a R3: 75,7 % frente a 67,4 %.

<p align="center"><img src="runs/evaluacion/valida/ruido.png" alt="Exactitud de cada modelo en función del nivel de ruido" width="640"></p>

### Rechazo de especies desconocidas

El umbral de rechazo se fija sobre la distribución de confianza de validación, de modo que acepte el 90 % de las grabaciones de especies conocidas. Con especies no vistas, el modelo se abstiene en el 46,7 % de las grabaciones de Xeno-canto (90) y en el 61,5 % de las de campo (143). Este es el componente con mayor margen de mejora: una proporción significativa de especies desconocidas sigue asignándose con alta confianza a alguna clase conocida.

### Modelo visual

EfficientNet-B0 ajustada por completo con 1.783 fotografías a 224 × 224 px. La mitad de las imágenes de entrenamiento se degrada de forma sintética (reducción de resolución, compresión JPEG con calidad entre 20 y 70 y alteraciones de iluminación) para aproximar la distribución de fotografías tomadas con teléfonos móviles. Se complementa con `RandomResizedCrop`, volteo horizontal, `ColorJitter`, `RandomErasing`, mixup y *label smoothing* (0,05), con optimizador AdamW (lr = 4·10⁻⁴) y política OneCycle.

| Versión | Prueba (468 fotografías) | Validación |
|---|---|---|
| **Red completa con aumentación de degradación** | **70,3 %** (67,9 a 85,2) | 77,0 % |
| Primera versión, ajuste exclusivo de la capa de clasificación | 60,0 % | — |

La segunda versión se desarrolló tras observar el 60,0 % de la primera, pero su selección se realizó exclusivamente con la partición de validación. Las curvas de aprendizaje y la matriz de confusión están disponibles en [`imagen/`](imagen/).

### Extensión: 50 especies

Un modelo independiente, inicializado a partir de los pesos del clasificador de 23 especies (*transfer learning* con nueva capa de salida), reconoce 50 especies y obtiene una exactitud top-1 del 76,2 % (72,8 a 79,8) sobre 593 grabaciones de validación. Este modelo no ha sido evaluado en la partición de prueba y no se utiliza en la demo.

## Arquitectura y pipeline

```
audio ──► segmentos de 5 s ──► espectrograma log-mel ──► EfficientNet-B0 ──► agregación por grabación ──► especie o «no la conozco»
imagen ─────────────────────────────────────────────────► EfficientNet-B0 ────────────────────────────► especie
```

1. **Preprocesamiento.** El audio se remuestrea a 32 kHz en mono y se segmenta en ventanas de 5 s (160.000 muestras).
2. **Representación.** Cada segmento se transforma en un espectrograma mel de 128 bandas (150–15.000 Hz, `n_fft` = 2048, `hop` = 512), convertido a dB con rango dinámico limitado a 80 dB y normalizado por segmento. El tensor resultante tiene dimensión 1 × 128 × 313.
3. **Modelo.** EfficientNet-B0 (`timm`) inicializada con pesos de ImageNet y adaptada a un canal de entrada, con *dropout* de 0,3. Se ajusta la red completa durante 15 épocas con AdamW (lr = 5·10⁻⁴, *weight decay* = 10⁻²), política OneCycle, precisión mixta (FP16), entropía cruzada con *label smoothing* (0,05) y muestreo ponderado por clase (∝ 1/√n) para mitigar el desbalance.
4. **Aumentación.** Desplazamiento circular temporal, mezcla con ruido ambiental de ESC-50 a SNR aleatoria (0–20 dB), mixup (β = 0,4) y SpecAugment (enmascaramiento en frecuencia y en tiempo).
5. **Inferencia.** Las probabilidades *softmax* de los segmentos se promedian para obtener una única predicción por grabación. Si la confianza máxima no supera el umbral calibrado en validación, la muestra se rechaza como desconocida.

El ciclo de entrenamiento está implementado de forma explícita en [`src/entrenar.py`](src/entrenar.py): propagación hacia adelante, cálculo de la función de pérdida, retropropagación, actualización de parámetros y validación por época, con selección del mejor punto de control exclusivamente por la métrica de validación.

<p align="center"><img src="runs/asi_ve_el_modelo.png" alt="Espectrogramas mel: representación de entrada del modelo para cada especie" width="720"></p>

## Protocolo de evaluación

- **Partición agrupada por autor.** Ningún autor (grabador o fotógrafo) aparece simultáneamente en entrenamiento y en evaluación. Esto evita la fuga de información por características del dispositivo, del micrófono o del entorno de captura, que el modelo podría aprender en lugar de la especie.
- **Evaluación única sobre la partición de prueba.** Tanto el modelo como el umbral de rechazo se seleccionan exclusivamente con validación. [`src/evaluar.py`](src/evaluar.py) impide ejecutar la evaluación final sobre prueba más de una vez.
- **Conjunto de campo fuera de distribución.** 394 grabaciones realizadas en Bogotá por 76 autores de iNaturalist, nunca utilizadas durante el entrenamiento, que miden la generalización a condiciones reales.
- **Evaluación de conjunto abierto.** El mecanismo de rechazo se valida con especies ausentes del modelo (barranquero, guacharaca colombiana, tucán, entre otras).
- **Ablaciones controladas.** Se compara el mismo modelo entrenado desde cero, sin aumentación con ruido y frente a una arquitectura convolucional ligera.
- **Cuantificación de la incertidumbre.** Todas las métricas se reportan con intervalos de confianza. En el conjunto de campo, el *bootstrap* se realiza por autor, dado que un único contribuyente aporta cerca de la mitad de las grabaciones.

## Demo

- **Aplicación web pública:** [quiencanta.davidbajonero.com/hackathon](https://quiencanta.davidbajonero.com/hackathon/). Ambos modelos, exportados a ONNX, se ejecutan íntegramente en el navegador mediante ONNX Runtime Web; ni el audio ni la imagen abandonan el dispositivo del usuario.
- **Aplicación local (Gradio):** presenta las tres especies más probables con sus probabilidades, una fotografía de referencia, información descriptiva con fuentes citadas y una alerta de estado de conservación según la Lista Roja de la UICN. Ver [`app/LEEME.md`](app/LEEME.md).

## Reproducibilidad

### Entorno

Requiere Python 3.12. En Windows con GPU NVIDIA, se debe instalar primero PyTorch con soporte CUDA:

```bash
uv venv --python 3.12 .venv
uv pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu126
uv pip install -r requirements.txt
```

### Datos

Los datos no se distribuyen con el repositorio. Los scripts los descargan conservando la autoría y la licencia de cada archivo:

```bash
python src/descargar.py                       # primer lote de grabaciones (sin clave de API)
curl -L -o data/ruido/esc50.zip --create-dirs https://github.com/karolpiczak/ESC-50/archive/refs/heads/master.zip
python src/descargar.py --max 220 --ampliar   # segundo lote, exclusivo para entrenamiento
python src/datos.py                           # segmentación en ventanas de 5 s y partición por autor
```

### Entrenamiento y evaluación

```bash
python src/entrenar.py --nombre R6-b0-mas-datos
python src/evaluar.py                          # validación y calibración del umbral
python src/ruido.py                            # curva de robustez frente al ruido
python src/evaluar.py --parte examen --final   # evaluación única sobre la partición de prueba
```

### Inferencia con el modelo entrenado (CPU, sin conexión)

```bash
python src/predecir.py canto.wav
python app/app.py
```

### Construcción de la aplicación web

Requiere el paquete `onnxruntime-web` (obtenido con `npm pack onnxruntime-web`) descomprimido en `web/package`:

```bash
python web/construir.py --corrida R6-b0-mas-datos
```

## Estructura del repositorio

| Carpeta | Contenido |
|---|---|
| [`src/`](src/) | Adquisición de datos, preprocesamiento, entrenamiento y evaluación del modelo acústico |
| [`pesos/`](pesos/) | Pesos del modelo final |
| [`runs/`](runs/) | Configuración, métricas por época, curvas de aprendizaje y evaluación de cada corrida |
| [`imagen/`](imagen/) | Modelo visual: entrenamiento, inventario de imágenes con autoría y resultados |
| [`notebooks/`](notebooks/), [`scripts/`](scripts/) | Adquisición y partición de imágenes, y primera versión del modelo visual |
| [`evaluacion/`](evaluacion/) | Evaluación en campo y comparación con BirdNET |
| [`resultados/`](resultados/) | Resultados por modelo consumidos por la aplicación |
| [`web/`](web/) | Aplicación web pública con inferencia en el cliente |
| [`app/`](app/) | Aplicación de demostración en Gradio |
| [`data/`](data/) | Inventarios de grabaciones con autoría, licencia y partición asignada |
| [`artes/`](artes/) | Guion de la presentación y código QR de la demo |

## Limitaciones y trabajo futuro

**Limitaciones**

- La cobertura taxonómica se restringe a 23 especies, una fracción reducida de la avifauna de Bogotá.
- El sistema es de etiqueta única por grabación: ante vocalizaciones simultáneas de varias especies, solo reporta una.
- Golondrina, chamicero, los dos picaflores y chisga andina cuentan con pocas muestras, por lo que sus métricas presentan mayor varianza.
- El conjunto de campo no contiene grabaciones de paloma, petirrojo ni torcaza.
- El ruido de aumentación proviene de ESC-50, que incluye tráfico pero también lluvia, ladridos y sonidos domésticos, por lo que no representa de forma exclusiva el paisaje sonoro urbano.

**Trabajo futuro**

- Evaluar el modelo de 50 especies sobre la partición de prueba e integrarlo en la demo.
- Mejorar la detección de especies desconocidas (p. ej., calibración de temperatura, métodos basados en energía o en distancia en el espacio de *embeddings*).
- Abordar la clasificación multietiqueta para vocalizaciones simultáneas.
- Procesar grabaciones de larga duración en parques y humedales mediante detección temporal de eventos.
- Integrar las observaciones confirmadas con eBird, siempre con el consentimiento explícito del usuario.

## Extensión: aves del mundo

Después de la hackathon, el sistema se amplió de 23 a las **11.131 especies** de aves de la lista AviList 2025. No es una red entrenada desde cero: son capas propias encima de cinco redes abiertas y congeladas (BirdNET+ V3.0.1, Perch 2, Bio-DINO, BioCLIP 2.5 y el modelo geográfico de BirdNET).

<!-- resultados -->
**Reconoció 8.661 especies de aves**, el 79 % de las 10.976 que viven hoy: las acertó de primera, al menos una vez, con cantos y fotos recientes de personas que no entrenaron nada de esa especie, y sabiendo dónde y cuándo se tomaron. En 8.501 acertó la mitad de las veces o más. Sin decirle el lugar son 8.149 y 7.724. En la página, que no usa la red grande, son 8.562 y 8.323 con lugar. De 3.049 solo había una o dos pruebas. Otras 2.012 no quedaron en ningún examen: de la mayoría no hay un canto ni una foto reciente de alguien que no haya entrenado.

| Con qué | Especies con prueba | Acertó alguna vez | Acertó la mitad o más | Alguna vez, sin lugar |
|---|---|---|---|---|
| Canto | 2.753 | 2.346 (85 %) | 2.307 (84 %) | 2.278 (83 %) |
| Foto, en la página | 8.837 | 8.445 (96 %) | 8.183 (93 %) | 7.757 (88 %) |
| Foto, en el computador | 8.837 | 8.544 (97 %) | 8.381 (95 %) | 7.992 (90 %) |
| Canto o foto, en la página | 8.964 | 8.562 (96 %) | 8.323 (93 %) | 7.953 (89 %) |
| Canto o foto, en el computador | 8.964 | 8.661 (97 %) | 8.501 (95 %) | 8.149 (91 %) |
| Canto o foto, en la página, aves de Colombia | 1.432 | 1.394 (97 %) | 1.358 (95 %) | 1.340 (94 %) |
| Canto o foto, en el computador, aves de Colombia | 1.432 | 1.407 (98 %) | 1.386 (97 %) | 1.359 (95 %) |

Qué tan seguido acierta de primera, con el lugar puesto y entre paréntesis el intervalo de 95 %:

| Examen | Muestras | Especies | Por especie | Entre las 5 primeras | Como lo hace la gente | Por especie, sin lugar | Como la gente, sin lugar |
|---|---|---|---|---|---|---|---|
| Canto, parejo | 4.811 | 2.725 | **78,4 %** (76,1 a 80,5) | 90,4 % | 85,1 % (80,9 a 88,8) | 75,4 % | 84,3 % |
| Canto, aves comunes | 1.603 | 430 | **85,6 %** (83,1 a 88,2) | 96,4 % | 86,7 % (84,4 a 89,0) | 85,7 % | 86,0 % |
| Foto en la página | 16.491 | 6.522 | **89,6 %** (88,9 a 90,3) | 96,3 % | 88,0 % (86,1 a 89,8) | 77,4 % | 76,8 % |
| Foto en la página, solo tomadas desde agosto | 6.672 | 4.408 | **88,4 %** (87,3 a 89,4) | 95,9 % | 83,7 % (79,6 a 87,7) | 76,4 % | 70,4 % |
| Foto en la página, especies raras | 4.837 | 2.315 | **83,4 %** (82,2 a 84,7) | 95,0 % | 86,4 % (85,2 a 87,7) | 64,8 % | 72,7 % |
| Foto en el computador | 16.491 | 6.522 | **92,1 %** (91,5 a 92,6) | 97,4 % | 93,0 % (91,5 a 94,4) | 83,6 % | 90,2 % |
| Foto en el computador, solo tomadas desde agosto | 6.672 | 4.408 | **91,5 %** (90,6 a 92,3) | 97,1 % | 89,9 % (86,2 a 93,0) | 83,5 % | 86,7 % |
| Foto en el computador, especies raras | 4.837 | 2.315 | **87,4 %** (86,1 a 88,5) | 97,1 % | 88,7 % (87,5 a 90,0) | 69,3 % | 76,3 % |

### Frente al modelo de la hackathon

Las grabaciones de campo de Bogotá con que se midió el modelo de 23 aves: 388, de 20 especies y 74 personas; una sola hizo 184. Quedaron fuera las 6 que este modelo usó para entrenar o calibrar. Aquí los dos contestan siempre un ave, sin rechazos. Es una referencia y no un examen limpio: casi todas son de antes de abril de 2026, y las redes de partida pudieron oírlas al entrenarse.

| Modelo | Acierta de primera | Entre las 3 primeras | Por especie |
|---|---|---|---|
| El de la hackathon, entre 23 aves | **68,3 %** (61,7 a 73,6) | 84,5 % | 61,5 % |
| Este, entre las mismas 23 | **88,7 %** (86,1 a 93,1) | 97,2 % | 85,0 % |
| Este, entre las 11.131 | **80,4 %** (77,8 a 86,6) | 92,3 % | 74,5 % |
| Este, entre las 11.131, diciendo que es en Bogotá | **86,1 %** (83,6 a 91,1) | 95,4 % | 79,7 % |

<!-- fin resultados -->

- **Página:** <https://quiencanta.davidbajonero.com>, en `web/publico/mundo/`. Canto, foto y lugar en el navegador; nada sale del dispositivo.
- **En el computador:** `abrir_mundo.cmd`, con una red de fotos más grande.
- **Método, resultados completos, límites y cómo repetirlo:** [`mundo/README.md`](mundo/README.md). **Créditos:** [`mundo/CREDITOS.md`](mundo/CREDITOS.md).

Las cifras de esta extensión no se comparan con las de arriba: el examen es otro y las especies también.

## Equipo y contribuciones

<p align="center"><img src="app/hackaton/equipo.jpg" alt="El equipo en la hackatón" width="560"></p>

| Integrante | GitHub | Contribución técnica |
|---|---|---|
| **David Bajonero** | [@davidricardobc](https://github.com/davidricardobc) | Diseño e implementación del pipeline acústico: adquisición de datos, extracción de espectrogramas mel, ciclo de entrenamiento, estrategia de aumentación, estudio de ablación y calibración del umbral de rechazo. Exportación de los modelos a ONNX y desarrollo de la aplicación web con inferencia en el navegador. |
| **Luis Ángel** | [@onls294](https://github.com/onls294) | Construcción del conjunto de evaluación en campo a partir de iNaturalist, evaluación fuera de distribución, comparación con la línea base BirdNET y elaboración de las fichas descriptivas de cada especie con fuentes verificadas. |
| **Juan Manuel Triviño** | [@jmp2444](https://github.com/jmp2444) | Desarrollo de la aplicación de demostración en Gradio: integración de los modelos, lógica de presentación de resultados y diseño de la interfaz de usuario. |
| **Juan Camilo Márquez** | [@Camilo-COL](https://github.com/Camilo-COL) | Propuesta del enfoque multimodal (audio e imagen). Construcción del conjunto de imágenes, diseño de la aumentación por degradación sintética y entrenamiento del modelo visual. Autor de la arquitectura CNN ligera utilizada como referencia en la ablación. |

## Créditos y reconocimientos

- **Grabaciones:** [Xeno-canto](https://xeno-canto.org). **Grabaciones de campo e imágenes:** [iNaturalist](https://www.inaturalist.org). La autoría y la licencia de cada archivo se detallan en [CREDITOS.md](CREDITOS.md).
- **Ruido ambiental:** [ESC-50](https://github.com/karolpiczak/ESC-50).
- **Línea base:** [BirdNET](https://birdnet.cornell.edu), Cornell Lab of Ornithology.

**Trabajo previo al evento.** La víspera se elaboró un plan inicial, se configuró el entorno de desarrollo y se realizó una prueba de humo con audio sintético. La adquisición de datos, el código de este repositorio y los entrenamientos se realizaron durante el evento.

Se utilizó Claude Code como herramienta de asistencia a la programación. El diseño experimental y el entrenamiento de los modelos fueron realizados por el equipo.
