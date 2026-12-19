# AvesIA — Identificación inteligente de aves por canto e imagen

> Proyecto para hackatón: prototipo de inteligencia artificial multimodal que identifica especies de aves usando audio, imagen o ambas entradas.

---

## 1. Pitch de 30 segundos

**AvesIA** es un sistema de inteligencia artificial que identifica especies de aves a partir de su canto, de una fotografía o combinando ambas fuentes de información.

La innovación del proyecto está en convertir el canto del ave en un **espectrograma Mel**, es decir, una imagen del sonido. Eso permite usar redes neuronales convolucionales tanto para analizar audio como para analizar fotografías.

Nuestro prototipo demuestra cómo la IA puede apoyar la educación ambiental, la observación de aves y el monitoreo de biodiversidad mediante una solución modular, escalable y accesible.

---

## 2. Problema

Identificar aves no es una tarea sencilla:

- muchas especies tienen colores y formas muy parecidas;
- algunas aves se escuchan, pero no se dejan ver;
- otras se observan solo durante unos segundos;
- el canto puede variar según la región, la edad o el contexto;
- las personas aficionadas no siempre tienen conocimientos suficientes para identificarlas;
- los equipos de investigación ambiental necesitan analizar grandes cantidades de grabaciones y fotografías.

En la práctica, la imagen y el audio aportan información complementaria. Una fotografía puede ser insuficiente si el ave está lejos, escondida o mal iluminada. Un audio también puede ser insuficiente si hay ruido o varias aves cantando a la vez.

**La oportunidad:** combinar visión artificial y análisis acústico para mejorar la identificación automática de especies.

---

## 3. Solución propuesta

AvesIA es un clasificador multimodal que acepta tres tipos de consulta:

```text
Solo audio     → identifica el ave por su canto
Solo imagen    → identifica el ave por su apariencia
Audio + imagen → combina ambas evidencias para mejorar la predicción
```

El sistema convierte cada entrada en un tensor que puede ser procesado por redes neuronales convolucionales:

```text
Audio (.wav)
   ↓
Espectrograma Mel
   ↓
CNN de audio
   ↓
Probabilidad por especie ─────┐
                              ├→ Fusión → especie final
Imagen (.jpg)                 │
   ↓                          │
CNN / ResNet50                │
   ↓                          │
Probabilidad por especie ─────┘
```

---

## 4. Propuesta de valor

### Para observadores de aves

Permite identificar especies incluso cuando solo se escucha el canto o cuando la fotografía no es suficientemente clara.

### Para educación

Convierte el proyecto en una herramienta didáctica para enseñar biodiversidad, inteligencia artificial, visión artificial y procesamiento de señales.

### Para monitoreo ambiental

Facilita el análisis inicial de grandes volúmenes de grabaciones o imágenes recopiladas en campo.

### Para ciencia ciudadana

Puede integrarse en aplicaciones donde la ciudadanía suba audios o fotografías y contribuya a mapas de biodiversidad.

---

## 5. Diferenciación del proyecto

La mayoría de los prototipos sencillos utilizan una sola modalidad: solamente imagen o solamente audio.

AvesIA se diferencia porque:

1. **es multimodal:** puede usar audio, imagen o ambos;
2. **es modular:** cada modelo puede entrenarse y evaluarse por separado;
3. **es interpretable:** el espectrograma permite visualizar qué tipo de señal está analizando la red;
4. **es escalable:** se pueden agregar nuevas especies sin cambiar la arquitectura general;
5. **usa transfer learning:** aprovecha modelos preentrenados para obtener buenos resultados con menos datos;
6. **es viable dentro de una hackatón:** el MVP puede limitarse a pocas especies y ampliarse después.

---

## 6. Usuarios objetivo

- observadores de aves aficionados;
- estudiantes y docentes;
- guías de ecoturismo;
- organizaciones ambientales;
- investigadores de biodiversidad;
- proyectos de ciencia ciudadana;
- centros de educación ambiental.

---

## 7. Alcance del MVP en la hackatón

El MVP se centra en:

- clasificar entre 3 y 5 especies de aves;
- usar audios organizados por especie;
- convertir audios a espectrogramas Mel;
- entrenar una CNN sencilla para audio;
- usar transfer learning con ResNet50 para imágenes;
- combinar las probabilidades mediante fusión tardía;
- mostrar una demostración con audio, imagen y ambas entradas.

### Prioridades del desarrollo

| Prioridad | Funcionalidad | Objetivo |
|---|---|---|
| Imprescindible | Clasificador de audio por especie | Demostrar que el sonido puede analizarse como imagen |
| Imprescindible | Clasificador de imagen por especie | Reutilizar visión artificial y transfer learning |
| Imprescindible | Predicción con audio o imagen | Mostrar flexibilidad del sistema |
| Deseable | Fusión audio + imagen | Mostrar el valor multimodal |
| Deseable | Matriz de confusión | Evaluar errores por especie |
| Opcional | Interfaz con Streamlit o Gradio | Mejorar la experiencia de demostración |
| Opcional | Mapa o registro de observaciones | Mostrar potencial de producto |

---

## 8. Tecnologías utilizadas

| Tecnología | Para qué se usa | Por qué se eligió |
|---|---|---|
| **Python** | Lenguaje principal del proyecto | Tiene un ecosistema maduro para IA, datos y audio |
| **TensorFlow** | Entrenamiento de redes neuronales | Framework robusto para deep learning |
| **Keras** | Construcción de modelos | API clara y rápida para prototipos |
| **CNN / Conv2D** | Extracción de patrones | Detecta patrones locales en imágenes y espectrogramas |
| **ResNet50** | Clasificación de imágenes | Red preentrenada que reduce tiempo y datos necesarios |
| **Transfer learning** | Reutilización de conocimiento | Permite aprovechar pesos aprendidos en ImageNet |
| **Librosa** | Procesamiento de audio | Permite cargar audio y calcular espectrogramas Mel |
| **SoundFile** | Lectura de archivos de audio | Biblioteca eficiente para formatos de sonido |
| **NumPy** | Manipulación de tensores | Base del cálculo numérico en Python |
| **Pandas** | Organización de metadatos | Facilita manejar archivos, especies y resultados |
| **Matplotlib** | Visualización | Muestra espectrogramas, curvas y ejemplos |
| **scikit-learn** | Métricas de evaluación | Calcula accuracy, precision, recall, F1 y matriz de confusión |
| **Jupyter Notebook** | Experimentación y exposición | Permite mostrar código, gráficos y resultados juntos |
| **Streamlit o Gradio** | Demo opcional | Permite crear una interfaz sencilla para el jurado |

---

## 9. Cómo se usa cada tecnología

### Python

Python conecta todo el pipeline: lectura de archivos, transformación de audio, carga de imágenes, entrenamiento de modelos y evaluación.

### TensorFlow y Keras

Se utilizan para crear las redes neuronales, compilar los modelos, entrenar con los datos y generar predicciones.

Las capas principales son:

- `Conv2D`: extrae patrones locales;
- `MaxPooling2D`: reduce dimensiones y conserva información relevante;
- `GlobalAveragePooling2D`: resume los mapas de características;
- `Dense`: realiza la clasificación;
- `Dropout`: reduce el sobreajuste;
- `softmax`: produce probabilidades por especie.

### Librosa

Librosa transforma el audio en una representación adecuada para la CNN.

El proceso es:

1. cargar el audio;
2. convertirlo a 22.050 Hz;
3. ajustar todos los audios a una duración fija;
4. calcular el espectrograma Mel;
5. normalizarlo;
6. entregarlo a la CNN como si fuera una imagen.

### ResNet50

ResNet50 se usa como extractor de características visuales. La base viene preentrenada con ImageNet y se congela para aprovechar su conocimiento previo.

Encima de la base se añade una pequeña red que aprende a distinguir las especies seleccionadas.

### scikit-learn

Se usa para evaluar el sistema de forma más completa que con accuracy solamente. Permite responder preguntas como:

- ¿qué especies se confunden más?
- ¿el modelo falla más con audio o con imagen?
- ¿qué clase tiene menos recall?
- ¿la fusión mejora la clasificación?

---

## 10. Arquitectura técnica

```text
                 ┌────────────────────┐
Audio .wav ─────►│ Preprocesamiento   │
                 │ - resampling       │
                 │ - duración fija    │
                 │ - espectrograma Mel│
                 └─────────┬──────────┘
                           │
                           ▼
                 ┌────────────────────┐
                 │ CNN de audio       │
                 └─────────┬──────────┘
                           │
                           ▼
                 Probabilidades por especie
                           │
                           ├──────────────┐
                                          ▼
                               ┌────────────────────┐
                               │ Fusión tardía      │
                               └─────────┬──────────┘
                                          │
                                          ▼
                                   Especie final
                                          │
                           ┌──────────────┘
                           ▼
                 Probabilidades por especie
                           ▲
                 ┌─────────┴──────────┐
                 │ CNN / ResNet50     │
                 └─────────▲──────────┘
                           │
                 ┌─────────┴──────────┐
Imagen .jpg ────►│ Preprocesamiento   │
                 │ - resize 224×224   │
                 │ - normalización    │
                 └────────────────────┘
```

---

## 11. Procesamiento de audio

La pieza clave del proyecto es transformar sonido en imagen.

Un archivo `.wav` representa cómo cambia la amplitud del sonido en el tiempo. Esa señal no tiene la estructura bidimensional que espera una CNN 2D. Por eso se calcula un espectrograma Mel.

El espectrograma muestra:

- en el eje vertical: frecuencias;
- en el eje horizontal: tiempo;
- en la intensidad: energía del sonido.

Ejemplo de interpretación:

```text
Tiempo →
┌────────────────────┐
│      ____          │  Frecuencias altas
│   __/    \__       │
│__/          \____  │
│                    │  Frecuencias bajas
└────────────────────┘
```

Los cantos de aves generan patrones visibles en el espectrograma:

- líneas horizontales;
- trinos repetidos;
- subidas y bajadas de frecuencia;
- pulsos cortos;
- armónicos.

La CNN aprende a asociar esos patrones con cada especie.

---

## 12. Modelo de audio

Una arquitectura inicial puede ser:

```python
cnn_audio = keras.Sequential([
    keras.layers.Input(shape=(128, 431, 1)),

    keras.layers.Conv2D(16, 3, padding="same", activation="relu"),
    keras.layers.MaxPooling2D(2),

    keras.layers.Conv2D(32, 3, padding="same", activation="relu"),
    keras.layers.MaxPooling2D(2),

    keras.layers.Conv2D(64, 3, padding="same", activation="relu"),
    keras.layers.GlobalAveragePooling2D(),

    keras.layers.Dense(64, activation="relu"),
    keras.layers.Dropout(0.3),
    keras.layers.Dense(num_clases, activation="softmax"),
])
```

### Qué aprende este modelo

- Las primeras capas detectan cambios simples de energía y frecuencia.
- Las capas intermedias detectan patrones temporales más complejos.
- Las capas finales combinan esa información para asignar una especie.

---

## 13. Modelo de imagen

Para imágenes se utiliza transfer learning con ResNet50:

```python
base_resnet = keras.applications.ResNet50(
    include_top=False,
    weights="imagenet",
    input_shape=(224, 224, 3),
)

base_resnet.trainable = False
```

La base preentrenada extrae características generales. Las capas nuevas aprenden la tarea específica de clasificar aves.

### Por qué transfer learning es importante en una hackatón

- reduce el tiempo de entrenamiento;
- requiere menos datos;
- suele producir mejores resultados que una CNN entrenada desde cero;
- permite dedicar más tiempo a la demo, validación y presentación.

---

## 14. Fusión de predicciones

Cuando ambas entradas están disponibles, se combinan las probabilidades:

```python
p_final = w_audio * p_audio + (1 - w_audio) * p_imagen
```

Ejemplo con igual peso:

```python
p_final = 0.5 * p_audio + 0.5 * p_imagen
```

Si el modelo de imagen funciona mejor en validación, se le puede dar más peso:

```python
p_final = 0.3 * p_audio + 0.7 * p_imagen
```

La especie final será la clase con mayor probabilidad combinada.

### Ventaja para la exposición

Este mecanismo es fácil de explicar y demuestra razonamiento de producto: el sistema no depende de una única fuente de información.

---

## 15. Datos necesarios

El dataset puede organizarse así:

```text
data/
└── birds/
    ├── audio/
    │   ├── train/
    │   │   ├── especie_1/
    │   │   ├── especie_2/
    │   │   └── especie_3/
    │   ├── validation/
    │   └── test/
    └── images/
        ├── train/
        │   ├── especie_1/
        │   ├── especie_2/
        │   └── especie_3/
        ├── validation/
        └── test/
```

### Posibles fuentes

- Xeno-canto para audios de aves;
- CUB-200-2011 para imágenes;
- NABirds para imágenes;
- grabaciones o fotografías propias.

### Regla importante

Las carpetas de audio e imagen deben usar los mismos nombres de especies. Por ejemplo:

```text
cardenal
mirlo
colibri
```

Si una fuente usa nombres comunes y otra nombres científicos, hay que crear una tabla de equivalencias.

---

## 16. Evaluación del prototipo

No basta con mostrar accuracy. Para convencer al jurado hay que demostrar que entendemos la calidad del sistema.

Métricas recomendadas:

- accuracy general;
- precision por especie;
- recall por especie;
- F1-score;
- matriz de confusión;
- comparación entre audio, imagen y fusión.


### Gráficos recomendados para la demo

1. forma de onda de un audio;
2. espectrograma Mel;
3. ejemplos de imágenes por especie;
4. curvas de entrenamiento y validación;
5. matriz de confusión;
6. ejemplo de predicción correcta;
7. ejemplo de error y explicación del error.

---

## 17. Demostración sugerida

La demo debe ser simple, visual y controlada. No conviene depender de una grabación en vivo porque el ruido de la sala puede afectar el resultado.

### Flujo de demo recomendado

1. Mostrar una fotografía de un ave.
2. Reproducir su canto.
3. Mostrar la forma de onda.
4. Mostrar el espectrograma Mel.
5. Ejecutar la predicción solo con audio.
6. Ejecutar la predicción solo con imagen.
7. Ejecutar la predicción combinada.
8. Mostrar las probabilidades por especie.

### Ejemplo de salida

```text
Entrada: audio + imagen

Modelo de audio:
- cardenal: 78%
- mirlo: 15%
- colibrí: 7%

Modelo de imagen:
- cardenal: 91%
- mirlo: 6%
- colibrí: 3%

Predicción combinada:
cardenal — confianza 86%
```

### Plan B por si falla la demo en vivo

Preparar con antelación:

- capturas de pantalla;
- un video corto;
- una celda de notebook ya ejecutada;
- audios e imágenes de prueba guardados localmente.

---

## 18. Impacto del proyecto

### Impacto educativo

Ayuda a acercar la biodiversidad y la inteligencia artificial a estudiantes y personas sin experiencia técnica.

### Impacto ambiental

Puede servir como base para sistemas de monitoreo de especies y detección de cambios en poblaciones de aves.

### Impacto científico

Facilita el preprocesamiento de grandes volúmenes de datos recogidos por grabadoras y cámaras en campo.

### Impacto social

Puede integrarse en iniciativas de ciencia ciudadana para que más personas participen en la observación y conservación de aves.

---

## 19. Escalabilidad

Después de la hackatón, el proyecto puede crecer en varias direcciones:

- aumentar el número de especies;
- añadir datos regionales;
- entrenar modelos específicos por país o ecosistema;
- usar EfficientNet o modelos especializados en audio;
- implementar detección de varios cantos simultáneos;
- añadir geolocalización de observaciones;
- crear una aplicación móvil;
- conectar el sistema con bases de datos de biodiversidad;
- crear una API pública;
- incorporar aprendizaje activo para mejorar con nuevas observaciones validadas.

---

## 20. Riesgos y mitigaciones

| Riesgo | Impacto | Mitigación |
|---|---|---|
| Pocos datos por especie | Bajo rendimiento | Empezar con 3–5 especies y usar transfer learning |
| Ruido en audios | Predicciones incorrectas | Normalizar, recortar silencio y aplicar aumentación |
| Especies visualmente parecidas | Confusión del modelo | Combinar imagen con audio |
| Cantos parecidos | Confusión acústica | Usar más datos y augmentación específica |
| Desbalance de clases | Sesgo hacia especies frecuentes | Balancear dataset o usar pesos por clase |
| Fuga de datos | Métricas artificialmente altas | Separar por grabación original, no por fragmento |
| Fallo de demo en vivo | Mala experiencia del jurado | Grabar video y preparar resultados precargados |

---

## 21. Narrativa recomendada para convencer al jurado

Durante la exposición conviene repetir estas ideas:

1. **“Convertimos el canto de las aves en una imagen que la red neuronal sí puede entender.”**
2. **“El sistema no obliga al usuario a elegir entre foto o audio: puede usar cualquiera de los dos, o ambos.”**
3. **“La combinación de modalidades hace el sistema más robusto en condiciones reales.”**
4. **“El MVP es pequeño, pero la arquitectura está diseñada para escalar a más especies y regiones.”**
5. **“No solo mostramos un modelo: mostramos un caso de uso ambiental, educativo y social.”**

---

## 22. Guión de exposición de 5 minutos

### Minuto 1 — Problema

“Identificar aves es difícil. A veces solo vemos al ave un segundo; otras veces no la vemos, pero sí la escuchamos. Las herramientas que dependen de una sola fuente de información fallan en condiciones reales.”

### Minuto 2 — Solución

“AvesIA identifica especies usando audio, imagen o ambas. La clave es transformar el sonido en un espectrograma Mel, que podemos tratar como una imagen.”

### Minuto 3 — Tecnología

“Usamos Python, TensorFlow y Keras. Para el audio entrenamos una CNN sobre espectrogramas. Para la imagen usamos ResNet50 con transfer learning. Cuando hay ambas entradas, combinamos sus probabilidades.”

### Minuto 4 — Demo

Mostrar audio, espectrograma, imagen y predicción final. Esta parte debe ser visual y rápida.

### Minuto 5 — Impacto y cierre

“El prototipo usa pocas especies, pero la arquitectura puede escalar. El sistema tiene aplicaciones en educación, ecoturismo, ciencia ciudadana y monitoreo ambiental. Nuestro objetivo es convertir el canto y la imagen de las aves en datos útiles para entender y proteger la biodiversidad.”

---

## 23. Guión de exposición de 3 minutos

Si el tiempo es más corto:

1. **30 segundos:** problema.
2. **30 segundos:** solución y diferenciación.
3. **45 segundos:** arquitectura y tecnologías.
4. **60 segundos:** demostración.
5. **15 segundos:** impacto y cierre.

Frase final sugerida:

> “AvesIA demuestra que la inteligencia artificial no solo puede reconocer objetos en imágenes: también puede escuchar la biodiversidad.”

---

## 24. Criterios de evaluación de la hackatón

| Criterio | Cómo lo cubre el proyecto |
|---|---|
| Innovación | Une audio e imagen en un mismo sistema de clasificación |
| Impacto | Aplicaciones ambientales, educativas y científicas |
| Viabilidad técnica | MVP acotado a pocas especies y modelos conocidos |
| Calidad técnica | CNN, transfer learning, validación y métricas |
| Demo | Predicciones visuales y comprensibles para el público |
| Escalabilidad | Arquitectura preparada para más especies y nuevas modalidades |
| Trabajo en equipo | Pipeline dividido en datos, audio, imagen, fusión y presentación |

---

## 25. Posibles preguntas del jurado y respuestas

### ¿Por qué no usar directamente el audio en bruto?

Se puede hacer con CNN 1D, pero el espectrograma Mel representa mejor la relación entre frecuencia y tiempo. Además, permite reutilizar CNN 2D y visualizar qué está analizando el modelo.

### ¿Por qué usar ResNet50?

Porque viene preentrenada y ya conoce patrones visuales generales. En una hackatón es más eficiente adaptar una red existente que entrenar una red profunda desde cero.

### ¿Qué pasa si el audio tiene ruido?

El ruido puede afectar la predicción. Por eso se normalizan los audios, se ajusta la duración y pueden aplicarse técnicas de aumentación. La fusión con imagen también ayuda cuando una modalidad es poco fiable.

### ¿Qué pasa si hay varias aves cantando?

El MVP actual asume una especie dominante por audio. Como mejora futura se puede plantear detección multietiqueta o separación de fuentes.

### ¿Cómo evitan que el modelo memorice?

Separando entrenamiento, validación y prueba correctamente. En audio, además, los fragmentos de una misma grabación no deben repartirse entre train y validation.

### ¿Cómo escalaría el sistema?

Agregando más datos, aumentando el número de especies, usando modelos más potentes y desplegando una API o aplicación móvil.

---

## 26. Mensaje de cierre

**AvesIA** no es solamente un clasificador. Es una demostración de cómo la inteligencia artificial puede unir visión y sonido para acercarnos a la naturaleza.

El prototipo es pequeño, pero la idea es escalable: más especies, más regiones, más datos y una aplicación accesible para educación, ciencia ciudadana y conservación ambiental.

> “Si podemos enseñar a una máquina a escuchar y reconocer la biodiversidad, también podemos ayudar a más personas a descubrirla y protegerla.”

---

## 27. Checklist antes de exponer

- [ ] Tener 3–5 especies seleccionadas.
- [ ] Preparar audios cortos y limpios para la demo.
- [ ] Preparar imágenes claras para la demo.
- [ ] Ejecutar previamente todas las celdas del notebook.
- [ ] Guardar capturas de los espectrogramas.
- [ ] Guardar capturas de las predicciones.
- [ ] Preparar video o capturas por si falla la demo en vivo.
- [ ] Completar tabla de métricas.
- [ ] Ensayar exposición de 3 y 5 minutos.
- [ ] Asignar quién explica problema, tecnología, demo e impacto.

---

## 28. Información pendiente de completar

Antes de la presentación final hay que completar:

- nombre oficial del equipo;
- integrantes y roles;
- especies seleccionadas;
- fuente exacta del dataset;
- métricas obtenidas;
- capturas o enlaces de la demo;
- limitaciones observadas durante las pruebas.
