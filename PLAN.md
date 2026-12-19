# ¿Quién canta? Plan del equipo

BACKPROP Hackathon 2026, reto **AI for Science**. Este es el plan vigente. Junta las ideas de Camilo (`EXPOSICION_PROYECTO_AVES.md`), de Luis Ángel (`docs/PLAN_QUIEN_CANTA.md`) y de David. Si algo no coincide, manda este archivo.

## La idea en 30 segundos

**Entrenado con grabaciones del mundo. Probado en la calle, hoy.**

- Entrenamos un modelo propio que oye 5 segundos de audio y dice cuál de 23 aves de Bogotá está cantando.
- Si no está seguro, dice "no la conozco".
- Otros equipos pueden traer aves y mostrar un solo número de acierto. Nosotros mostramos **cuánto baja el acierto al sacar el modelo a la calle**, y si entrenarlo con ruido de ciudad lo arregla. Ese resultado sirve salga como salga.
- Uso real: censos de aves, monitoreo de parques y humedales, ciencia ciudadana.

**La regla del evento:** hay que entrenar pesos propios. Llamar una API o usar un modelo ya hecho no cuenta.

## Lo que decidimos

- **Dos modelos propios: sonido y fotos.** El de sonido es el principal. El de fotos lo lleva Camilo y entra a la demo si está listo a las 2:15.
- **Mismas 23 aves en los dos**, con los mismos nombres científicos.
- **Cada modelo se mide por separado.** No decimos que juntos aciertan más si no lo medimos.
- **23 aves**, no 3 a 5: hay datos de sobra y el resultado dice más.
- **Python 3.12 para todos.** Sonido en PyTorch, porque usa la GPU en Windows. Fotos en TensorFlow/Keras, para aprovechar el código de Camilo. Demo en Gradio.
- **En la demo se usan audios ya grabados**, para no depender del ruido de la sala.
- **Trabajo futuro, en una diapositiva:** eBird, exportar listas, informes de grabaciones largas y juego para colegios.

## Quién hace qué (propuesta)

| Puesto | Persona | Responsable de | Sus archivos |
|---|---|---|---|
| **1. Entrenamiento** | David (PC con GPU) | Modelo de sonido, curva de ruido, pesos, README y presentación | `src/descargar.py`, `src/audio.py`, `src/datos.py`, `src/entrenar.py`, `src/ruido.py`, `pesos/modelo.pt`, `runs/`, `README.md`, `CREDITOS.md` |
| **2. Calle y evaluación** | Luis Ángel | Prueba de la calle, métricas, BirdNET, fichas con fuente y reloj | `src/calle.py`, `src/evaluar.py`, `data/calle.csv`, `app/fichas.json` |
| **3. Demo y artes** | Juan Manuel | App, fotos, diapositivas y video de respaldo | `app/`, `artes/` |
| **4. Modelo de fotos** | Camilo | Fotos, modelo de imagen, curvas, pesos y guion | `imagen/`, `pesos/imagen.keras` |

Cada quien toca solo sus archivos. Si necesitas un cambio en otro, pídeselo a su dueño.

### Puesto 1. Entrenamiento (David)

1. Bajar las grabaciones por GBIF, sin clave. **Listo: 1.752 audios.**
2. Separar por **autor de la grabación**: ningún autor queda a la vez en entrenamiento y en prueba.
3. Entrenar en fila, una corrida a la vez:
   - R1: EfficientNet-B0 con fine-tuning y ruido de ciudad (el nuestro).
   - R2: el mismo, desde cero.
   - R3: fine-tuning sin ruido.
   - R4: la CNN pequeña que propuso Camilo, desde cero y con audio.
4. Subir `pesos/modelo.pt` apenas termine R1.
5. Curva de ruido: cuánto baja el acierto a 20, 10, 5 y 0 dB.
6. README con los pasos para reproducir, y `CREDITOS.md`.

### Puesto 2. Calle y evaluación (Luis Ángel)

1. Bajar de iNaturalist los audios de nuestras aves en Bogotá y escribir `data/calle.csv`. Son **solo para probar, nunca para entrenar**. Quitar los que coincidan en autor y fecha con `data/manifiesto.csv`.
2. Escribir `src/evaluar.py`: top-1, top-3, F1 macro, matriz de confusión e intervalo de confianza del 95 %. Cada ave con su número de audios.
3. Escoger con validación el umbral de "no la conozco" y medirlo con las aves que nunca se entrenan.
4. `app/fichas.json`: nombre, dos datos curiosos y categoría de la UICN, cada dato con su fuente.
5. BirdNET sobre los mismos audios, solo como comparación.
6. Preguntar ya a los organizadores la hora de las demos y cómo se entrega. Avisar 30 y 10 minutos antes de cada corte.

### Puesto 3. Demo y artes (Juan Manuel)

1. App en Gradio con dos pestañas, sonido y foto. Muestra el espectrograma, las 3 aves más probables y la foto, o "no la conozco".
2. Empezar con un **modelo falso** que responda al azar. Cuando lleguen los pesos solo se cambia esa función.
3. **Alerta** si el ave está amenazada. Dice "posible", muestra a quién avisar y no envía nada sola.
4. Tiene que correr sin internet. Fotos con licencia libre y crédito al autor.
5. 6 diapositivas: título, problema y datos, cómo entrenamos, examen contra calle, dónde falla, cierre con créditos.
6. Video de respaldo de 40 segundos.

### Puesto 4. Modelo de fotos (Camilo)

El notebook de gatos y perros es la base: se cambia la salida de 2 clases a 23 y se entrena con fotos de nuestras aves.

1. Bajar unas 60 fotos por ave de iNaturalist (`photos=true`, `quality_grade=research`, `photo_license=cc0,cc-by,cc-by-nc`). Si alguna no llega a 60, se usan las que haya. Guardar autor, licencia y enlace en `imagen/fotos.csv`.
2. Separar por **autor de la foto**: 70 % entrena, 15 % valida, 15 % examen.
3. Cambiar la última capa a `Dense(23, activation="softmax")` y la loss a `categorical_crossentropy`.
4. Primero **ResNet50 congelada**: fue la mejor en el notebook (97,9 % contra 58,3 % de la CNN desde cero). Sin GPU, pasar cada foto una sola vez por ResNet50, guardar el resultado y entrenar solo la capa final.
5. Entregar curvas de loss, top-1, F1 macro, matriz de confusión y `pesos/imagen.keras`.
6. Guion de 3 minutos y preguntas del jurado, a partir de su documento.

## Las 23 aves

| Zona | Aves |
|---|---|
| Calle | mirla patinaranja (*Turdus fuscater*), copetón (*Zonotrichia capensis*), torcaza (*Zenaida auriculata*), colibrí chillón (*Colibri coruscans*), paloma (*Columba livia*), cucarachero (*Troglodytes aedon*), sirirí (*Tyrannus melancholicus*), chamón (*Molothrus bonariensis*), golondrina (*Orochelidon murina*), jilguero aliblanco (*Spinus psaltria*) |
| Barrio y cerros | picaflor negro (*Diglossa humeralis*), picaflor canela (*Diglossa sittoides*), sinsonte (*Mimus gilvus*), petirrojo (*Pyrocephalus rubinus*), alcaraván (*Vanellus chilensis*), azulejo (*Thraupis episcopus*) |
| Sabana | chamicero (*Synallaxis subpudica*), elaenia montañera (*Elaenia frantzii*), piranga abejera (*Piranga rubra*), chisga andina (*Spinus spinescens*) |
| Con historia | toche (*Icterus chrysater*), tingua bogotana (*Rallus semiplumbeus*, vulnerable), cucarachero de pantano (*Cistothorus apolinari*, en peligro) |

- Hay una clase más: `sin_ave` (ruido de ciudad).
- Las categorías de amenaza son de la UICN, tomadas de iNaturalist. Se confirman en la fuente antes de decirlas en la demo.
- Cambian de nombre según la fuente. Cucarachero: *T. aedon* en Xeno-canto y *T. musculus* en iNaturalist. Petirrojo: buscar también *P. obscurus*. En nuestros archivos siempre va el nombre de la tabla.
- En Xeno-canto bajamos entre 35 y 80 grabaciones por ave. En iNaturalist no hay audios de Bogotá de torcaza, paloma ni petirrojo, y varias aves tienen muy pocos: la prueba de la calle se reporta con el número de audios de cada una.
- **Nunca se entrenan**, para probar el "no la conozco": barranquero, guacharaca colombiana y tucán.

## Acuerdos para que todo encaje

- **Audio:** mono, 32.000 Hz, trozos de 5 segundos.
- **Espectrograma:** mel de 128 bandas, `n_fft` 2048, `hop` 512, de 150 a 15.000 Hz, en dB con tope de 80, normalizado por trozo. Todos importan `src/audio.py`; nadie hace su propia versión.
- **Función de cada modelo:** `predecir(ruta)` recibe un audio o una foto y devuelve una lista de `(nombre_cientifico, probabilidad)` de mayor a menor.
- **`pesos/modelo.pt`:** trae la red, los pesos y la lista de especies en el orden de las salidas.
- **`data/calle.csv` y `data/hoy.csv`:** `archivo, especie, autor, licencia, url`. La especie va con nombre científico.
- **Predicciones para evaluar:** CSV con `archivo, especie_real` y una columna de probabilidad por especie.

## Horario

Supone demos a las 3:30 p. m. Si es otra hora: modelo congelado 75 minutos antes y repo congelado 30 minutos antes.

| Hora | 1. Entrenamiento | 2. Calle y evaluación | 3. Demo y artes | 4. Fotos |
|---|---|---|---|---|
| **Ya a 12:15** | Trozos y R1 | iNaturalist, `calle.csv` | App con modelo falso | Fotos y `fotos.csv` |
| **12:15 a 1:15** | Sube pesos de R1, lanza R2 | `evaluar.py`, fichas | Modelo de sonido real, alerta | ResNet50 entrenada, sube pesos |
| **1:15 a 2:15** | R3, R4 y curva de ruido | Mide R1 y R2, umbral | Conecta fotos, diapositivas | Mide y ajusta |
| **2:15** | **Modelo congelado** | Examen y calle, una sola vez | Video de respaldo | Cifras y guion |
| **3:00** | **Repo congelado** | Ensayo | Ensayo | Ensayo con cronómetro |

Almuerzo por turnos. El PC de David no se desconecta ni se queda solo.

**Si vamos tarde, se recorta en este orden:** BirdNET, después R4, después el modelo de fotos, después la curva de ruido. Nunca se recorta: R1, las curvas, la métrica final, los pesos y una demo con archivo.

## Reglas del repo

- `git pull --rebase` antes de cada `git push`. Commits pequeños, cada uno con sus archivos: `git add ruta/del/archivo`, nunca `git add .`
- No se suben audios, claves ni archivos `.env`. El repo es público.
- Cada audio lleva autor y licencia. Casi todas son de uso no comercial y algunas no permiten obras derivadas: la licencia de cada audio está en `data/manifiesto.csv`.
- Los números se reportan como salgan, con su intervalo.
- Lo que se hizo la víspera se declara en el README: un plan inicial, la instalación y un ensayo con audio sintético. El código y el entrenamiento se hacen hoy.

## Qué se entrega

- [ ] Repo con instrucciones para reproducir el entrenamiento
- [ ] Curvas de loss y validación, y métrica final
- [ ] Pesos del modelo
- [ ] Demo de 3 minutos y diapositivas

## Para arrancar

```
git clone https://github.com/jmp2444/Pajaros.git
cd Pajaros
uv venv --python 3.12 .venv
```

Python **3.12** para todos. Si no tienes `uv`, instala Python 3.12 y usa `python -m venv .venv`.

Si usas un asistente de IA, pégale esto y cambia el número:

> Lee PLAN.md. Yo soy el puesto N. Haz solo las tareas de ese puesto, toca solo sus archivos y respeta la sección "Acuerdos para que todo encaje". Empieza por la tarea 1 y avísame al terminar cada una.
