# App de la demo: diseño

Puesto 3 (Juan Manuel). Fecha: 19 de diciembre de 2026. Manda `PLAN.md`; este documento solo baja a detalle la parte de la app.

## Para qué es

En 3 minutos el jurado tiene que ver que **nuestro modelo, entrenado hoy, oye un canto y dice qué ave es**. También tiene que ver **cuánto baja el acierto al llevarlo a la calle**. La app es la cara del trabajo de David, Luis Ángel y Camilo. No entrena nada: lee lo que ellos entregan y lo muestra bien.

Tiene que funcionar **sin internet** en el Mac de Juan Manuel, con audios ya grabados, y no puede fallar en vivo.

## Metas

1. **Pestaña Sonido:** subes un audio o eliges un ejemplo y ves:
   - el espectrograma,
   - las 3 aves más probables,
   - la foto y la ficha de la primera,
   - o "No la conozco" o "No oigo ningún ave".
2. **Pestaña Foto:** subes una foto o la tomas con la cámara del portátil o con el celular. La respuesta sale sola, sin botón. Muestra las mismas 3 aves y la misma ficha. Cómo funciona el celular está en "Cómo se lanza".
3. **Alerta de especie amenazada:**
   - Dice "posible" y muestra a quién avisar.
   - No envía nada.
   - No muestra coordenadas.
4. **Pestaña Resultados:** muestra las métricas que entrega el equipo, sin copiar números a mano.
   - Lo principal es la caída del acierto: validación → examen → calle.
   - Cada modelo va por separado.
5. **Conectar el trabajo de los demás es soltar un archivo.** No hay que editar código.
   - Si falta un modelo, la app usa uno de prueba y lo dice en grande.
6. **Pestaña Hackatón:** las características del modelo y del proyecto, para el jurado. **El contenido lo escribe e integra el equipo.** La app solo lo muestra con el mismo diseño.
7. Arranca con un comando y abre el navegador solo.

## Lo que no hace

- No entrena ni toca archivos de otros puestos. Solo los lee.
- No combina foto y sonido en una sola predicción. `PLAN.md`: "No decimos que juntos aciertan más si no lo medimos".
- No guarda confirmaciones de usuarios, no tiene mapa y no consulta eBird. Eso es trabajo futuro, en la diapositiva.
- No usa cámara en vivo cuadro a cuadro.
- Las diapositivas y el video de respaldo son otro trabajo del puesto 3. Este diseño solo cubre la app.

## Lo que la haría fracasar aunque funcione

- Mostrar el resultado del modelo de prueba sin que se note que es de prueba.
- Mostrar un dato curioso o una categoría de amenaza sin su fuente.
- Mostrar una cifra sin su número de audios o sin su intervalo, cuando lo hay.
- Usar en los ejemplos de la demo audios con los que se entrenó el modelo. Inflaría lo que ve el jurado.
- Necesitar internet: fuentes de Google, fotos remotas, analítica de Gradio.
- Que una excepción tumbe la app en vivo. Todo error se muestra como mensaje en la tarjeta.

## Lo que hay hoy en el repo (revisado a las 11:53)

| Pieza | Estado | Quién |
|---|---|---|
| `src/predecir.py` → `predecir(ruta)` | **Listo.** Devuelve `[(nombre_cientifico, prob), ...]` ordenado. Ya normaliza los trozos igual que el entrenamiento. CPU y sin internet | David |
| `pesos/modelo.pt` | **Listo (R1).** EfficientNet-B0. Trae 24 salidas: 23 aves y `sin_ave` | David |
| `runs/R1-ajuste-ruido/` | `metricas.csv` por época (validación **con** ruido de ciudad), `curvas.png`, `config.json` | David |
| R2, R3, R4 y curva de ruido | En cola (`src/cola.py`). Saldrán en `runs/<nombre>/` | David |
| `src/evaluar.py`, `data/calle.csv`, umbral, `app/fichas.json` | No existen aún | Luis Ángel |
| Modelo de fotos | No existe aún. El notebook base usa una capa `Lambda` para el preprocesado de ResNet50 | Camilo |

Las cifras del commit de R1 (top-1 78,3 %, IC 95 % de 73,0 a 83,6, top-3 90,2 %, F1 macro 0,745, 244 grabaciones) son **solo aves**. En cambio, `metricas.csv` mezcla el ruido de ciudad. **La app no saca cifras de portada de `metricas.csv`**: ese archivo solo alimenta las curvas.

## Restricciones

- Python 3.12, Gradio 6.34 (fijado en `requirements.txt`). En Gradio 6, `theme`, `css`, `js` y `head` van en `launch()`, no en `gr.Blocks()`.
- Mac con Apple Silicon y CPU. `predecir()` de sonido tarda menos de 1 s por audio de hasta 30 s. Se mide al construir.
- Sin internet en la demo:
  - `GRADIO_ANALYTICS_ENABLED=False`;
  - fuentes del sistema, sin Google Fonts;
  - fotos y fichas en disco.
- Juan Manuel solo escribe en `app/` y `artes/`. `app/fichas.json` es de Luis Ángel.
- `.gitignore` excluye `*.wav`, `*.mp3` y `data/**`. Los audios de ejemplo viven solo en el disco del Mac de la demo, no en el repo.
- TensorFlow no está en `requirements.txt`. Si no está instalado, la pestaña Foto usa el modelo de prueba y no se cae.

## Formas de construirla que se consideraron

| Opción | Qué da | Qué cuesta | Decisión |
|---|---|---|---|
| **Gradio `Blocks` con pestañas, tema propio y HTML para las tarjetas** | Control del diseño, estados claros (vacío, resultado, no la conozco, error) y la pestaña Resultados | Más código que `gr.Interface` | **Elegida.** `PLAN.md` fija Gradio, y la demo es lo que ve el jurado |
| `gr.Interface` con una función por modelo | Se hace en minutos | No caben la alerta, la ficha, la pestaña de resultados ni los estados | Descartada |
| Streamlit (lo proponía `docs/PLAN_QUIEN_CANTA.md`) | — | Contradice `PLAN.md` | Descartada: manda `PLAN.md` |

**La foto "en tiempo real"** (decisión de Juan Manuel, que pidió "el mejor diseño"):
- **A. Elegida:** foto tomada con la cámara o subida desde un archivo, con respuesta automática en cuanto llega. Se puede repetir con fotos guardadas.
- **B. Descartada:** cámara en vivo cuadro a cuadro. En la sala la cámara vería personas y pantallas, y en CPU iría a saltos.

## Cómo se conecta el trabajo de cada uno

La app busca cada pieza al arrancar y en cada predicción. Si falta, sigue funcionando.

| Pieza | Dónde la busca | Si falta |
|---|---|---|
| Modelo de sonido | `src/predecir.py` y `pesos/modelo.pt` | Modelo de prueba con aviso "MODELO DE PRUEBA" |
| Modelo de fotos | `imagen/predecir.py` con `predecir(ruta)`, mismo formato que el de sonido | Igual: modelo de prueba con aviso |
| Fichas | `app/fichas.json` (formato abajo) | Nombre común (tabla de `PLAN.md`, en el código de la app) y nombre científico. Sin datos curiosos |
| Categoría de amenaza | `fichas.json` (campo de la UICN con su fuente) | Lista provisional: tingua bogotana VU, cucarachero de pantano EN. Se muestra "UICN, por confirmar" |
| Umbral de "no la conozco" | `app/config.json`, `umbral_sonido` y `umbral_foto` | 0,40, marcado como provisional |
| Umbral de alerta | `app/config.json`, `umbral_alerta` | 0,60. Es más alto porque una falsa alerta cuesta más |
| Métricas | `resultados/*.json` (formato abajo) y `runs/*/` | La tarjeta dice "pendiente" |
| Audios de ejemplo | `app/ejemplos/*.wav\|mp3\|m4a` con `app/ejemplos/ejemplos.csv` (`archivo, especie, autor, licencia, url, origen`) | La lista de ejemplos sale vacía. Subir archivo sigue funcionando |
| Fotos de cada ave | `app/fotos/<Genero_especie>.jpg` con `app/fotos/fotos.csv` (`especie, archivo, autor, licencia, url`) | Un recuadro con el nombre en vez de la foto |

### Lo que hay que pedir a los compañeros (Juan Manuel lo envía hoy)

**A Camilo:** `imagen/predecir.py` con `predecir(ruta)` que devuelva `[(nombre_cientifico, prob), ...]` de mayor a menor, con los mismos 23 nombres. Además:
- Sin capa `Lambda`. Keras 3 no la carga desde `.keras` sin desactivar `safe_mode`. El preprocesado de ResNet50 va dentro de `predecir()`.
- Si guarda solo la capa final, `predecir()` debe armar ResNet50 con los pesos de ImageNet. Esos pesos deben estar ya bajados en el Mac de la demo antes de quedarse sin internet.
- El orden de las especies va guardado junto al modelo, no escrito a mano.

**A Luis Ángel:** dos cosas.
- El umbral elegido en validación (un número), para `app/config.json`.
- `evaluar.py` debe escribir un `resultados/<modelo>.json` por modelo con este formato. Si no le da tiempo, Juan Manuel lo llena a mano con las cifras que le pase:

```json
{
  "modelo": "R1-ajuste-ruido",
  "tipo": "sonido",
  "descripcion": "EfficientNet-B0, ajuste fino con ruido de ciudad",
  "pruebas": {
    "validacion": {"top1": 0.783, "top3": 0.902, "f1_macro": 0.745, "ic95_top1": [0.730, 0.836], "n": 244},
    "examen":     {"top1": null, "top3": null, "f1_macro": null, "ic95_top1": null, "n": null},
    "calle":      {"top1": null, "top3": null, "f1_macro": null, "ic95_top1": null, "n": null}
  },
  "no_la_conozco": {"umbral": null, "rechaza_desconocidas": null, "n": null},
  "figuras": ["runs/R1-ajuste-ruido/curvas.png", "resultados/R1_confusion.png"]
}
```

Cualquier campo puede venir en `null` o faltar. La app muestra "pendiente" en su lugar.

**La regla de "no la conozco" que aplica la app.** Se le manda a Luis Ángel para que `evaluar.py` mida exactamente lo mismo:
1. Se toma la salida de `predecir()` tal cual: las 24 salidas, con `sin_ave` incluida y sin volver a escalar.
2. Si la primera es `sin_ave`, la respuesta es "No oigo ningún ave".
3. Si no, y la primera probabilidad es menor que `umbral_sonido`, la respuesta es "No la conozco".
4. Si no, se muestra el ave.

En la foto es igual, sin el paso 2.

**El formato de `app/fichas.json`.** La app lee el de la sección U1 de `docs/PLAN_QUIEN_CANTA.md`. Así Luis Ángel no tiene que cambiar nada. La app acepta:
- **El archivo:** una lista de fichas o un objeto con el nombre científico como clave. En la lista, la clave es `nombre_cientifico`.
- **Los datos curiosos (`datos_curiosos`):** cada uno puede ser texto, o `{"texto": ..., "fuente": url}`.
- **Cuándo se muestra un dato:**
  - si tiene su propia fuente, se muestra con ella;
  - si es texto suelto, se muestra solo si la ficha trae `fuentes` no vacía, con esas fuentes debajo;
  - sin ninguna fuente, no se muestra.
- **`por_verificar`:** nunca se muestra.
- **La alerta:** solo la dispara `categoria_uicn` con `VU`, `EN` o `CR`. `categoria_colombia` se muestra como texto. Si viene vacía, se lee "Colombia: por verificar".
- **Las fotos:** si `fotos.csv` no tiene foto de un ave y la ficha trae `foto`, `credito_foto` y `licencia_foto`, se usan esas.
- **Lo que se le pide a Luis Ángel:** clave por nombre científico y datos en la forma `{"texto", "fuente"}`, si le da tiempo.

**Las cifras del modelo de fotos.** La app también lee `imagen/resultados.json`, con el mismo formato y `"tipo": "foto"`, y las PNG de `imagen/`. Así Camilo escribe solo en su carpeta. Se suma a lo que se le pide a Camilo.

## Lo que ve la persona

### Pestaña Sonido

```
 ¿Quién canta?           [ Sonido ] [ Foto ] [ Resultados ] [ Hackatón ]
 ───────────────────────────────────────────────────────────────────────
 ┌ Audio ───────────────────┐   ┌──────────────────────────────────────┐
 │ ▸ subir o grabar         │   │ ⚠ POSIBLE ESPECIE AMENAZADA (si aplica)│
 │ ─ Ejemplos ───────────── │   │ ┌────────┐  Mirla patinaranja         │
 │  • Mirla (calle, hoy)    │   │ │  foto  │  Turdus fuscater           │
 │  • Copetón (validación)  │   │ └────────┘  82 %  ▓▓▓▓▓▓▓▓░░           │
 │  • Barranquero (nunca    │   │   Foto: autor · CC BY                │
 │    entrenada)            │   │ 2. Copetón          9 %  ▓░░░         │
 └──────────────────────────┘   │ 3. Sinsonte         4 %  ░░░░         │
                                │ Lo que oyó el modelo                 │
                                │ [ espectrograma, trozos de 5 s ]     │
                                │ Ficha: 2 datos curiosos (con fuente) │
                                └──────────────────────────────────────┘
```

- Un ejemplo se escoge con un clic y la predicción corre sola. Un archivo subido también.
- **El espectrograma es el mismo que ve el modelo.** Se hace con `Mel` de `src/audio.py` y los mismos trozos de 5 s, separados con una línea fina.
- Estados de la tarjeta:
  - **vacío:** cómo se usa;
  - **resultado;**
  - **"No la conozco":** la primera probabilidad no llega al umbral. Muestra "Acércate, graba 10 s más o sube una foto", y las 3 aves en gris como "se parece a…";
  - **"No oigo ningún ave":** gana `sin_ave`;
  - **error:** "No pude leer este archivo", sin traza.
- El micrófono queda como segunda opción. La demo usa archivos.

### Pestaña Foto

La misma tarjeta, la misma ficha y la misma alerta. La entrada es una foto: subida, de la cámara o pegada del portapapeles. No tiene espectrograma ni estado `sin_ave`.

### Alerta

Sale si la especie con más probabilidad está amenazada **y** pasa `umbral_alerta`:
- Texto: "Posible [nombre], especie [categoría] según la UICN".
- Pide confirmarla con foto antes de reportar.
- Muestra los canales de la Secretaría Distrital de Ambiente como texto y enlaces `tel:` y `mailto:`:
  - 318 712 5560 y 318 827 7733 (también WhatsApp),
  - 601 377 8854,
  - fauna@ambientebogota.gov.co,
  - Línea 123.
- Lleva una nota: "La app no envía nada ni guarda ubicaciones".
- Si la amenaza viene de la lista provisional, dice "por confirmar".

### Pestaña Resultados

```
 Del internet a la calle · modelo de sonido R1
 ┌ Validación ┐ ┌ Examen ┐ ┌ Calle ┐      top-1 con IC 95 % y n
 │ 78 % ±5    │ │ pend.  │ │ pend. │      (barras de la misma escala)
 │ n = 244    │ │        │ │       │
 └────────────┘ └────────┘ └───────┘
 "No la conozco": rechaza X % de las aves nunca entrenadas (n = …)
 Comparación de corridas: R1 · R2 · R3 · R4 (tabla: top-1, top-3, F1)
 Curvas y figuras: galería con pie de foto (curvas.png, confusión, ruido)
 Modelo de fotos: sus propias cifras, aparte
```

- Lo principal es la caída de validación → examen → calle, la idea central de `PLAN.md`.
- La comparación de corridas sale de los `resultados/*.json`. Si una corrida no tiene JSON, se toma de su `metricas.csv` la época de mejor F1, con la nota "validación, incluye ruido de ciudad".
- La galería muestra todas las PNG de `runs/*/`, `resultados/` e `imagen/`, con el nombre del archivo como pie.
- Un botón "Recargar" vuelve a leer los archivos sin reiniciar la app.

### Pestaña Hackatón

Las características del modelo y del proyecto. Pedido de Juan Manuel. **El contenido sobre el modelo lo escribe e integra el equipo**: la app no lo arma sola.

- La pestaña muestra `app/hackaton.md`, escrito en Markdown, con las imágenes que el equipo deje en `app/hackaton/`. Usa la misma tipografía y los mismos colores que el resto.
- La app trae ese archivo como **plantilla**, con los títulos y una línea de ayuda en cada uno, para que el equipo solo rellene:
  1. el reto (AI for Science) y la idea en una frase;
  2. el equipo y quién hizo qué;
  3. los datos y cómo se repartieron;
  4. el modelo de sonido y cómo se entrenó;
  5. el modelo de fotos;
  6. qué hace la app;
  7. trabajo futuro.
- Una sección sin rellenar no se muestra con su línea de ayuda: se ve como "Pendiente".
- Si el archivo no existe, la pestaña dice "Pendiente: aquí va cómo se hizo el proyecto".
- Debajo del texto, la app pone sola la **cuadrícula de las 23 aves**, con foto, nombre común y nombre científico, agrupadas por zona como en `PLAN.md`. Es trabajo de la app (fotos y nombres), no del modelo.
- El botón "Recargar" vuelve a leer el archivo, para que el equipo vea sus cambios sin reiniciar.

### Pie de página, siempre visible

- "Modelo entrenado hoy por el equipo con pesos propios. Audios de Xeno-canto (CC BY-NC-SA y otras), fotos de iNaturalist con crédito a su autor."
- Y una línea que dice qué modelos están cargados y cuáles son de prueba.

## Dirección visual

**Una guía de campo, no un panel de control.**

- **Fondo:** papel claro y cálido.
- **Texto:** tinta casi negra.
- **Color principal:** verde de sabana profundo.
- **Color de alerta:** terracota, para amenazadas y para el aviso de modelo de prueba.
- **Espectrograma:** paleta perceptual (`magma`) sobre fondo oscuro. Es lo único oscuro de la pantalla y por eso atrae la mirada.
- **Tipografía del sistema, sin descargas:**
  - una serif para nombres de aves y titulares;
  - una sans para lo demás;
  - el nombre científico siempre en cursiva.
- **Jerarquía:**
  - la primera ave domina, con foto grande, nombre grande y porcentaje grande;
  - las otras dos van como barras finas.
- **Legibilidad a 3 metros:** el jurado ve un proyector. El porcentaje principal mide al menos 48 px.
- Los valores exactos de color y tamaño los decide quien construye, con esta dirección. Al final se pule con la skill de diseño frontend.

## Cómo se lanza

- `python app/app.py`, desde la raíz del repo, abre el navegador.
- `--compartir` saca un enlace público de Gradio. Necesita internet. Es solo para quien no esté en la sala.
- **Con el celular**, `--red-local` abre la app a la red y escribe en pantalla la dirección para el celular. Funciona así:
  - El celular y el Mac tienen que estar en la misma red, pero no hace falta internet. Si el wifi del evento aísla los equipos, el Mac se conecta a la zona wifi del celular.
  - Por `http` en la red local, el navegador del celular no deja usar la cámara en vivo. **El celular usa el botón de subir foto**, que abre la cámara del teléfono, y la foto llega a la app.
  - Si se quiere la cámara en vivo desde el celular, se usa `--compartir`, que es `https`, pero necesita internet.
- Antes de la demo:
  1. correr `app/revisar.py`: dice qué piezas encontró (modelos, fichas, fotos, ejemplos, resultados) y si son reales o de prueba;
  2. probar con el wifi apagado.

## Ejemplos de la demo

- Solo se usan audios que el modelo **no** vio al entrenar:
  - de la parte `valida` o `desconocida` de `data/trozos.csv`;
  - de `data/calle.csv` y `data/hoy.csv`.
- Un script de la app baja unos 6. Cada uno sale con su autor, su licencia y su origen ("validación", "calle", "nunca entrenada", "grabado hoy"):
  - 3 aves comunes,
  - 1 amenazada para mostrar la alerta,
  - 1 nunca entrenada para mostrar "no la conozco",
  - 1 de ruido.
- **No se usan audios del examen.** El examen lo corre Luis Ángel una sola vez.
- **Se escogen probándolos antes con el modelo** (decisión de Juan Manuel):
  - el script baja varios candidatos de cada caso, los pasa por la app con su misma regla y sus mismos umbrales, y deja uno que muestre bien cada caso;
  - debajo de la lista de ejemplos sale siempre: "Ejemplos escogidos para mostrar cada caso. El acierto real está en Resultados".
- **Si ningún audio de ave amenazada pasa `umbral_alerta`, no se baja el umbral.** La alerta queda sin ejemplo de sonido. Se muestra con una foto en la pestaña Foto si el modelo de Camilo es real; si no, en la diapositiva.

## Fotos de cada ave

- Un script de la app baja una foto por cada una de las 23 aves desde iNaturalist, con internet y una sola vez.
- Solo se aceptan licencias `cc0`, `cc-by`, `cc-by-sa` y `cc-by-nc`.
- Cada foto se reduce a unos 800 px y se guarda en `app/fotos/`, con su autor, licencia y enlace en `fotos.csv`. Estas sí entran al repo.
- Si un ave no tiene foto con esas licencias, queda sin foto y la app muestra el recuadro con el nombre.
- Estas fotos son para mostrar, no para entrenar. Las de entrenar son de Camilo y están en `imagen/`.

## Lo que queda a quien construye

- Estructura de archivos dentro de `app/` y nombres de funciones.
- Colores y tamaños exactos dentro de la dirección visual.
- Cómo se dibuja el espectrograma (matplotlib a imagen está bien).
- La línea de tiempo por trozos bajo el espectrograma (P7). Se hace solo si sobra tiempo.
