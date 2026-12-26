# ¿Quién canta? Aves del mundo

Página que dice qué ave es, por su canto o por una foto, de una lista de 11.131. Todo corre en el navegador: el audio, la foto
y el lugar no salen del equipo de la persona.

## Construir

Desde la raíz del repo, en este orden:

```
.venv\Scripts\python -X utf8 mundo\armar_navegador.py     oido.onnx.* y oido.json
.venv\Scripts\python -X utf8 mundo\armar_ojo.py           ojo.onnx.* y ojo.json. Sin esto la página dice "La foto llega pronto"
.venv\Scripts\python -X utf8 web\construir_mundo.py       lo demás. Tarda unos segundos
```

Cuando algo cambia no hace falta todo:

| Cambió | Se corre | Se prueba con `node correr.cjs` |
|---|---|---|
| `mundo/calculos/oido.npz` | `armar_navegador.py` y `construir_mundo.py` | `oido` |
| `ojo.npz` o `recorte.npz`, en la misma carpeta | `armar_ojo.py` y `construir_mundo.py` | `ojo` |
| `mundo/calibracion.json` | `construir_mundo.py` | `calibracion` |
| `mundo/datos/fichas.csv` | `construir_mundo.py` | `fichas_csv` |
| la lista de especies, sus fotos o el mapa | `construir_mundo.py` | `lista lugar estados` |
| un `.js`, `index.html`, `mundo.css` o `../guia.css` | `construir_mundo.py --huella` | lo que toque. Si baja o guarda algo, también `red versiones` |

Con un oído o un ojo nuevo cambia también la calibración: se mide antes de armar. Si `mundo/servidor.py` está abierto, se
cierra y se abre otra vez. Antes de publicar, `pytest mundo/pruebas/test_pagina.py` revisa en segundos que nada quedó a medias.

De dónde sale cada archivo:

| Fuente | Archivo | |
|---|---|---|
| `especies_mundo.csv`, `inat_taxones.csv` | `especies.json` | nombres, familia, UICN y una foto libre |
| `fichas.csv` | `fichas/N.json` | resumen y canto, de a 256 especies. La página baja solo el que necesita |
| `modelos_base/geo`, `mapa_propio.npz` | `lugar.onnx`, `mapa.bin`, `lugar.json` | la misma cuenta de `mundo/lugar.py` |
| `mundo/calibracion.json` | `calibracion.json` | copia. El bloque que falte queda con números de arranque, sin medir |
| `mundo/resultados/` | `calibracion.json`, bloque `examen` | qué tan seguido acertó. Lo cuenta la pestaña "Las aves" |
| los modelos | `control` y `cuenta`, dentro de `oido.json` y `ojo.json` | lo que deben dar con una entrada fija, para saber si la GPU de un equipo sirve, y su propia calibración |

El mapa va entero (3,3 MB) porque pedir un pedazo diría dónde está la persona.

## Publicar otra versión

Nadie que ya tenga la página puede quedar sin modelo ni con archivos revueltos, aunque tenga mala señal:

- **La página** sale completa de lo que quedó guardado en el equipo. `servicio.js` lleva la huella de todos los archivos: si
  cambia, el navegador guarda aparte el juego nuevo y lo usa la próxima vez que se abra la página. Recargar no basta, hay que
  cerrarla. Si nadie corre `construir_mundo.py --huella`, la gente sigue viendo la vieja: por eso existe `test_pagina.py`.
- **Los modelos** se usan con su propio `.json`, que trae adentro su calibración. El que ya estaba sirve hasta que el nuevo
  baja completo. En un computador o con wifi baja solo; en un celular con datos se ofrece y la persona decide.
- **Lo que sí obliga a volver a bajar con señal** es cambiar la lista de especies o la versión de ONNX Runtime
  (`VERSION_ORT`): con otra lista los nombres saldrían cambiados. Hay que evitarlo cuando se pueda.
- Una página nueva puede abrir un modelo viejo. Si cambia la forma de `oido.json` o de `ojo.json`, tiene que entender las dos.
- **Esta es la página principal.** `web/publico/_redirects` manda la dirección sola a `/mundo/`. La de la hackatón, con las 23 aves de Bogotá, está en
  `/hackathon/`: solo se mudó su `index.html`, y sus demás archivos siguen en `web/publico/`, porque esta página usa varios.
- **La página de Bogotá se publica en el mismo paso**, y Cloudflare deja de servir lo que falte en `web/publico/`. Sus modelos (`modelo.onnx`,
  `fotos.onnx` y `ort/`) no van en git: si faltan, `test_pagina.py` falla y no se publica. `node correr.cjs bogota` la abre y la prueba.

## Ver

```
node web/pruebas_mundo/servidor.cjs      abre http://localhost:8790/mundo/
```

Con `--completo` finge el motor grande y con `--ojo` el modelo de foto. El micrófono y la ubicación solo funcionan en
localhost o con https. Para probar un motor en particular: `?motor=webgpu`, `?motor=wasm` o `?motor=ligero`.

## Probar

```
cd web/pruebas_mundo && npm install && npx playwright-core install firefox webkit      una sola vez
PYTHONUTF8=1 ../../.venv/Scripts/python falsos.py          audios, fotos y un modelo de foto de mentira
PYTHONUTF8=1 ../../.venv/Scripts/python falsos.py real     la red de fotos de verdad, mientras no esté ojo.json

node correr.cjs todo                                       todas. Unos 45 minutos
node correr.cjs oido                                       las que tocan cuando cambia el modelo de sonido
node correr.cjs paridad servidor                           solo esas
RUTA='?motor=ligero' SIN_GPU=1 node correr.cjs todo        con la tarjeta ocupada o poca memoria libre
MOTOR=real node correr.cjs servidor                        contra mundo/servidor.py con sus propias redes
XENO=1 node correr.cjs hilos                               además pide dos veces un canto de verdad a Xeno-canto
```

Deja las capturas en `capturas/` y los números en `salidas/`. Hay que mirar las capturas. Mientras corre una prueba no se
debe tocar `web/publico/mundo/`: la está sirviendo.

## La cuenta

Es la de `mundo/decidir.py`, escrita otra vez en `cuenta.js`. `node correr.cjs cuenta` las compara con casos al azar, sin
navegador. En `calibracion.json` hay dos números opcionales para juntar los tramos. `filo`: cuánto manda el mejor; si
falta, 1. `volumen`: cuánto más pesan los que suenan más fuerte entre 1 y 10 kHz; si falta, 0, y todos pesan igual.

El audio se pasa de 48 a 32 kHz aquí, con el filtro de ffmpeg. Si lo hace el navegador, apaga los agudos.

La foto también se achica aquí, con la cuenta de Pillow (`achicar`, en `cuenta.js`): da los mismos bytes con que se entrenó y se midió. Cada navegador
usa otro filtro, y eso alcanzaba para cambiar una respuesta. Los colores sí los convierte el navegador: en 400 fotos con Display P3 o Adobe RGB, como las
de iPhone, acierta 91,5 % convertidas y 92,0 % sin convertir.

## Cómo decide dónde correr

- **Menos de 16 GB** de memoria, o sea casi todos los celulares: WASM en modo ligero. ONNX Runtime no prepara los pesos de
  antemano: pide mucha menos memoria y tarda un poco más. Safari y Firefox no dicen cuánta memoria hay: se tratan así.
- **16 GB o más:** WebGPU, si el navegador la presta y da lo mismo que la CPU con un sonido fijo. Si no, WASM completo.
- Con menos de 16 GB el oído y el ojo no se quedan abiertos a la vez: al abrir uno se cierra el otro, y se vuelve a abrir
  solo cuando hace falta.

| Equipo | Abrir el oído | Responder 20 s de audio | Cada tramo de 5 s | Cada vista de una foto | Memoria, lo más alto |
|---|---|---|---|---|---|
| Menos de 16 GB, 4 hilos | 2,7 s | 1,9 s | 0,4 s | 0,4 s | 883 MB |
| Menos de 16 GB, 1 hilo, como Safari | 2,6 s | 3,9 s | 0,9 s | sin medir | 875 MB |
| 16 GB o más, sin GPU, 4 hilos | 2,0 s | 1,4 s | 0,3 s | 0,3 s | sin medir |
| 16 GB o más, con GPU | 4,8 s | 1,7 s | 0,4 s | 0,15 s | sin medir |

Son del 25 de diciembre de 2026, con los modelos que están en la página, en un portátil con Ryzen 9 270 y Chrome, casi sin
nada más corriendo. Con el PC ocupado en otros cálculos tardó entre dos y tres veces más. La gráfica es la integrada del
portátil: le sirve a las fotos y al sonido no. En un celular no se ha medido. `node correr.cjs tiempos memoria fotoreal` los
repite y los deja en `salidas/`. La primera visita baja unos 147 MB y la primera foto,
otros 63; después queda todo guardado.

Los 4 hilos necesitan que el servidor mande `Cross-Origin-Opener-Policy: same-origin` y
`Cross-Origin-Embedder-Policy: credentialless`. Están en `web/publico/_headers`, solo para `/mundo/*`. Safari no entiende
la segunda y sigue con un hilo. No sirve `require-corp`: bloquea los cantos de Xeno-canto.

## Qué hay en cada archivo

| Archivo | Para qué |
|---|---|
| `pagina.js` | arranque y pestañas |
| `sonido.js`, `audio.js` | grabar, leer, partir en tramos, línea de tiempo |
| `foto.js`, `ojo.js` | encuadre y foto lista para el modelo: una vista del centro y otra del ave si sale pequeña |
| `lugar.js`, `lugares.js` | dónde y cuándo |
| `exif.js` | dónde y cuándo se tomó una foto, si el JPG lo trae guardado |
| `cuenta.js` | de lo que dice el modelo a la respuesta |
| `respuesta.js`, `lista.js`, `datos.js` | respuesta, ficha, buscador |
| `trabajador.js`, `motor.js`, `descarga.js` | bajar, guardar y correr los modelos aparte |
| `onnx.js` | abrirlos gastando menos memoria |
| `completo.js` | cliente del motor grande (`mundo/servidor.py`) |
| `servicio.js` | abrir la página sin conexión |
| `mundo.css` | cómo se ve. Parte de `../guia.css`, que es de la página de Bogotá y no se toca |
| `letra/` | Alegreya para los títulos y los nombres científicos: dos archivos de 23 KB con las letras del español y del latín, y su licencia |

## Cómo se ve

- **El verde es el escenario, el papel es lo que sale.** La franja verde de cada pestaña (`.escena`) tiene la única cosa que hay que hacer ahí: grabar,
  poner la foto o buscar. Debajo, en papel, la respuesta, que es la única hoja blanca.
- **El naranja es del canto:** el botón de grabar, los sonidos fuertes del dibujo, la primera ave de la línea de tiempo y el botón principal de las otras pestañas. No se usa para adornar.
- **La portada se recoge** cuando hay un canto o una foto puestos, o en "Las aves", para que la respuesta quepa en la primera pantalla.
- **Las fotos no se recortan** en la respuesta ni en la ficha: a un ave se la reconoce también por la cola y las patas.
- **La letra** sale de Alegreya en `github.com/google/fonts`, con `fontTools`: grosor 800 y cursiva 500, de U+0020 a U+017F y la puntuación. Si falta una letra
  la pone Palatino o Georgia.

## Lo que conviene saber

- **Créditos.** Cada resumen dice de dónde sale y enlaza el artículo y la licencia. Cada canto y cada foto, su autor, su
  licencia y su página. Las frases están en `FUENTES`, en `construir_mundo.py`.
- **Amenazadas.** No se pone su canto ni el enlace a Xeno-canto: sirve para atraerlas. Es una línea en `sobre()`, en
  `respuesta.js`. Tampoco se dice si son comunes en un lugar.
- **Cantos de ejemplo.** Los de Bogotá son los del equipo, menos los de aves amenazadas. Los de otros continentes los arma
  `mundo/armar_cantos.py`, con grabaciones de personas que no entrenaron. Se escogieron porque suenan claro: no dicen qué tan
  seguido acierta.
- **El lugar de la foto.** Muchas fotos traen guardado dónde y cuándo se tomaron. Se usa solo para esa foto, la tarjeta lo dice y se puede
  cambiar; no se guarda ni se manda. Varios celulares lo borran al subir la foto: ahí vale el lugar que escoja la persona.
- **Nombres repetidos.** "Garza real" es *Ardea alba* en Colombia y *Ardea cinerea* en España. El buscador muestra las dos y
  la respuesta siempre trae el nombre científico.
- **Mala señal.** Si la descarga se corta o se queda quieta 20 segundos, sigue desde donde iba. Solo se usa un modelo que haya
  bajado completo, y cada parte se compara con su huella.
- **`servicio.js` no usa `clients.claim()` ni `skipWaiting()`.** Lo primero, en Firefox, dejaba la primera visita un minuto sin
  responder. Lo segundo cambiaría los archivos de una página que alguien está usando.
