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

Con un oído o un ojo nuevo cambia también la calibración: se mide antes de armar. Si `mundo/servidor.py` está abierto, se
cierra y se abre otra vez. Quien ya tenía la página recibe lo nuevo solo: cada archivo se compara con el del servidor.

De dónde sale cada archivo:

| Fuente | Archivo | |
|---|---|---|
| `especies_mundo.csv`, `inat_taxones.csv` | `especies.json` | nombres, familia, UICN y una foto libre |
| `fichas.csv` | `fichas/N.json` | resumen y canto, de a 256 especies. La página baja solo el que necesita |
| `modelos_base/geo`, `mapa_propio.npz` | `lugar.onnx`, `mapa.bin`, `lugar.json` | la misma cuenta de `mundo/lugar.py` |
| `mundo/calibracion.json` | `calibracion.json` | copia. El bloque que falte queda con números de arranque, sin medir |
| `mundo/resultados/` | `calibracion.json`, bloque `examen` | qué tan seguido acertó. Lo cuenta la pestaña "Las aves" |
| los modelos | `*_control.json` | para saber si la GPU de un equipo da lo mismo que la CPU |

El mapa va entero (3,3 MB) porque pedir un pedazo diría dónde está la persona.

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

node correr.cjs todo                                       todas. Unos 40 minutos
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

## Cómo decide dónde correr

- **Menos de 16 GB** de memoria, o sea casi todos los celulares: WASM en modo ligero. ONNX Runtime no prepara los pesos de
  antemano: pide mucha menos memoria y tarda un poco más. Safari y Firefox no dicen cuánta memoria hay: se tratan así.
- **16 GB o más:** WebGPU, si el navegador la presta y da lo mismo que la CPU con un sonido fijo. Si no, WASM completo.

| Equipo | Abrir el modelo | Responder 20 s de audio | Cada tramo de 5 s | Memoria, lo más alto |
|---|---|---|---|---|
| Menos de 16 GB, 4 hilos | 6,4 s | 3,6 s | 1,5 s | 1.061 MB |
| Menos de 16 GB, 1 hilo, como Safari | 6,2 s | 8,1 s | 3,8 s | 935 MB |
| 16 GB o más, sin GPU, 4 hilos | 5,3 s | 3,4 s | 1,1 s | sin medir |
| 16 GB o más, con GPU | 7,2 s | 1,5 s | 0,2 s | sin medir |

Son del 25 de diciembre de 2026 en un portátil con Ryzen 9 270 y Chrome. Las tres primeras filas, con la CPU y la tarjeta
ocupadas en otros cálculos: en un PC libre es más rápido. La última, con el PC libre y el oído anterior, de 74 MB. En un
celular no se ha medido. `node correr.cjs tiempos memoria` los repite y los deja en `salidas/`. La primera visita baja unos
128 MB; después queda todo guardado.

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
| `cuenta.js` | de lo que dice el modelo a la respuesta |
| `respuesta.js`, `lista.js`, `datos.js` | respuesta, ficha, buscador |
| `trabajador.js`, `motor.js`, `descarga.js` | bajar, guardar y correr los modelos aparte |
| `onnx.js` | abrirlos gastando menos memoria |
| `completo.js` | cliente del motor grande (`mundo/servidor.py`) |
| `servicio.js` | abrir la página sin conexión |

## Lo que conviene saber

- **Créditos.** Cada resumen dice de dónde sale y enlaza el artículo y la licencia. Cada canto y cada foto, su autor, su
  licencia y su página. Las frases están en `FUENTES`, en `construir_mundo.py`.
- **Amenazadas.** No se pone su canto ni el enlace a Xeno-canto: sirve para atraerlas. Es una línea en `sobre()`, en
  `respuesta.js`.
- **Nombres repetidos.** "Garza real" es *Ardea alba* en Colombia y *Ardea cinerea* en España. El buscador muestra las dos y
  la respuesta siempre trae el nombre científico.
- **Mala señal.** Si la descarga se corta o se queda quieta 20 segundos, sigue desde donde iba. Sin red solo se usa un modelo
  que haya bajado completo: nunca partes de dos versiones.
- **`servicio.js` no usa `clients.claim()`.** En Firefox dejaba la primera visita un minuto sin responder.
