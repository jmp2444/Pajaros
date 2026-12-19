# App de la demo: ¿Quién canta?

Gradio, sin internet. Puesto 3 (Juan Manuel). Diseño: [DISENO.md](DISENO.md). Plan: [PLAN_APP.md](PLAN_APP.md).

## Arrancar

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv -r requirements.txt -r app/requirements.txt
.venv/bin/python app/revisar.py     # qué piezas encontró la app, y cuáles son de prueba
.venv/bin/python app/app.py         # abre el navegador
```

- `--red-local`: abre la app a la red y escribe la dirección para el celular.
- `--compartir`: enlace público de Gradio. Necesita internet.
- Pruebas: `.venv/bin/python -m pytest app/tests -q`

## Conectar el trabajo de los demás (se suelta el archivo y se pulsa "Recargar")

| Pieza | Archivo | Si falta |
|---|---|---|
| Modelo de sonido (David) | `pesos/modelo.pt` + `src/predecir.py` | Modelo de prueba, con aviso rojo |
| Modelo de fotos (Camilo) | `imagen/predecir.py` con `predecir(ruta)` → `[(nombre_cientifico, prob)]` | Modelo de prueba, con aviso rojo |
| Fichas (Luis Ángel) | `app/fichas.json` (formato U1 de `docs/PLAN_QUIEN_CANTA.md`) | Solo nombres. Un dato sin fuente no se muestra |
| Umbrales (Luis Ángel) | `app/config.json`: `umbral_sonido`, `umbral_foto`, `umbral_alerta`; quitar la clave de `"provisional"` | 0,40 / 0,40 / 0,60 provisionales |
| Cifras (Luis Ángel) | `resultados/<modelo>.json` (formato en `DISENO.md`) | "pendiente" |
| Cifras de fotos (Camilo) | `imagen/resultados.json` | "pendiente" |
| Texto de la pestaña Hackatón | `app/hackaton.md` (las líneas `> Ayuda:` no se muestran) | "Pendiente" |

La regla de "No la conozco": si gana `sin_ave` → "No oigo ningún ave"; si no, y la primera probabilidad es menor que el umbral → "No la conozco".
La alerta solo sale con `categoria_uicn` VU, EN o CR y probabilidad ≥ `umbral_alerta`.

## Fotos y ejemplos (con internet, una vez)

```bash
.venv/bin/python app/bajar_fotos.py                       # 1 foto CC por ave, en app/fotos/
.venv/bin/python app/bajar_ejemplos.py [--ruido x.wav]    # prueba candidatos con el modelo y deja los ejemplos
```

- Los ejemplos salen solo de grabaciones que el modelo no vio al entrenar (partes `valida` y `desconocida`).
- Se escogen probándolos con el modelo, y la app lo dice en pantalla.
- Si un caso queda sin ejemplo (hoy: "ruido"), no se baja ningún umbral. Se pasa un audio de ruido con `--ruido`.
- Los audios no se suben a git (`*.wav`, `*.mp3`): viven solo en el Mac de la demo.

## Antes de presentar

1. `app/revisar.py`: ninguna pieza en `falta`; las de `prueba` o `provisional`, a sabiendas.
2. **Sin wifi:** apagar el wifi, arrancar la app y probar un ejemplo de sonido y una foto.
3. **Celular:** `app/app.py --red-local`, abrir la dirección que imprime y, en la pestaña Foto, "subir" → "Tomar foto".
   Con `http` en red local el navegador no deja usar la cámara en vivo; el botón de subir sí abre la cámara del teléfono.
   Si el wifi del evento aísla los equipos, conectar el Mac a la zona wifi del celular.
4. Si no hay ejemplo de ave amenazada que pase `umbral_alerta`, no se baja el umbral: la alerta se muestra con una foto
   en la pestaña Foto (si el modelo de Camilo es real) o en la diapositiva.
