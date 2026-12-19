# ¿Quién canta? Plan del equipo para BACKPROP (sáb 19 dic)

Para David, Juan Manuel y Luis. Junta tres cosas: la propuesta de David (`RESUMEN-PARA-LUIS.md`), la preparación de anoche
(`preparacion-backprop-19dic.md`) y lo que se midió hoy en las fuentes de audio. **Al final está la lista de decisiones que
tomamos los tres.**

**Repo del equipo:** https://github.com/jmp2444/Pajaros. Es público y se creó hoy a las 10:29, así que encaja con la regla de
armarlo todo desde cero en el evento. **A las 11:00 ya tiene** README, `EXPOSICION_PROYECTO_AVES.md` y un notebook de CNN: ver
la sección 11.

Las cifras se midieron hoy entre las 10:30 y las 10:45. Etiquetas: **[OFICIAL]** sale de la fuente misma; **[SECUNDARIA]** de un
tercero; **[INFERIDO]** lo deduce Claude; **[SIN COMPROBAR]** alguien lo dijo y no se ha mirado.

---

## 1. Qué cambió desde anoche

| | Preparación de anoche | Propuesta de David (hoy) |
|---|---|---|
| Aves | Magdalena Medio (BirdCLEF+ 2025, 146 aves) | **Bogotá, unas 20 especies** (mirla, copetón, torcaza, colibrí chillón, sirirí…) |
| Datos | Kaggle, adjuntos al notebook | **Xeno-canto + iNaturalist**, con crédito a cada autor |
| Dónde se entrena | Kaggle (T4) | **Portátil de David con GPU**, con Claude Code |
| El giro | Línea de tiempo sobre una grabación de campo | **Tres exámenes, de fácil a difícil** (internet → calle → grabado hoy) y el "no la conozco" |
| Rol de Luis | Validación, métricas y repo | Campo, oído, diapositivas, usuario cero, reloj y, si programa, BirdNET y análisis de errores |

**La propuesta de David es mejor para la demo:** el ave grabada esa misma mañana se recuerda más que cualquier métrica, y el
"cuánto se cae el modelo en la calle" es un hallazgo de ciencia de verdad. **Lo de anoche que se conserva:** separar la
validación por grabación, macro-F1 y la matriz de confusión, y comparar un modelo desde cero con uno preentrenado.

**Falta una cosa:** en el reparto de David no aparece **Juan Manuel**. Ver la sección 8.

---

## 2. ¿Dónde están los cantos ya grabados? Las cuatro fuentes, medidas

David habló de "una página con muchos pájaros pregrabados". Hay dos candidatas. **[INFERIDO]: lo más probable es que sea el
Banco de Cantos de Aves de Bogotá** (hay que confirmarlo con él), aunque también puede ser BirdCLEF de Kaggle. Están las cuatro:

| Fuente | URL | Cuánto hay (medido hoy) | Licencia | ¿Sirve para entrenar? |
|---|---|---|---|---|
| **Xeno-canto** | https://xeno-canto.org | **936.820** grabaciones de aves en el mundo; **35.932 en Colombia**; **676 dentro de Bogotá** (caja lat 4,45-4,85 y lon -74,25 a -73,95) **[OFICIAL, contado en el espejo de GBIF]** | CC BY-NC 4.0 en todo Colombia **[OFICIAL, GBIF]** | **Sí. Es la fuente principal** |
| **iNaturalist** | https://www.inaturalist.org | Bogotá (place 28784): **1.504** observaciones de aves con sonido; **677** con grado de investigación (73 especies); **541** de ellas con licencia CC0, CC BY o CC BY-NC **[OFICIAL, API]** | Varía en cada grabación, y hay que filtrarla | **Sí, pero como examen "la calle"**, no para entrenar |
| **Banco de Cantos de Aves de Bogotá** (Acueducto + Aguas de Bogotá, lanzado el 28 jul 2026) | https://cantos-aves.aguasdebogota.co/ | **277 audios** (.m4a), **101 minutos** en total, unos 22 s cada uno, y **63 fichas de especies**, de humedales y parques de Bogotá **[OFICIAL, contado en la API pública del sitio]** | **"Derechos reservados para Aguas de Bogotá © 2026"**: sin licencia abierta **[OFICIAL]** | **No, sin permiso.** Sirve para que Luis aprenda los cantos y para comprobar etiquetas (sección 4) |
| **BirdCLEF+ 2025 / 2026** (Kaggle) | https://www.kaggle.com/competitions/birdclef-2025 · https://www.kaggle.com/competitions/birdclef-2026 | 2025: Magdalena Medio, 206 clases y unas 28.500 grabaciones **[SECUNDARIA]**. 2026: Pantanal de Brasil, 234 especies **[SECUNDARIA]** | Reglas de Kaggle: cada uno tiene que aceptarlas | Es tierra caliente, así que **casi no trae especies de Bogotá [INFERIDO]**. Queda fuera |

Más del Banco de Cantos:
- Las fichas van desde mirlo grande (mirla), chingolo (copetón), tirano melancólico (sirirí) y colibrí rutilante hasta la
  **tingua bogotana (rascón de Bogotá)**, el **chirigüe sabanero** y el **pijuí de Cundinamarca**.
- Muchos audios separan **canto** de **llamado**. Esa distinción le sirve a Luis para etiquetar.

**El Park Way ya está estudiado:** el Jardín Botánico grabó ahí el piloto de su guía de cantos con QR, en abril de 2026, y
contó **"más de 30 especies"** en una mañana, de las 5 a. m. a las 9 a. m. **[OFICIAL, bogota.gov.co]**. Eso le da respaldo
a la grabación de campo de hoy y es un dato bueno para la presentación.

---

## 3. ¿Cuánto material real hay por especie?

Sobre la lista de David y otras aves comunes de Bogotá. Xeno-canto se contó por GBIF y iNaturalist en Bogotá, solo con grado
de investigación.

| Especie | Nombre común | Xeno-canto mundo | Xeno-canto Colombia | iNat Bogotá | Tramo |
|---|---|---:|---:|---:|---|
| *Zonotrichia capensis* | copetón | 898 | 230 | 72 | **1** |
| *Troglodytes aedon* (iNat: *T. musculus*) | cucarachero | 1.839 | 267 | 72 | **1** |
| *Icterus chrysater* | toche | 191 | 112 | 63 | **1** |
| *Colibri coruscans* | colibrí chillón | 244 | 119 | 57 | **1** |
| *Rupornis magnirostris* | gavilán caminero | 624 | 171 | 46 | **1** |
| *Vanellus chilensis* | alcaraván / pellar | 368 | 90 | 39 | **1** |
| *Turdus fuscater* | mirla patinaranja | 244 | 126 | 33 | **1** |
| *Mimus gilvus* | sinsonte | 238 | 90 | 32 | **1** |
| *Contopus virens* | pibí oriental (migratorio) | 311 | 29 | 20 | **1** |
| *Rallus semiplumbeus* | tingua bogotana | 69 | 69 | 16 | **1** |
| *Molothrus bonariensis* | chamón | 213 | 40 | 14 | **1** |
| *Chrysomus icterocephalus* | monjita | 95 | 67 | 14 | **1** |
| *Systellura longirostris* | guardacaminos | 143 | 39 | 14 | **1** |
| *Tyrannus melancholicus* | sirirí | 540 | 86 | 13 | **1** |
| *Grallaria ruficapilla* | compra pan | 338 | 189 | 11 | **1** |
| *Spinus psaltria* | jilguero | 443 | 38 | 9 | 2 |
| *Colibri cyanotus* | colibrí menor | 322 | 170 | 7 | 2 |
| *Elaenia frantzii* | elaenia montañera | 171 | 106 | 7 | 2 |
| *Synallaxis subpudica* | chamicero / rastrojero | 47 | 47 | 7 | 2 |
| *Thraupis episcopus* | azulejo | 252 | 71 | 6 | 2 |
| *Forpus conspicillatus* | periquito de anteojos | 89 | 89 | 6 | 2 |
| *Diglossa humeralis* | picaflor negro | 76 | 35 | 5 | 2 |
| *Zenaida auriculata* | **torcaza** | 106 | 17 | **< 2** | 3 |
| *Pheucticus aureoventris* | picogordo | 67 | 25 | < 2 | 3 |
| *Cistothorus apolinari* | **cucarachero de pantano** | 161 | 161 | < 2 | **Entra como clase** (ver la sección 10, U2) |

- **Tramo 1** (≥ 10 en la calle): entra en los tres exámenes.
- **Tramo 2** (5-9): solo en el examen 1; en "la calle" se reporta aparte, con su n.
- **Tramo 3:** no hay datos de calle.
- **Nota:** el cucarachero de pantano es la especie con **más grabaciones de Xeno-canto dentro de Bogotá (79)**, más que el
  copetón (32).

**Qué dice la tabla:**

1. **El examen "la calle" (iNaturalist) es delgado:**
   - **solo 8 especies tienen 30 grabaciones o más** en Bogotá;
   - con 20 especies, varias se evaluarían con 5-15 audios, y su F1 sería ruido estadístico [INFERIDO];
   - **propuesta:** el modelo se entrena con unas 15-20 especies, y **el examen 2 se reporta sobre las del tramo 1, cada una
     con su n**.
2. **La torcaza casi no tiene audios de calle** (menos de 2 en iNat Bogotá). O sale de la lista, o entra solo en el examen 1.
3. **Entrenar con Xeno-canto del mundo, no solo de Colombia:** casi todas tienen 100-1.800 grabaciones en el mundo. Con un
   tope de unas 80-100 por especie quedan clases balanceadas.
4. **Los nombres no coinciden entre fuentes:** Xeno-canto/GBIF dice *Troglodytes aedon* e iNaturalist *T. musculus*.
   - Hay que hacer **una tabla de equivalencias** antes de unir las fuentes, o una especie sale como dos.
   - Lo mismo puede pasar con *Sturnella* y otras [INFERIDO].

**Cómo se contó:**
- Xeno-canto: `occurrence/search` de GBIF con `datasetKey=b1047888-ae52-4179-9dd5-5448ea342a24` ("Xeno-canto – Bird sounds
  from around the world"), por `taxonKey` y `country=CO`.
- iNaturalist: `observations/species_counts` con `place_id=28784`, `sounds=true`, `iconic_taxa=Aves` y
  `quality_grade=research`.
- **El espejo de GBIF puede ir unos días atrás de Xeno-canto [INFERIDO]: estos números son un mínimo.**

---

## 4. Lo que hay que saber antes de bajar audios

1. **La API de Xeno-canto pide una llave desde el 10 oct 2025** [SECUNDARIA, PyPI de xenocanto-api].
   - Hoy la v3 contesta *"Missing or invalid 'key' parameter"* [OFICIAL, probado].
   - La web también bloquea los scripts: tiene una verificación anti-bots.
2. **No hace falta la llave: GBIF da la URL directa de cada audio.**
   - Cada registro trae `media[].identifier`, que apunta al archivo (`xeno-canto.org/sounds/uploaded/...`). También trae la
     licencia, la localidad, las coordenadas y el enlace a la grabación (para el crédito).
   - Se probó la descarga de uno: **responde 200**, un .wav de 4,8 MB [OFICIAL, probado].
   - **Si alguien prefiere usar la llave**, la saca de su cuenta en https://xeno-canto.org/account. Va en una variable de
     entorno (`XENO_CANTO_API_KEY`), **nunca en el repo ni en un chat**.
3. **Se pueden llevar dos veces el mismo audio.** Hay quien sube la misma grabación a Xeno-canto y a iNaturalist.
   - Si una cae en entrenamiento y su copia en el examen 2, el examen sale inflado.
   - **Se quitan del examen las que coincidan en autor + fecha [INFERIDO, es la regla más barata].**
4. **Separar por grabación, no por trozo de 5 s.** Lo de anoche sigue igual: todos los trozos de un audio van al mismo lado.
5. **El tamaño:** un original puede pesar varios MB (el de prueba: 4,8 MB).
   - 20 especies × 80 audios = 1.600 archivos: con el wifi del evento eso puede ser **varios GB [INFERIDO]**.
   - **Se mide con los primeros 20 archivos** y, si pesa mucho, se baja el tope o se recorta cada audio a sus primeros 60 s
     al bajarlo.
6. **El Banco de Cantos no entra al repo ni al entrenamiento.**
   - Uso propuesto: Luis lo escucha para aprender los cantos de la lista y contrastar lo que graba hoy (canto o llamado).
   - Si el equipo quiere usarlo como cuarto examen, **hay que pedir permiso** a Aguas de Bogotá. Hoy no da tiempo [INFERIDO].
7. **El crédito:** el README lleva una tabla con autor, número XC y licencia de cada audio. Sale sola de los datos de GBIF.

**Cómo se ve la descarga por GBIF** (código para hoy, no escrito antes; Claude Code lo arma en el portátil de David):

```python
# Lista los audios de Xeno-canto de una especie, por GBIF (sin llave)
import requests
XC = "b1047888-ae52-4179-9dd5-5448ea342a24"
key = requests.get("https://api.gbif.org/v1/species/match",
                   params={"name": "Turdus fuscater"}).json()["usageKey"]
r = requests.get("https://api.gbif.org/v1/occurrence/search",
                 params={"datasetKey": XC, "taxonKey": key, "limit": 300}).json()
for o in r["results"]:
    audio = [m["identifier"] for m in o.get("media", [])
             if not m["identifier"].endswith(".png")]
    print(o["references"], o.get("recordedBy"), o.get("license"), audio)
```

---

## 5. Cómo se une con el notebook de la clase (redes neuronales con TensorFlow)

El material que llegó (`README.md`, `requirements.txt` y `.gitignore` de la Unidad 1, Clase 1) es la clase de **mantenimiento
predictivo con sensores de motor**:
- datos tabulares;
- red densa 32-16 con ReLU en Keras;
- comparación lineal / sin ReLU / con ReLU.

**No es un notebook de imágenes, y no llegó el `.ipynb`: solo su README.** Si hay otro notebook de clasificación de imágenes,
hay que pasarlo.

**Lo que sí se aprovecha, y mucho:**

1. **La misma historia de la clase, aplicada a las aves.** La tabla que la clase demuestra ("apilar capas sin activación no
   aporta nada") se vuelve el experimento del hackathon:

   | Modelo (mismos datos y partición) | Qué demuestra |
   |---|---|
   | Lineal sobre el espectrograma promedio | El piso: cuánto se saca sin red |
   | CNN pequeña **desde cero** (3-4 bloques conv) | Qué aporta aprender filtros del espectrograma |
   | **EfficientNet-B0 preentrenada** (fine-tuning) | Qué aporta lo aprendido de ImageNet |

   - Es la misma tabla de la clase, con una fila más.
   - Al jurado le muestra **que entendimos qué aporta cada pieza**: es justo lo que mira un jurado que pide "si no hay
     backprop, no cuenta".
2. **El espectrograma es una imagen:** un clasificador de imágenes sirve tal cual si el audio se pasa a mel (128 × ~313 para
   5 s a 32 kHz con hop 512). Así se une "identificar imágenes" con "identificar aves".
3. **La estructura del repo de la clase sirve para `Pajaros`:**
   - `notebooks/` para explorar;
   - `src/datos.py` y `src/modelo.py`;
   - `scripts/entrenar.py` con banderas (`--lineal`, `--capas`);
   - `.gitignore` sin datos ni pesos.
   - Así el repo cumple el entregable 1: que el entrenamiento se pueda reproducir.

**Cuidado con TensorFlow en el portátil de David:**
- El propio README de la clase dice: **"En Windows nativo TensorFlow ≥ 2.11 no usa GPU"**.
- Si el portátil de David es Windows **[SIN COMPROBAR]**, con TensorFlow la GPU no se usa y se entrena en CPU.
- Dos salidas:
  - **PyTorch + `timm`** (lo que ya propone David con EfficientNet-B0): usa CUDA en Windows sin más;
  - **Keras 3 con `KERAS_BACKEND="torch"`**, si se quiere el estilo de la clase. Se fija antes de `import keras` y no se puede
    cambiar después [OFICIAL, keras.io]. `keras.applications.EfficientNetB0` trae los pesos de ImageNet y espera imágenes de
    3 canales con valores 0-255; la normalización ya viene dentro [OFICIAL, keras.io].
- **Recomendación: PyTorch + timm.** Es la receta probada de BirdCLEF, y meter dos frameworks el mismo día es un riesgo. La
  clase aporta el **experimento** y la **estructura**, no el framework.
- Y si se usa TF: el README avisa del choque de `protobuf` (`pip install "protobuf>=6.31.1,<7"`).

---

## 6. Propuestas nuevas, con el contexto de hoy

Base: **¿Quién canta?** de David, tal cual. Lo de abajo son añadidos; cada uno dice qué cuesta y qué aporta.

| # | Propuesta | Qué aporta | Costo | Recomendación |
|---|---|---|---|---|
| **P1** | **Lista de especies elegida por los datos** (sección 3), no por intuición | Que el examen "la calle" tenga n suficiente y la métrica se sostenga | 15 min | **Sí, primero** |
| **P2** | **Curva de robustez al ruido:** mezclar los cantos limpios con el **ruido de calle grabado hoy**, a varios niveles (SNR 20, 10, 5, 0 dB), y graficar el acierto contra el nivel de ruido | Convierte "se cae en la calle" en una **curva**. Es el hallazgo científico, y sirve salga como salga | 45 min | **Sí** (es el "qué lo arregla" de David, medido) |
| **P3** | **Tres modelos, como en la clase** (sección 5): lineal → CNN desde cero → EfficientNet-B0 | Muestra que entendemos qué aporta cada pieza | +1 corrida en paralelo | **Sí**, si la GPU aguanta dos corridas; si no, solo CNN contra EfficientNet |
| **P4** | **BirdNET como referencia, no como modelo nuestro:** correrlo sobre los mismos tres exámenes | Responde la pregunta obvia del jurado: "¿y por qué no usar BirdNET?". Si nuestro modelo pequeño se le acerca en las aves de Bogotá, es un buen resultado | 30 min | **Sí** (ya está en el rol de Luis) |
| **P5** | **"No la conozco" medido:** un examen de especies que el modelo nunca vio (barranquero, tucán y 5-10 más de Xeno-canto Colombia) y el % que rechaza con el umbral elegido en validación | Pasa el "no sé" de idea a número: "rechaza el 80% de las especies que no conoce y se equivoca en el X% de las que sí" [INFERIDO, las cifras son de ejemplo] | 30 min | **Sí** |
| **P6** | **Las endémicas como historia:** tingua bogotana, chamicero cundiboyacense y cucarachero de pantano | Le da al reto AI for Science un "por qué aquí": aves que existen casi solo en la sabana [SIN COMPROBAR el estado de amenaza de cada una; se mira en la ficha de Xeno-canto o del Banco de Cantos antes de decirlo en la demo] | 10 min en la diapositiva | **Sí, en la presentación**; en el modelo, solo las que tengan datos (la tingua sí) |
| **P7** | **Línea de tiempo** sobre un minuto del Park Way (de anoche): ventanas de 5 s con la especie que oye el modelo | Es como se hace el monitoreo acústico pasivo. Se ve muy bien en la demo | 30 min (Juan Manuel) | **Si sobra**: la mirla en vivo ya es el momento fuerte |
| **P8** | **Plan B si el entrenamiento falla:** una cabeza entrenada sobre embeddings de BirdNET o de Perch | Asegura un entregable con curva y pesos | 30 min | **Solo como red de seguridad**: con eso el jurado puede ver poco entrenamiento propio [INFERIDO] |
| **P9** | Ataque adversario (AI for Bad), de anoche | Toca dos retos | 1 h | **No hoy**, salvo que todo lo demás esté entregado |

**El orden que se recomienda:** P1 → esqueleto de punta a punta → modelo principal → P5 y P4 → P2 → P3 si hay GPU libre → P6
en las diapositivas → P7 si sobra.

**La frase de la demo, como se vería con números [INFERIDO, la estructura; los números salen hoy]:**
> "En grabaciones de internet acierta el X%. En la calle de Bogotá baja al Y%. Entrenándolo con ruido de ciudad sube a Z%. Y
> esta mirla la grabamos esta mañana a 11 minutos de aquí."

---

## 7. El día, desde ahora (unas 10:45)

**La hora de las demos no se conoce**: es lo primero que se le pregunta al organizador. Abajo, **T** es la hora de las demos.

| Cuándo | Qué | Quién | Señal de que va bien |
|---|---|---|---|
| Ahora (15 min) | Elegir la lista de especies con la tabla de la sección 3; preguntar la hora de las demos y el formato | Los tres | Lista cerrada en el README; T conocida |
| +45 min | Bajar audios por GBIF (tope de 80 por especie) e iNat Bogotá; tabla de equivalencias de nombres; partición por grabación con semilla | David (agentes) | `data/manifest.csv` con autor, licencia y lado de la partición |
| En paralelo | Recortar y etiquetar lo grabado hoy en el Park Way; escuchar el Banco de Cantos para contrastar | Luis | `campo/` con los clips y la hoja de campo |
| +1 h | **Esqueleto de punta a punta:** 5 especies, 1 época | David | Curva, métrica y `best.pt` guardados |
| +1,5-2 h | Entrenamiento real; con el ruido de calle como aumento (P2) | David | Curva de validación que baja; macro-F1 |
| En paralelo | BirdNET sobre los exámenes (P4); examen de especies desconocidas (P5) | Luis | Tabla de BirdNET contra nuestro modelo |
| En paralelo | Demo en Gradio con los pesos de la primera corrida; diapositivas | Juan Manuel (+ Luis en las diapositivas) | La demo carga un audio y responde |
| **T − 75 min** | **Modelo congelado.** Tres exámenes, matriz de confusión, curva de ruido | Los tres | Tabla final con la definición de cada número |
| T − 45 min | Video de respaldo de la demo; README con "cómo reproducir" y créditos | Juan Manuel / Luis | El video existe; el README se lee solo |
| **T − 30 min** | **Repo congelado**; ensayo con cronómetro (3 min) | Los tres | Entra en 3 minutos |

**Si algo se atasca más de 30 minutos, se recorta** (menos especies, menos épocas). No se insiste.

---

## 8. Quién hace qué

La propuesta de David, con Juan Manuel agregado. **Se ajusta entre los tres.**

| Persona | Qué | Por qué |
|---|---|---|
| **David** | Dirige los agentes de Claude Code (datos, entrenamiento, evaluación); las decisiones técnicas; presenta | Tiene la GPU y propuso la idea |
| **Luis** | Campo y oído (etiquetar solo lo seguro); BirdNET como comparación y análisis de errores; usuario cero de la demo; reloj de los cortes | Escuchar, medir con honestidad y romper la demo antes que el jurado |
| **Juan Manuel** | Demo en Gradio, la línea de tiempo si da (P7), las 6 diapositivas y el video de respaldo | Es diseñador: la demo y las diapositivas son lo que ve el jurado |

---

## 9. Lo que decide el equipo

- [ ] ¿La "página de pájaros pregrabados" era el **Banco de Cantos de Bogotá**? (David confirma.) Si es así: **no se entrena
      con él** (derechos reservados); se usa solo para escuchar.
- [ ] **Lista de especies:** ¿las 15 del tramo 1, o 20 con el tramo 2? ¿Sale la torcaza?
- [ ] **Descarga:** ¿por GBIF sin llave (recomendado), o con la llave de Xeno-canto de alguien?
- [ ] **Framework:** ¿PyTorch + timm (recomendado), o Keras 3 con backend torch, por la clase?
- [ ] ¿Se corren **tres modelos** (P3), o solo CNN contra EfficientNet?
- [ ] ¿Entran **P2** (curva de ruido) y **P5** (desconocidas medidas)? Recomendado: sí, las dos.
- [ ] ¿Se grabó hoy en el Park Way? ¿Cuántos clips y de qué especies? (Eso define el examen 3.)
- [ ] ¿Juan Manuel toma la demo y las diapositivas?
- [ ] Hora de las demos (T), formato y si el jurado quiere ver el repo en vivo.
- [ ] **¿Modelo de imagen hoy o no?** `EXPOSICION_PROYECTO_AVES.md` dice imprescindible; la sección 10 lo deja como trabajo
      futuro (sección 11).
- [ ] **¿3-5 especies o 15-20?**
- [ ] **¿Streamlit o Gradio?**
- [ ] ¿Quién lee el anexo de la **Resolución 0126 de 2024** para la categoría nacional del cucarachero de pantano y la tingua
      bogotana?
- [ ] ¿Quién saca la **clave de eBird** (solo si entra U3)? Va en `.env`, nunca en el repo.

---

## 10. Utilidad: lo que la persona ve después de la predicción

Se construye **en paralelo al entrenamiento y sin tocarlo**. Pidió el equipo, con estas ideas:
- una alerta si el ave está en peligro, para avisar a las autoridades;
- saber si el ave está en la zona;
- canto → foto para confirmar;
- la ficha con datos curiosos.

**Nada de esto reemplaza al modelo entrenado.** Son capas de información encima de su predicción. Para el jurado, el
entrenamiento sigue siendo lo que cuenta ("si no hay backprop, no cuenta").

Todo vive en `demo/` y se integra en `demo/app.py`. **Se hace un commit al cerrar cada idea**: U1, U2, U4b y, si entra, U3.
**Prueba final:** correr la demo **sin internet** y comprobar que U1, U2 y U4b funcionan.

### Lo que se midió hoy para esta sección (11:00-11:15)

| Dato | Valor | Fuente |
|---|---|---|
| Grabaciones del **cucarachero de pantano** en Xeno-canto | **161** en total, todas de Colombia, **79 dentro de Bogotá** | GBIF **[OFICIAL]** |
| Sus grabaciones de sonido en iNaturalist Bogotá | **menos de 2** | iNat **[OFICIAL]** |
| Categoría UICN del cucarachero de pantano | **EN** (en peligro); iNaturalist **oculta su ubicación** (`obscured`) | iNat, que copia la UICN **[SECUNDARIA]** |
| Categoría UICN de la tingua bogotana | **VU** (vulnerable); ubicación oculta en iNaturalist | iNat **[SECUNDARIA]** |
| Las otras 22 especies de la sección 3 | **LC** (preocupación menor) en la UICN | iNat **[SECUNDARIA]** |
| Categoría **nacional** (Resolución 0126 de 2024) de cualquiera de ellas | **No se pudo leer el anexo**: el PDF está escaneado y sin texto | **[SIN COMPROBAR]** |
| Canales de denuncia de fauna de la Secretaría Distrital de Ambiente | 318 712 5560 y 318 827 7733 (también WhatsApp), 601 377 8854, fauna@ambientebogota.gov.co y la Línea 123. Una publicación más vieja agrega el 317 427 6828 | bogota.gov.co, 2026 **[OFICIAL]** |
| API de eBird, observaciones | **Pide clave**: sin ella responde **403** | probado **[OFICIAL]** |
| API de eBird, taxonomía | **No pide clave**: `Turdus fuscater` → `grethr1` | probado **[OFICIAL]** |
| Licencia de la foto principal de cada especie en iNaturalist | Varía: CC BY, CC BY-NC, CC BY-SA, **CC BY-NC-ND**, y **dos sin licencia** (pellar y jilguero) | iNat **[OFICIAL]** |

**El cucarachero de pantano entra como clase:** pasa de sobra las 15 grabaciones.
- **Pero 79 de sus grabaciones son de Bogotá, y probablemente de pocos autores y pocos humedales [INFERIDO].** La partición se
  hace **por autor**: si no, el modelo aprende el micrófono de una persona y no el canto.
- Para el examen 2 (la calle) no tiene datos. Se evalúa solo en el examen 1.
- **Se anota en la demo** que es una clase con poca variedad de fuentes.

**La "CR nacional" del cucarachero de pantano, como venía en el pedido, está [SIN COMPROBAR].** La UICN dice EN. Hasta que
alguien lea el anexo de la Resolución 0126, la ficha dice "UICN: EN; Colombia: por verificar". **No se escribe CR sin la
fuente.** Dónde mirarlo: el SiB Colombia (la resolución dice que publica allí los anexos) o el Diario Oficial 52.674 (19 feb
2024).

### U1. Ficha del ave (prioridad 1)

- **`demo/fichas.json`** con las especies del modelo (las de la sección 3, más el cucarachero de pantano).
- **Campos:** `nombre_comun`, `nombre_cientifico`, `codigo_ebird`, `id_inaturalist`, `foto`, `credito_foto`, `licencia_foto`,
  `habitat`, `descripcion_canto`, `datos_curiosos` (2-3), `categoria_uicn`, `categoria_colombia`, `residente_o_migratoria`,
  `fuentes` (URLs) y `por_verificar` (lista).
- **Fuentes:**
  - la página de la especie en eBird (`https://ebird.org/species/<codigo>`);
  - la Lista Roja de la UICN;
  - la Resolución 0126 de 2024;
  - la ficha del Banco de Cantos de Bogotá, **como enlace** (no se copia su contenido: derechos reservados).
- **Los IDs ya están medidos.** Así la ficha se arma sin buscar a mano:
  - `codigo_ebird` sale de `https://api.ebird.org/v2/ref/taxonomy/ebird?fmt=json&species=<codigo>`, sin clave, o buscando
    por nombre científico en el CSV de taxonomía;
  - `id_inaturalist`, de la tabla de la sección 3 (p. ej. mirla 12781, tingua bogotana 213, cucarachero de pantano 7600).
- **No se generan datos en tiempo real con un LLM.**
  - El JSON se redacta **una vez**, con cada dato marcado con su fuente.
  - Los datos curiosos que no tengan fuente van a `por_verificar`, y una persona los revisa antes de la demo.
  - **La demo no muestra un dato sin fuente.**
- **Idea propia (U1+):** el campo `residente_o_migratoria`.
  - El pibí oriental (*Contopus virens*) es un **migratorio boreal** que pasa el invierno del norte en Colombia [SECUNDARIA,
    conocimiento general; se comprueba en eBird].
  - Que la ficha diga "llegó desde Norteamérica y vuelve en abril" es un dato curioso real, y además da contexto: en julio no
    debería oírse.

### U2. Alerta de especie amenazada (prioridad 1)

- **Cuándo salta:** si `categoria_colombia` o `categoria_uicn` es **CR, EN o VU**.
  - Con lo medido hoy, eso pasa con el **cucarachero de pantano (EN)** y la **tingua bogotana (VU)**.
  - Se muestra destacada, con la categoría, la fuente y la razón de la amenaza (de la ficha de la UICN; p. ej., pérdida de
    humedales [SIN COMPROBAR, se lee en la ficha]).
- **La alerta nunca envía nada sola: siempre pide que la persona confirme.** Dos caminos, según lo que elija:
  - **a. "Lo vi u oí en la naturaleza"** → botones para reportar en eBird o iNaturalist. Los botones solo **abren** la página
    del reporte; no se publica nada desde la demo.
  - **b. "Está enjaulado, en venta o herido"** → los canales de la Secretaría Distrital de Ambiente:
    - **318 712 5560** y **318 827 7733** (también WhatsApp);
    - **601 377 8854**;
    - **fauna@ambientebogota.gov.co**;
    - la **Línea 123**.
    - Se muestran como texto y enlaces `tel:` y `mailto:`. **La demo no llama ni escribe a nadie.**
- **Nunca se muestran coordenadas exactas de una especie amenazada**, igual que hace iNaturalist. Si la demo guarda la
  ubicación, la redondea a una celda de unos 10 km (un decimal de latitud y longitud) [INFERIDO, el criterio; iNaturalist
  usa una celda de 0,2°].
- **Ideas propias (U2+):**
  1. **Un umbral más alto para alertar.** Una alerta falsa de especie amenazada cuesta más que un error en una mirla. El
     umbral de confianza para mostrar la alerta se elige aparte, en validación, y se reporta en la tabla de resultados.
  2. **El texto dice "posible", no "confirmado".** Por ejemplo: "Este canto se parece al del cucarachero de pantano (EN).
     Confírmalo con la foto antes de reportarlo".
  3. **"No le pongas el canto para atraerla."** Reproducir grabaciones para atraer un ave amenazada la estresa.
     - La ficha de las especies EN y VU lo dice [SECUNDARIA, recomendación habitual de ética del avistamiento; se busca la
       fuente para citarla].
     - Y es una razón para **no** poner en la demo un botón de "reproducir canto" en esas especies.

### U4b. Canto → foto para confirmar (prioridad 1)

- **1-2 fotos por especie desde iNaturalist**, solo con licencia CC, en `demo/fotos/`, con autor y licencia en `fichas.json`.
- **La foto principal no siempre sirve:**
  - **dos especies no tienen licencia** (pellar y jilguero);
  - **dos son CC BY-NC-ND** (guardacaminos y compra pan).
  - Se buscan con `https://api.inaturalist.org/v1/observations?taxon_id=<id>&photo_license=cc0,cc-by,cc-by-nc&quality_grade=research&order_by=votes`
    y se toma la primera.
  - **ND significa "sin obras derivadas":** se muestra tal cual, sin recortarla [INFERIDO; ante la duda, se usa otra].
- **Después de la predicción:** la foto, con los botones **"Sí, es esta" / "No es esta"**.
  - La respuesta se guarda en `demo/confirmaciones.csv`: fecha, nombre del audio, especie predicha, confianza y respuesta.
  - Son datos etiquetados para después.
- **Ideas propias (U4b+):**
  1. **Si dice "No es esta", mostrar la segunda y la tercera opción**, cada una con su foto. Así el top-3 del modelo se vuelve
     útil y no queda en un número.
  2. **El espectrograma al lado de la foto.** Se ve "lo que oyó" el modelo, y el jurado ve que el audio es una imagen (la
     idea central de `EXPOSICION_PROYECTO_AVES.md`).
  3. **`confirmaciones.csv` como dato del día:** "en la demo, la gente confirmó X de Y predicciones". Es un número del
     negocio, no del sistema.

### U3. "¿Está en la zona?" (prioridad 2, solo si sobra tiempo)

- **API 2.0 de eBird**, con una clave gratuita en `.env` como `EBIRD_API_KEY`.
  - **El `.env` va en el `.gitignore` antes del primer commit**: el repo es público.
  - La clave se pide con una cuenta de eBird (https://ebird.org/api/keygen [SIN COMPROBAR, la página bloquea a los scripts]).
- **Endpoint:** observaciones recientes de una especie en una región,
  `GET https://api.ebird.org/v2/data/obs/{region}/recent/{codigo}?back=14`, con la clave en el header `X-eBirdApiToken`.
  - La ruta y el `back` (1-30 días, 14 por defecto) salen de dos clientes publicados de la API **[SECUNDARIA]**.
  - El nombre del header y el código de región de Bogotá (`CO-DC`) están **[SIN COMPROBAR]**: la documentación oficial
    (Postman) no se pudo leer.
  - Se prueba con la clave antes de construir encima.
- **Lo que se muestra:** "Reportada N veces en Bogotá en las últimas 2 semanas".
- **Si la API falla o no hay internet, la demo sigue sin esta parte.** Nunca se rompe: `try` con un tiempo límite de 3 s, y la
  tarjeta dice "sin conexión".
- **Las especies sensibles no salen:** eBird oculta en sus datos públicos las especies sensibles [OFICIAL, soporte de eBird,
  para la descarga masiva; para la API, SIN COMPROBAR]. Si una amenazada sale con 0, **no significa que no esté**. La tarjeta
  lo dice.
- **Opcional, un *prior* geográfico:** reordenar las probabilidades del modelo con la frecuencia de eBird en Bogotá, y
  reportarlo **como fila aparte** en la tabla de resultados ("modelo solo" contra "modelo + prior de eBird"). Así no se
  mezcla lo que aprendió el modelo con lo que viene de fuera.

### Ideas propias de utilidad (nuevas)

| # | Idea | Para quién | Costo | Recomendación |
|---|---|---|---|---|
| **U6** | **Exportar la sesión como lista de eBird.** Las detecciones confirmadas (U4b) salen como CSV en el formato de importación de eBird ("eBird Record Format" [SIN COMPROBAR, las columnas]). La persona lo revisa y lo sube ella | Observadores y ciencia ciudadana: lo que se confirma no se pierde | 30 min | **Sí, si sobra**. Es el puente natural entre U4b y los reportes de U2 |
| **U7** | **El "Conteo Navideño" como historia.** Diciembre es la temporada de los conteos de aves (Christmas Bird Count / Conteo Navideño) [SIN COMPROBAR, la fecha del de Bogotá este año] | La presentación: "esta semana hay voluntarios contando aves en Bogotá; esto les ayuda con lo que oyen y no ven" | 5 min en una diapositiva | **Sí, en la diapositiva de impacto**, si se confirma la fecha |
| **U8** | **Informe de una grabación larga.** Se sube 1-10 min (de un humedal o del Park Way) y sale la lista de especies con la hora de cada una (la línea de tiempo, P7) y **un índice de ruido** (dB medio de la grabación) | Quien gestiona humedales y parques. El Banco de Cantos es del Acueducto, el mismo que administra los humedales: es un usuario natural [INFERIDO] | 45 min | **Trabajo futuro**, salvo que P7 ya esté hecha |
| **U9** | **"¿Quién canta?" como juego para colegios.** Suena un canto de Xeno-canto (CC BY-NC, con crédito) y se elige entre tres fotos | Educación ambiental. Es el mismo motor, al revés | 30 min | **Trabajo futuro**: una línea en la diapositiva |
| **U10** | **Tarjeta de "no la conozco" útil.** Cuando el modelo no está seguro, en vez de nada: "acércate, graba 10 s más, o sube una foto". Y si la persona sabe qué era, se guarda en `confirmaciones.csv` como especie nueva | El usuario real. La mayoría de lo que suena en campo no está entre las 20 | 15 min | **Sí**. Convierte P5 en algo útil |

### Fuera de alcance hoy (solo como "trabajo futuro" en las diapositivas)

- **U4a:** segundo modelo entrenado de foto → especie.
- **U5:** fusión de foto + canto.

**Esto choca con lo que ya está en el repo.** `EXPOSICION_PROYECTO_AVES.md` (commit de camilo marquez, 10:55) pone el
**clasificador de imagen como "Imprescindible"**, con ResNet50, y la fusión como "Deseable". **El equipo tiene que elegir una
de las dos** (sección 11).

---

## 11. Lo que ya está en el repo, y dónde no cuadra con este plan

El repo ya no está vacío. A las 11:00 tiene:
- `README.md` (Juan Manuel, 10:40);
- `EXPOSICION_PROYECTO_AVES.md`;
- `notebooks/vision_redes_convolucionales.ipynb` (camilo marquez, 10:55).

**El notebook es la clase de CNN para imágenes:** gatos contra perros con Keras, con convolución, pooling, flatten y una CNN
pequeña. **Es el "notebook que identifica imágenes"** que se quería unir.
- **La unión es la de la sección 5:** el espectrograma se mete en esa misma CNN como si fuera una foto.
- El notebook enseña exactamente el modelo "desde cero" de P3.

**¿Quién es camilo marquez?** No estaba en el reparto de David ni en el de anoche. Si es del equipo, entra en la sección 8.

| Tema | `EXPOSICION_PROYECTO_AVES.md` | Este plan | Lo que se propone |
|---|---|---|---|
| Modelo de imagen | **Imprescindible** (ResNet50, transfer learning) | Fuera de hoy (U4a); la foto solo **confirma** (U4b) | **Este plan.** Un segundo modelo duplica el trabajo de datos y de validación. Con 8 horas, mejor un modelo de audio bien medido que dos a medias [INFERIDO] |
| Datos de imagen | CUB-200-2011 y NABirds | Fotos CC de iNaturalist | **iNaturalist.** CUB-200 y NABirds son aves de **Norteamérica**: no traen la mirla, el copetón ni la tingua bogotana [INFERIDO, por su origen; se comprueba en su lista de clases si alguien lo duda] |
| Número de especies | 3-5 | 15-20 (sección 3) | **15-20.** Con 3-5 especies el jurado ve un juguete. Los datos dan para más (sección 3) |
| Demo en vivo | "No conviene depender de una grabación en vivo" | La mirla grabada esa mañana es el momento fuerte | **Las dos cosas:** el audio de la mañana va **pregrabado en un archivo**, no por el micrófono de la sala. Así es real y no depende del ruido |
| Framework | TensorFlow / Keras | PyTorch + timm (sección 5) | **Depende del portátil de David.** Si es Windows, TensorFlow no usa la GPU (lo dice el README de la clase). Keras 3 con backend torch conserva el código del notebook |
| Frecuencia del audio | 22.050 Hz | 32 kHz (receta de BirdCLEF) | **32 kHz.** Muchos cantos de aves pasan de 11 kHz, que es el techo a 22.050 Hz [INFERIDO; el colibrí chillón es un buen caso para mirarlo en el espectrograma] |
| Interfaz | Streamlit o Gradio | Gradio (anoche); **Streamlit** (`demo/app.py`, en el pedido de utilidad) | **Streamlit**, como dice el pedido de utilidad. Una sola, decidida ya |

---

## Fuentes (medidas el 19 dic, 10:30-10:45)

- Xeno-canto por GBIF: https://api.gbif.org/v1/occurrence/search?datasetKey=b1047888-ae52-4179-9dd5-5448ea342a24 **[OFICIAL]**;
  ficha del dataset: https://www.gbif.org/dataset/b1047888-ae52-4179-9dd5-5448ea342a24
- La llave de Xeno-canto: https://xeno-canto.org/account y https://pypi.org/project/xenocanto-api/ **[SECUNDARIA]**; respuesta
  de la API v3 sin llave, probada **[OFICIAL]**
- iNaturalist: https://api.inaturalist.org/v1/observations/species_counts?place_id=28784&sounds=true&iconic_taxa=Aves&quality_grade=research **[OFICIAL]**
- Banco de Cantos de Aves de Bogotá: https://cantos-aves.aguasdebogota.co/ (277 audios contados en
  `/wp-json/wp/v2/media?media_type=audio`) **[OFICIAL]**; nota del lanzamiento:
  https://bogota.gov.co/mi-ciudad/habitat/banco-de-cantos-de-aves-de-bogota-plataforma-sobre-biodiversidad; nota de Agronegocios:
  https://www.agronegocios.co/finca/banco-de-cantos-de-aves-de-bogota-nueva-plataforma-para-escuchar-las-aves-de-la-ciudad-4446316
- Jardín Botánico en el Park Way: https://bogota.gov.co/mi-ciudad/ambiente/guias-de-aves-con-sus-cantos-nueva-apuesta-del-jardin-botanico-bogota **[OFICIAL]**
- BirdCLEF+ 2026 (Pantanal, 234 especies): https://www.imageclef.org/node/350 y https://albumentations.ai/adoption/competitions/kaggle/birdclef-2026/ **[SECUNDARIA]**
- Keras, backend y EfficientNetB0: https://keras.io/getting_started/ y https://keras.io/examples/vision/image_classification_efficientnet_fine_tuning/ **[OFICIAL]**
- Lo de anoche (BirdCLEF+ 2025, receta mel + EfficientNet, Kaggle): la preparación de Luis del 18 dic
- Categorías UICN y licencias de fotos: `https://api.inaturalist.org/v1/taxa/<id>` (`conservation_statuses`, `default_photo`) **[SECUNDARIA para la UICN]**
- Canales de la Secretaría Distrital de Ambiente: https://bogota.gov.co/mi-ciudad/ambiente/canales-para-denunciar-trafico-de-fauna-silvestre-en-bogota-2026 **[OFICIAL]**
- Resolución 0126 de 2024 (texto sin el anexo): https://normograma.com/keralty/compilacion/docs/resolucion_minambienteds_0126_2024.htm y
  https://www.anla.gov.co/wanla/eureka/especies-en-riesgo/listado-de-especies/listado-oficial-de-las-especies-silvestres-amenazadas-de-la-diversidad-biologica-colombiana-continental-y-marino-costera **[OFICIAL]**
- eBird: taxonomía probada en https://api.ebird.org/v2/ref/taxonomy/ebird **[OFICIAL]**; endpoint de recientes por especie, según
  https://hackage.haskell.org/package/ebird-client-0.2.0.1/docs/ebird-client.txt y https://docs.ropensci.org/rebird/reference/ebirdregion.html **[SECUNDARIA]**;
  especies sensibles: https://support.ebird.org/en/support/solutions/articles/48000838205-download-ebird-data **[OFICIAL]**
- Repo del equipo: https://github.com/jmp2444/Pajaros (leído a las 11:00)
