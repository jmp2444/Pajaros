# Puesto 2 · Calle y evaluación (Luis Ángel)

Qué se hizo, cómo se reproduce y lo que hay que saber antes de leer las cifras. Manda `PLAN.md`; este archivo solo
detalla el puesto 2.

**Estado (19 dic, 13:40)** · **Demos a las 4:00 p. m.** (confirmado por Luis)

| Tarea del `PLAN.md` | Estado |
|---|---|
| 1. `data/calle.csv` desde iNaturalist | **Hecha:** 394 audios, de 76 autores |
| 2. `src/evaluar.py` | **Ya la escribió David** (commit `49c49c5`). No se duplica. Lee `data/calle.csv` tal cual queda aquí |
| 3. Umbral de "no la conozco" | **Va dentro del `evaluar.py` de David:** acepta el 90 % de las aves de validación y se mide con las 3 desconocidas |
| 4. `app/fichas.json` | **Hecha:** 23 fichas, 2 datos curiosos cada una con su fuente, categoría UICN con enlace a su ficha oficial. Probada con `app/fichas.py` (23 de 23 con 2 datos visibles) y las pruebas de la app |
| Pedido de Juan Manuel · `resultados/<modelo>.json` | **Hecho:** `src/resultados_app.py` los arma desde `runs/evaluacion/`. Hoy trae validación y umbral; examen, calle y desconocidas salen `null` ("pendiente") hasta las 2:45. **Se vuelve a correr después del examen y la calle** |
| Pedido de Juan Manuel · umbral | **0,2546** para R1 (`runs/evaluacion/valida/R1-ajuste-ruido/umbral.json`). La app tiene 0,40 provisional en `app/config.json`: lo cambia Juan Manuel |
| 5. BirdNET como comparación | `src/comparar_birdnet.py` (cifras abajo) |
| 6. Hora de las demos y reloj | **Demos a las 4:00 p. m.** El `PLAN.md` suponía 3:30, así que todo se corre 30 min: **modelo congelado a las 2:45** (75 min antes) y **repo congelado a las 3:30** (30 min antes). Avisos de Luis: 2:15 y 2:35 (modelo), 3:00 y 3:20 (repo) |
| Nuevo · tope por autor | `src/calle_tope.py` → `data/calle_tope5.csv` (269 audios) |
| Nuevo · desconocidas de la calle | `src/calle.py --desconocidas` → `data/calle_desconocidas.csv` (143 audios, 7 aves) y `src/rechazo_calle.py` |

### Lo que se corre a las 2:45, con el modelo congelado (en el PC de David)

```
python src/calle.py                       # si los audios de la calle no están en ese PC (unos 10 min)
python src/calle.py --desconocidas        # los 143 de las aves nunca vistas (unos 4 min)
python src/evaluar.py                     # validación: deja el umbral.json
python src/evaluar.py --parte examen --final
python src/evaluar.py --parte calle --final
python src/calle_tope.py --predicciones runs/evaluacion/calle/R1-ajuste-ruido/predicciones.csv
python src/rechazo_calle.py --final       # el "no la conozco" en la calle
python src/resultados_app.py              # llena los resultados/*.json que lee la app
```

Los tres últimos no escogen nada: solo miden. `calle_tope.py` ni siquiera vuelve a correr el modelo: filtra las
predicciones que ya dejó `evaluar.py`.

## 1. La prueba de la calle: `src/calle.py` → `data/calle.csv`

```
python src/calle.py              # busca, filtra, baja y convierte (unos 600 MB en data/calle/, no se suben)
python src/calle.py --solo-contar  # solo cuenta, no baja nada
```

**Qué hace:**
1. Busca en iNaturalist, en Bogotá (`place_id=28784`), las observaciones con **sonido** y **grado de investigación** de las
   23 aves de `especies.csv` y de las 3 desconocidas.
   - El cucarachero se busca también como *Troglodytes musculus*, que es como lo llama iNaturalist.
   - *Pyrocephalus obscurus* no existe como especie en iNaturalist.
2. Deja solo los sonidos con licencia **Creative Commons**. Quitó **100 sin licencia libre**.
3. Quita los que coinciden en **autor y fecha** con `data/manifiesto.csv`: pueden ser la misma grabación subida a
   Xeno-canto. **Quitó 3**, los tres de la Fundación Dodo Colombia (picaflor negro, tingua bogotana y cucarachero).
   - El autor se compara sin tildes, sin espacios y en minúsculas, por nombre y por usuario de iNaturalist.
4. Baja cada audio y lo pasa a **WAV mono de 32 kHz** con ffmpeg, en `data/calle/<especie>/<id del sonido>.wav`.
   - iNaturalist entrega `.m4a` y `.mp3`; así `src/audio.py` los abre igual que los de Xeno-canto.
5. Escribe `data/calle.csv` con el formato acordado: `archivo, especie, autor, licencia, url`.
   - **`url` es la página de la observación**, que es la que se usa para el crédito.
   - Lo quitado, con su motivo, queda en `data/calle_quitados.csv`.

**Comprobado:** los 394 abren con `cargar()` y `cortar()` de `src/audio.py`, sin fallos. Suman unos **149 minutos**
(contando cada audio hasta 60 s, como en la evaluación); la mediana es de 19 s.

**Licencias:** 297 CC BY-NC, 71 CC BY, 17 CC BY-NC-SA, 6 CC BY-NC-ND y 3 CC0. Solo se usan para probar y no se suben al
repo: no hay obra derivada que publicar.

### Cuántos audios hay por ave (medido el 19 dic, 12:10)

| Ave | Audios | Autores | Lo que sirve |
|---|---:|---:|---|
| *Icterus chrysater* (toche) | 67 | 10 | Sí, pero **54 son de una sola persona (81 %)** |
| *Zonotrichia capensis* (copetón) | 62 | 27 | **La mejor repartida** |
| *Troglodytes aedon* (cucarachero) | 59 | 18 | Sí (un autor tiene el 46 %) |
| *Colibri coruscans* (colibrí chillón) | 42 | 20 | Sí |
| *Mimus gilvus* (sinsonte) | 35 | 8 | Sí, pero un autor tiene el 69 % |
| *Vanellus chilensis* (alcaraván) | 28 | 12 | Sí |
| *Turdus fuscater* (mirla) | 23 | 12 | Sí |
| *Rallus semiplumbeus* (tingua bogotana) | 14 | 6 | Poco: se reporta con su n |
| *Tyrannus melancholicus* (sirirí) | 12 | 6 | Poco |
| *Synallaxis subpudica* (chamicero) | 10 | 5 | Poco |
| *Elaenia frantzii*, *Spinus psaltria* | 8 cada una | 3 | Muy poco |
| *Molothrus bonariensis* | 7 | 4 | Muy poco |
| *Thraupis episcopus* | 6 | 3 | Muy poco |
| *Piranga rubra* | 4 | 4 | Muy poco |
| *Diglossa humeralis* | 3 | 2 | Muy poco |
| *Diglossa sittoides*, *Spinus spinescens* | 2 cada una | 2 | Anecdótico |
| *Cistothorus apolinari*, *Orochelidon murina* | 1 cada una | 1 | Anecdótico |
| *Columba livia*, *Pyrocephalus rubinus*, *Zenaida auriculata* | **0** | — | **No entran en la calle** |
| Barranquero, guacharaca y tucán (las desconocidas) | **0** | — | La calle **no puede medir** el "no la conozco" |

**Tres cosas que cambian cómo se lee la cifra de la calle:**

1. **Una sola persona aporta 184 de los 394 audios (47 %).**
   - La siguiente aporta 33 y la tercera 25.
   - Con eso, el acierto en la calle mide sobre todo **cómo le va al modelo con el celular y los sitios de esa persona**.
   - El intervalo de `evaluar.py` sortea **grabaciones**, no autores: con tanta concentración sale **más estrecho de lo que
     es** [INFERIDO].
   - **Propuesta para David (es su archivo):** reportar también la calle con un **tope de 5 audios por autor y especie**, o
     sortear por autor en el intervalo. Si se prefiere no tocar `evaluar.py`, se puede sacar un `data/calle_tope.csv` desde
     aquí. **Se decide antes de las 2:15**, porque la calle se mide una sola vez.
2. **Solo 7 aves tienen 20 audios o más.** El F1 macro de la calle promedia aves con 60 audios y aves con 1: hay que
   mostrarlo **junto con la tabla por especie** (`por_especie.csv` ya trae la n).
3. **En la calle no hay desconocidas.** El "no la conozco" se mide solo en el examen, con las 90 grabaciones de Xeno-canto.

### Para medir la calle en el PC de David

La medición de la calle (`python src/evaluar.py --parte calle --final`) corre donde están `data/trozos.npy` y los pesos:
**en el PC de David**. Pero los audios de la calle **no se suben al repo**. Dos caminos:
- **David corre `python src/calle.py` en su PC** (unos 10 minutos y 600 MB). Puede salir alguna observación nueva de
  iNaturalist entre una corrida y otra: se comprueba que el `calle.csv` que se mide sea igual al del repo.
- **O Luis le pasa la carpeta `data/calle/`** por USB.

## 1b. La calle con tope de 5 audios por autor y ave: `src/calle_tope.py`

Una persona aporta 184 de los 394 audios. Para que no decida sola la cifra:
- `data/calle_tope5.csv` deja **máximo 5 audios por autor y por ave**, sorteados con semilla 42: **269 audios, los mismos
  76 autores y 20 aves**.
- Con `--predicciones` recalcula top-1, top-3 y F1 macro sobre esa lista, con **dos intervalos**: sorteando grabaciones
  (como `evaluar.py`) y **sorteando autores**.
- **No toca `evaluar.py`** (es de David): lee las predicciones que ese script ya dejó.

**Medido con BirdNET (19 dic, 12:45):**

| | Calle completa (394) | Calle con tope (269) |
|---|---|---|
| Top-1 | 83,8 % | 84,0 % |
| IC 95 %, sorteando grabaciones | 80,2 a 87,3 % | 79,9 a 88,1 % |
| IC 95 %, sorteando autores | 81,0 a 89,7 % | 80,3 a 89,2 % |
| F1 macro | 0,788 | 0,797 |

**En BirdNET el tope casi no cambia la cifra**, y el intervalo por autores sale algo más ancho. La concentración era un
riesgo y **se midió: para BirdNET no distorsiona**. Para nuestro modelo se mide igual a las 2:45. Si ahí sí cambia, se
reportan las dos.

## 1c. "No la conozco" en la calle: `data/calle_desconocidas.csv` y `src/rechazo_calle.py`

**El hueco:** las 3 desconocidas del plan (barranquero, guacharaca y tucán) tienen **0 audios de calle**. El "no la
conozco" solo se podía medir con Xeno-canto.

**Lo que se hizo:** se contaron 27 aves más de Bogotá. Las 7 que **no están en el modelo** y tienen 10 o más audios de
calle con licencia libre se usan **como desconocidas de la calle, sin entrenarlas**:

| Ave nunca vista | Nombre común | Audios |
|---|---|---:|
| *Rupornis magnirostris* | gavilán caminero | 52 |
| *Buteo platypterus* | gavilán aliancho | 22 |
| *Systellura longirostris* | guardacaminos | 19 |
| *Contopus virens* | pibí oriental | 16 |
| *Chrysomus icterocephalus* | monjita | 13 |
| *Sturnella magna* | chirlobirlo | 11 |
| *Grallaria ruficapilla* | compra pan | 10 |

- **Total: 143 audios.** Se quitaron 10 sin licencia y 4 que coinciden en autor y fecha con Xeno-canto.
- Quedaron fuera las que tenían menos de 10: colibrí menor (6), periquito (7), canario (3) y otras con 0-4.
- `src/rechazo_calle.py --final` mide **qué parte rechaza** con el umbral que ya escogió `evaluar.py` en validación, con
  un intervalo sorteando autores, y **con qué ave confunde** a las que no rechaza.
- Tiene la misma guarda que el examen: **sin `--final` no corre, y no se repite**.
- **Comprobado sin mirar el resultado:** con un tono sintético de 3 kHz, el modelo carga en CPU y responde `sin_ave`.

**¿Por qué no se entrenan estas 7 como aves nuevas?** Se puede: tienen de sobra en Xeno-canto (gavilán caminero 624,
compra pan 338, pibí 311, guardacaminos 143, monjita 95). Pero eso obliga a rehacer la descarga, los trozos y R1-R4, la
app y las fichas antes de las 2:45. Y **como desconocidas valen más**: son lo único que mide el "no la conozco" en la
calle [INFERIDO; la decisión es de David, que tiene el entrenamiento].

## 2. BirdNET como comparación: `src/comparar_birdnet.py`

```
python src/comparar_birdnet.py                    # sobre data/calle.csv
python src/comparar_birdnet.py --lista otro.csv   # cualquier CSV con archivo y especie
```

- Paquete `birdnet` (BirdNET 3.0 en ONNX, CPU). La primera vez baja el modelo; después corre sin internet.
- **BirdNET 3.0 conoce las 26 aves** (las 23 y las 3 desconocidas) entre sus 11.725 etiquetas. El cucarachero aparece como
  *T. aedon* y como *T. musculus*: se juntan.
- Se limita a nuestras 23 aves. La puntuación de cada ave en una grabación es **la máxima de sus segmentos de 3 s**.
- Deja `evaluacion/birdnet/<lista>/predicciones.csv`, con el **mismo formato** que las predicciones de `evaluar.py`, y un
  `resumen.md`.
- **No es un modelo nuestro ni se entrena**, así que correrlo antes de las 2:15 no rompe la regla de "una sola vez".
- **Ojo:** BirdNET se entrenó con Xeno-canto y Macaulay, y puede haber oído algunas de estas grabaciones. Su cifra es **una
  referencia**, no una competencia limpia [INFERIDO].

**Resultado sobre la calle (19 dic, 12:20):** 394 grabaciones, todas con puntuación, limitado a nuestras 23 aves y una
respuesta por grabación.
- **Top-1: 83,8 %**
- **Top-3: 96,4 %**
- **F1 macro: 0,788**

El detalle por ave está en `evaluacion/birdnet/calle/resumen.md`.

**Cómo leerlo:**
- **Es la vara que tiene que alcanzar nuestro modelo en la calle.** Para comparar se usan **los mismos 394 audios** y la
  misma regla de una respuesta por grabación. BirdNET se entrenó con muchísimos más datos, y puede haber oído algunos de
  estos audios.
- La pregunta para la demo no es "¿le ganamos a BirdNET?". Es **"¿cuánto se acerca un modelo entrenado hoy en un portátil
  al de Cornell, en las aves de Bogotá?"**.
- BirdNET también falla. Sus errores más claros están en el **sinsonte** (25 de 35), la **mirla** (16 de 23) y el **chamón**
  (4 de 7). Si el nuestro acierta más en alguna de ellas, es un dato bueno para contar.
- No se compara el examen: los audios del examen están en el PC de David. Si se quiere, él corre
  `python src/comparar_birdnet.py --lista <csv del examen>`.

## 3. El entorno en el portátil de Luis

- Python **3.12.16**, con `uv` (`python -m uv venv --python 3.12 .venv`) y `requirements.txt`.
- **Además, `birdnet`**, que no está en `requirements.txt` porque solo lo usa este puesto. Se instala con
  `uv pip install birdnet`. No cambió `numpy` (sigue en 2.5.5).
- **ffmpeg** en el PATH, para convertir los audios de iNaturalist.
- **Sin GPU:** todo lo de este puesto corre en CPU.

## 4. Las fichas: `app/fichas.json`

- **Formato:** el que pidió Juan Manuel. La clave es el nombre científico, cada dato curioso es `{"texto", "fuente"}`, y
  `categoria_uicn` lleva `fuente_uicn` (la ficha de la especie en iucnredlist.org).
- **De dónde salen los datos:** del resumen de Wikipedia de cada especie, en español o en inglés, bajado hoy por su API.
  **Cada dato tiene su URL.** No se escribió ningún dato de memoria.
- **La UICN:** sale de iNaturalist, que trae el enlace a la evaluación de la UICN de cada especie. **Cucarachero de pantano:
  EN; tingua bogotana: VU; las otras 21: LC.**
- **`categoria_colombia` va vacía:** la app muestra "Colombia: por verificar". El anexo de la Resolución 0126 de 2024 es
  un PDF escaneado y no se pudo leer.
- **`por_verificar`** (la app nunca lo muestra) anota tres cuidados:
  - el **cucarachero**: la página de *T. aedon* ya describe al de Norteamérica, así que los datos salen de *T. musculus*;
  - el **petirrojo**: el de Bogotá podría ser *P. obscurus*;
  - el **alcaraván**: los nombres que da el dato son del sur del continente.
- **Para verificar antes de la demo:** abrir la ficha UICN del cucarachero de pantano y de la tingua (los enlaces están en
  el JSON) y confirmar EN y VU.

## 5. La regla de "no la conozco": app contra `evaluar.py`

Juan Manuel pidió medir la misma regla que aplica la app. **Coinciden en lo que importa:**
- la app responde "no oigo ningún ave" si gana `sin_ave`, y "no la conozco" si la primera probabilidad es menor que el umbral;
- `evaluar.py` le pone confianza 0 cuando gana `sin_ave`, así que ese caso también cuenta como no respondido;
- **"Responde" en `evaluar.py` es lo mismo que "la app muestra un ave"**.

**Una diferencia pequeña [INFERIDO]:**
- en validación y examen, `evaluar.py` usa los trozos que preparó `datos.py` (filtra los silenciosos);
- `predecir()`, que es lo que usa la app, toma los 6 trozos de más energía del audio;
- en la calle, los dos usan `predecir()`, así que ahí la cifra es exactamente la de la app.
