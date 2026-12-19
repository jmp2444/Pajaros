# App de la demo "¿Quién canta?": plan de construcción

> **Para agentes:** SKILL REQUERIDA: usar superpowers:subagent-driven-development o superpowers:executing-plans para ejecutar este plan tarea por tarea. Los pasos usan casillas (`- [ ]`).

**Objetivo:** una app Gradio, sin internet, que muestra el modelo de sonido del equipo y el de fotos cuando llegue: las 3 aves, la ficha, la alerta, los resultados y una pestaña de la hackatón. Conectar el trabajo de los demás es soltar un archivo.

**Arquitectura:**
- Módulos pequeños en `app/`, cada uno con una sola tarea:
  - leer piezas: modelos, fichas, fotos, resultados;
  - decidir: "no la conozco" y alerta;
  - pintar: HTML y espectrograma.
- `interfaz.py` solo arma la pantalla y conecta eventos. Toda la lógica vive en funciones puras que se prueban sin abrir Gradio.

**Tecnología:** Python 3.12, Gradio 6.34, PyTorch (modelo de David vía `src/predecir.py`), librosa, matplotlib, Pillow, requests y pytest.

**Diseño:** [`app/DISENO.md`](DISENO.md), aprobado por Juan Manuel el 19/12/2026. Quien ejecute lee los dos documentos.

## Restricciones globales

- Python 3.12. Gradio `6.34.0`, el de `requirements.txt`. En Gradio 6, `theme`, `css`, `js` y `head` van en `launch()`, no en `gr.Blocks()`.
- Sin internet en la demo:
  - `GRADIO_ANALYTICS_ENABLED=False` antes de importar gradio;
  - fuentes del sistema, nunca Google Fonts;
  - ninguna URL externa en la página.
- **Solo se escribe en `app/`.** Nunca se modifican:
  - `src/`, `pesos/`, `runs/`, `data/`, `imagen/`, `resultados/`, `docs/`;
  - `requirements.txt`, `.gitignore`;
  - `app/fichas.json`, que es de Luis Ángel.
- Formato de todo modelo: `predecir(ruta) -> list[tuple[str, float]]`, con nombre científico y probabilidad, de mayor a menor.
- Umbrales provisionales: `umbral_sonido` 0,40; `umbral_foto` 0,40; `umbral_alerta` 0,60. Modelo principal de Resultados: `R1-ajuste-ruido`.
- Regla de "no la conozco": si la primera es `sin_ave` → "No oigo ningún ave". Si no, y la primera probabilidad es `< umbral` → "No la conozco". Si no → el ave. En foto, sin el paso de `sin_ave`.
- La alerta salta solo si el estado es "ave", la primera probabilidad es `≥ umbral_alerta` y `categoria_uicn` es `VU`, `EN` o `CR`.
- Textos exactos (copiar tal cual):
  - Avisos:
    - `MODELO DE PRUEBA`
    - `No la conozco`
    - `No oigo ningún ave`
  - Ayudas:
    - `Acércate, graba 10 s más o sube una foto` (sonido)
    - `Prueba con otra foto más de cerca o graba su canto` (foto)
  - Errores:
    - `No pude leer este archivo. Prueba con un .wav, .mp3 o .m4a.` (sonido)
    - `No pude leer este archivo. Prueba con una foto .jpg o .png.` (foto)
  - Tarjeta vacía:
    - `Sube un audio o elige un ejemplo.`
    - `Sube una foto o tómala con la cámara.`
  - Alerta:
    - `Posible {Nombre común}, especie {categoría} según la UICN`, con `{categoría}` = `vulnerable (VU)`, `en peligro (EN)` o `en peligro crítico (CR)`
    - `Confírmala con una foto antes de reportarla.`
    - `La app no envía nada ni guarda ubicaciones.`
    - `por confirmar`
  - Ejemplos: `Ejemplos escogidos para mostrar cada caso. El acierto real está en Resultados.`
  - Resultados: `pendiente`; `validación, incluye ruido de ciudad`
  - Hackatón: `Pendiente: aquí va cómo se hizo el proyecto.`
  - Pie: `Modelo entrenado hoy por el equipo con pesos propios. Audios de Xeno-canto (CC BY-NC-SA y otras), fotos de iNaturalist con crédito a su autor.`
- Contactos de la alerta (Secretaría Distrital de Ambiente):
  - `318 712 5560` y `318 827 7733` (también WhatsApp), `601 377 8854`;
  - `fauna@ambientebogota.gov.co`;
  - `Línea 123`.
- Porcentajes: entero, espacio y `%` (`82 %`). Por debajo de 0,5 %: `<1 %`. Intervalos: `73–84 %`.
- Los ejemplos de la demo nunca salen de las partes `entrena` ni `examen` de `data/trozos.csv`.
- Git, reglas del equipo:
  - `git add ruta/exacta`, nunca `git add .`;
  - `git pull --rebase` antes de `git push`;
  - **push solo cuando Juan Manuel lo diga.**

## Qué revisar con más cuidado

Cinco casos que la gente va a encontrar y que el diseño no cubre de forma explícita. Cada uno tiene su prueba en la tarea que es dueña del código.

1. **Audio del celular en `.m4a`** (notas de voz del iPhone). La persona espera que funcione. Si `librosa` no lo lee, la app lo convierte a WAV con `ffmpeg` antes de predecir. Tarea 7.
2. **Audio en silencio o de menos de 1 s.** La persona espera una tarjeta normal ("No oigo ningún ave" o "No la conozco"), no un error. Tarea 7.
3. **Grabación de campo larga** (3 minutos o más). La persona espera respuesta en pocos segundos. Se usan los primeros 60 s, como `predecir()`. Tarea 7.
4. **Foto que no es imagen o que Pillow no abre** (HEIC sin convertir, PDF). La persona espera el mensaje de error de foto, no un resultado inventado por el modelo de prueba. Tarea 7.
5. **Celular y Mac usando la app a la vez.** Los dos esperan su respuesta. La cola de Gradio las pone en orden y ninguna se pierde. Tarea 7.

---

## Antes de empezar: mensajes para el equipo

Juan Manuel los envía apenas apruebe el plan, porque la app depende de ellos:

> **Camilo:** para que tu modelo entre a la app, deja `imagen/predecir.py` con `predecir(ruta)` que devuelva `[(nombre_cientifico, prob), ...]` de mayor a menor, con los mismos 23 nombres científicos de PLAN.md. Además:
> - No uses capa `Lambda`: Keras 3 no la carga desde `.keras`. Haz el `preprocess_input` de ResNet50 dentro de `predecir()`.
> - Si guardas solo la capa final, `predecir()` arma ResNet50 con los pesos de ImageNet, y esos pesos tienen que estar bajados en mi Mac antes de la demo.
> - Guarda el orden de las especies junto al modelo.
> - Tus cifras van en `imagen/resultados.json` (te paso el formato) y tus PNG en `imagen/`.

> **Luis Ángel:**
> 1. Pásame el umbral de "no la conozco" cuando lo tengas.
> 2. La app aplica esta regla; mide la misma en `evaluar.py`: salida de `predecir()` tal cual, con las 24 salidas. Si la primera es `sin_ave` → "no oigo ningún ave". Si la primera es `< umbral` → "no la conozco".
> 3. ¿Puedes escribir `resultados/<modelo>.json` con el formato de `app/DISENO.md`? Si no te da tiempo, pásame los números y lo lleno yo.
> 4. Para `app/fichas.json` uso tu formato U1. Si puedes, que la clave sea el nombre científico y que cada dato curioso sea `{"texto": ..., "fuente": url}`.

## Archivos

| Archivo | Responsabilidad |
|---|---|
| `app/requirements.txt` | Lo que la app necesita además de `requirements.txt`: `pytest>=8` |
| `app/config.py` | Rutas del repo y lectura de `app/config.json` con umbrales por defecto |
| `app/config.json` | Umbrales y modelo principal, marcados como provisionales |
| `app/especies.py` | Las 23 aves: nombre común, zona, amenaza provisional, nombres de las desconocidas |
| `app/decision.py` | Regla de "no la conozco" y regla de alerta |
| `app/modelos.py` | Cargar el modelo de sonido real, el de fotos si existe, o el de prueba |
| `app/fichas.py` | Leer `fichas.json` (tolerante) y `fotos/fotos.csv`, y armar la ficha de un ave |
| `app/espectrograma.py` | La imagen del espectrograma que ve el modelo |
| `app/tarjetas.py` | HTML de la tarjeta de resultado, alerta, vacía, error, aviso y pie |
| `app/acciones.py` | Estado de la app y las funciones que llama cada evento |
| `app/estilo.py` | Tema y CSS de guía de campo |
| `app/interfaz.py` | Pantalla de Gradio y conexión de eventos |
| `app/app.py` | Arranque: argumentos y `launch()` |
| `app/resultados.py` | Leer métricas y armar el HTML de Resultados |
| `app/hackaton.py` y `app/hackaton.md` | Pestaña Hackatón y su plantilla |
| `app/bajar_fotos.py` | Bajar una foto CC por ave desde iNaturalist |
| `app/bajar_ejemplos.py` | Bajar candidatos, probarlos y dejar los ejemplos de la demo |
| `app/revisar.py` | Lista de piezas encontradas antes de la demo |
| `app/LEEME.md` | Cómo correr la app, conectar piezas y ensayar |
| `app/tests/` | Pruebas (`conftest.py` agrega `app/` y `src/` al path y fabrica audios e imágenes) |

**Orden y recorte:** las tareas 1 a 8 dejan la demo funcionando (Sonido y Foto). Las 9 a 13 la completan. Si se va tarde, se recorta en este orden: tarea 12 (Hackatón), pulido visual de la 13, tarea 11 (ejemplos: se sube el archivo a mano). Nunca se recortan la 10 (Resultados) ni la revisión sin internet.

---

### Task 1: Entorno, configuración y especies

**Archivos:**
- Crear: `app/requirements.txt`, `app/config.py`, `app/config.json`, `app/especies.py`, `app/tests/conftest.py`
- Pruebas: `app/tests/test_config.py`, `app/tests/test_especies.py`

**Interfaces:**
- Produce `config`:
  - rutas: `RAIZ`, `APP`, `SRC`, `PESOS_SONIDO` (`pesos/modelo.pt`), `IMAGEN`, `RUNS`, `RESULTADOS`, `FOTOS` (`app/fotos`), `EJEMPLOS` (`app/ejemplos`), `FICHAS`, `CONFIG`, `HACKATON_MD`, `HACKATON_DIR`;
  - `POR_DEFECTO = {"umbral_sonido": 0.40, "umbral_foto": 0.40, "umbral_alerta": 0.60, "modelo_principal": "R1-ajuste-ruido"}`;
  - `leer_config(ruta: Path = CONFIG) -> dict`: los valores, más `"provisional": set[str]`;
  - `preparar_rutas() -> None`: agrega `SRC` a `sys.path` una sola vez.
- Produce `especies`:
  - `SIN_AVE = "sin_ave"`;
  - `AVES: list[str]`: 23 nombres, en orden alfabético;
  - `ZONAS: dict[str, list[str]]`: "Calle", "Barrio y cerros", "Sabana", "Con historia", en el orden de `PLAN.md`;
  - `AMENAZA_PROVISIONAL = {"Rallus semiplumbeus": "VU", "Cistothorus apolinari": "EN"}`;
  - `DESCONOCIDAS = {"Momotus aequatorialis": "Barranquero", "Ortalis columbiana": "Guacharaca colombiana", "Ramphastos ambiguus": "Tucán"}`;
  - `nombre_comun(cientifico: str) -> str`;
  - `zona(cientifico: str) -> str | None`.
- Produce `conftest`:
  - `wav(tmp_path) -> Path`: 12 s de un trino sintético a 32 kHz;
  - `jpg(tmp_path) -> Path`: una imagen RGB de 64×64.

- [ ] **Paso 1: Crear el entorno e instalar**

```bash
cd ~/Desktop/Fronted/Pajaros
uv venv --python 3.12 .venv
uv pip install --python .venv -r requirements.txt -r app/requirements.txt
.venv/bin/python -c "import sys; sys.path.insert(0,'src'); from predecir import abrir; r,e,_=abrir(); print(len(e))"
which ffmpeg
```

Esperado: imprime `24`. Anotar si `ffmpeg` existe; la Tarea 7 lo usa.

Si la instalación choca por las versiones de `torch` y `torchaudio`, **no se edita `requirements.txt`**. Se instala localmente un par compatible, se avisa a David y se anota en `app/LEEME.md`.

- [ ] **Paso 2: Escribir las pruebas que fallan**

```python
# test_config.py
def test_por_defecto_si_no_hay_archivo(tmp_path):
    c = leer_config(tmp_path / "no.json")
    assert c["umbral_sonido"] == 0.40 and c["umbral_alerta"] == 0.60
    assert c["provisional"] == {"umbral_sonido", "umbral_foto", "umbral_alerta"}

def test_valor_del_archivo_deja_de_ser_provisional(tmp_path):
    (tmp_path / "c.json").write_text('{"umbral_sonido": 0.55, "provisional": []}')
    c = leer_config(tmp_path / "c.json")
    assert c["umbral_sonido"] == 0.55 and "umbral_sonido" not in c["provisional"]
    assert c["umbral_alerta"] == 0.60 and "umbral_alerta" in c["provisional"]

def test_archivo_roto_da_por_defecto(tmp_path):
    (tmp_path / "c.json").write_text("{")
    assert leer_config(tmp_path / "c.json")["umbral_foto"] == 0.40

# test_especies.py
def test_mismas_23_aves_que_el_modelo():
    r1 = json.loads((RAIZ / "runs/R1-ajuste-ruido/config.json").read_text())
    assert AVES == sorted(AVES) and len(AVES) == 23
    assert set(AVES) == set(r1["especies"]) - {"sin_ave"}
    assert sum(len(v) for v in ZONAS.values()) == 23

def test_nombres():
    assert nombre_comun("Turdus fuscater") == "Mirla patinaranja"
    assert nombre_comun("Rallus semiplumbeus") == "Tingua bogotana"
    assert nombre_comun("sin_ave") == "Ningún ave (ruido de ciudad)"
    assert nombre_comun("Momotus aequatorialis") == "Barranquero"
    assert nombre_comun("Xus yus") == "Xus yus"
    assert zona("Zenaida auriculata") == "Calle"
```

- [ ] **Paso 3: Correr y ver que fallan.** `.venv/bin/python -m pytest app/tests -q` → errores de import.

- [ ] **Paso 4: Implementar `config.py`, `config.json` y `especies.py`**
  - Los nombres comunes son los de la tabla "Las 23 aves" de `PLAN.md`, con la primera letra en mayúscula.
  - En `leer_config`, una clave es provisional si no viene en el archivo, o si viene listada en `"provisional"` del archivo.
  - `config.json` arranca con los valores por defecto y las tres claves de umbral en `"provisional"`.

- [ ] **Paso 5: Correr y ver que pasan.** `.venv/bin/python -m pytest app/tests -q` → todo PASS.

- [ ] **Paso 6: Commit**

```bash
git add app/requirements.txt app/config.py app/config.json app/especies.py app/tests/conftest.py app/tests/test_config.py app/tests/test_especies.py app/DISENO.md app/PLAN_APP.md
git commit -m "app: entorno, configuración y lista de aves"
```

### Task 2: Regla de "no la conozco" y alerta

**Archivos:** Crear `app/decision.py`. Pruebas: `app/tests/test_decision.py`

**Interfaces:**
- Consume: `especies.SIN_AVE`.
- Produce:
  - `Resultado(estado: str, top3: list[tuple[str, float]])`: dataclass congelada. `estado` es `"ave"`, `"no_la_conozco"` o `"sin_ave"`. La propiedad `principal` es `top3[0]`.
  - `decidir(pred, umbral: float, usa_sin_ave: bool = True) -> Resultado`.
  - `Alerta(especie: str, categoria: str, provisional: bool)`: dataclass congelada.
  - `AMENAZADAS = {"VU", "EN", "CR"}`.
  - `alerta_para(r: Resultado, categoria: str | None, provisional: bool, umbral_alerta: float) -> Alerta | None`.

- [ ] **Paso 1: Escribir las pruebas que fallan**

```python
P = [("Turdus fuscater", .82), ("Zonotrichia capensis", .09), ("sin_ave", .05), ("Mimus gilvus", .04)]

def test_ave_sobre_umbral():
    r = decidir(P, 0.40)
    assert r.estado == "ave" and r.top3 == P[:3] and r.principal == ("Turdus fuscater", .82)

def test_umbral_exacto_es_ave():
    assert decidir([("A", .40), ("B", .35), ("C", .25)], 0.40).estado == "ave"

def test_bajo_umbral():
    assert decidir([("A", .39), ("B", .35), ("C", .26)], 0.40).estado == "no_la_conozco"

def test_sin_ave_va_antes_que_el_umbral():
    assert decidir([("sin_ave", .30), ("A", .25), ("B", .25), ("C", .20)], 0.40).estado == "sin_ave"

def test_foto_no_usa_sin_ave():
    assert decidir([("sin_ave", .9), ("A", .1)], 0.40, usa_sin_ave=False).estado == "ave"

def test_prediccion_vacia():
    with pytest.raises(ValueError):
        decidir([], 0.40)

def test_alerta():
    r = decidir([("Rallus semiplumbeus", .70), ("A", .2), ("B", .1)], .40)
    assert alerta_para(r, "VU", False, .60) == Alerta("Rallus semiplumbeus", "VU", False)
    assert alerta_para(r, "LC", False, .60) is None
    assert alerta_para(r, None, False, .60) is None

def test_sin_alerta_bajo_umbral_de_alerta_o_si_no_la_conoce():
    r = decidir([("Rallus semiplumbeus", .55), ("A", .3), ("B", .15)], .40)
    assert alerta_para(r, "VU", True, .60) is None
    r2 = decidir([("Rallus semiplumbeus", .35), ("A", .33), ("B", .32)], .40)
    assert alerta_para(r2, "VU", True, .30) is None
```

- [ ] **Paso 2: Correr y ver que fallan.** `.venv/bin/python -m pytest app/tests/test_decision.py -q` → errores de import.
- [ ] **Paso 3: Implementar `decision.py`.** `decidir` no reordena: confía en el orden de `predecir()`.
- [ ] **Paso 4: Correr y ver que pasan.** Mismo comando → PASS.
- [ ] **Paso 5: Commit.** `git add app/decision.py app/tests/test_decision.py && git commit -m "app: regla de no la conozco y alerta"`

### Task 3: Modelos (sonido real, fotos conectable, modelo de prueba)

**Archivos:** Crear `app/modelos.py`. Pruebas: `app/tests/test_modelos.py`

**Interfaces:**
- Consume: `config.PESOS_SONIDO`, `config.IMAGEN`, `config.preparar_rutas()`, `especies.AVES`, `especies.SIN_AVE`. Usa `predecir(ruta, pesos)` y `abrir(pesos)` de `src/predecir.py`.
- Produce:
  - `Modelo(tipo: str, real: bool, detalle: str, predecir: Callable[[str], list[tuple[str, float]]])`: dataclass.
  - `prediccion_de_prueba(ruta: str, especies: list[str]) -> list[tuple[str, float]]`: siempre la misma salida para el mismo archivo (semilla = sha1 de sus bytes). Suma 1, ordenada.
  - `cargar_sonido(pesos: Path = config.PESOS_SONIDO) -> Modelo`.
  - `cargar_foto(carpeta: Path = config.IMAGEN) -> Modelo`.

- [ ] **Paso 1: Escribir las pruebas que fallan**

```python
def test_prueba_determinista(wav):
    a = prediccion_de_prueba(str(wav), AVES)
    assert a == prediccion_de_prueba(str(wav), AVES)
    assert abs(sum(p for _, p in a) - 1) < 1e-6 and {e for e, _ in a} == set(AVES)
    assert [p for _, p in a] == sorted((p for _, p in a), reverse=True)

def test_sonido_real(wav):
    m = cargar_sonido()
    assert m.real and m.tipo == "sonido" and "efficientnet_b0" in m.detalle.lower()
    pred = m.predecir(str(wav))
    assert len(pred) == 24 and abs(sum(p for _, p in pred) - 1) < 1e-4

def test_sonido_sin_pesos(tmp_path, wav):
    m = cargar_sonido(tmp_path / "no.pt")
    assert not m.real and "MODELO DE PRUEBA" in m.detalle and len(m.predecir(str(wav))) == 24

def test_foto_sin_modelo(tmp_path, jpg):
    m = cargar_foto(tmp_path)
    assert not m.real and len(m.predecir(str(jpg))) == 23

def test_foto_con_predecir_propio(tmp_path):
    (tmp_path / "predecir.py").write_text(
        "def predecir(ruta):\n    return [('Turdus fuscater', .9), ('Mimus gilvus', .1)]\n")
    m = cargar_foto(tmp_path)
    assert m.real and m.predecir("x.jpg")[0][0] == "Turdus fuscater"

def test_foto_que_falla_al_importar(tmp_path):
    (tmp_path / "predecir.py").write_text("import paquete_que_no_existe\n")
    m = cargar_foto(tmp_path)
    assert not m.real and "MODELO DE PRUEBA" in m.detalle
```

- [ ] **Paso 2: Correr y ver que fallan.** `.venv/bin/python -m pytest app/tests/test_modelos.py -q`

- [ ] **Paso 3: Implementar `modelos.py`**
  - **Sonido:**
    - Llama a `abrir(pesos)` al cargar, para que el primer audio no espere.
    - Lee `torch.load(pesos, weights_only=True)["red"]` para el `detalle`, que queda así: `"efficientnet_b0 · 24 salidas · pesos/modelo.pt"`.
    - Si falta el archivo, o cualquier excepción al abrirlo, devuelve el modelo de prueba con 24 salidas (`AVES + [SIN_AVE]`). En ese caso `detalle` empieza por `"MODELO DE PRUEBA: "` y sigue con la causa.
  - **Foto:**
    - Importa `carpeta/predecir.py` con `importlib.util.spec_from_file_location("imagen_predecir", ...)`, con `carpeta` y `RAIZ` en `sys.path`.
    - Cualquier excepción da el modelo de prueba con las 23 aves.

- [ ] **Paso 4: Correr y ver que pasan.** Mismo comando → PASS.
- [ ] **Paso 5: Commit.** `git add app/modelos.py app/tests/test_modelos.py && git commit -m "app: carga de modelos con respaldo de prueba"`

### Task 4: Fichas y fotos

**Archivos:** Crear `app/fichas.py`. Pruebas: `app/tests/test_fichas.py`

**Interfaces:**
- Consume: `especies.nombre_comun`, `especies.AMENAZA_PROVISIONAL`, `config.APP`.
- Produce:
  - `Dato(texto: str, fuentes: tuple[str, ...])`.
  - `Foto(ruta: Path, autor: str, licencia: str, url: str)`.
  - `Ficha(cientifico: str, comun: str, datos: tuple[Dato, ...], uicn: str | None, uicn_provisional: bool, colombia: str, foto: Foto | None)`.
  - `leer_fichas(ruta: Path) -> dict[str, dict]`: nunca lanza. Acepta una lista o un objeto con clave por nombre científico.
  - `leer_fotos(carpeta: Path) -> dict[str, Foto]`: lee `carpeta/fotos.csv` y omite las filas cuyo archivo no existe.
  - `armar_ficha(cientifico: str, fichas: dict[str, dict], fotos: dict[str, Foto]) -> Ficha`.

- [ ] **Paso 1: Escribir las pruebas que fallan**

```python
def test_lista_y_objeto(tmp_path):
    (tmp_path / "a.json").write_text(json.dumps([{"nombre_cientifico": "Turdus fuscater", "nombre_comun": "Mirla"}]))
    (tmp_path / "b.json").write_text(json.dumps({"Turdus fuscater": {"nombre_comun": "Mirla"}}))
    assert leer_fichas(tmp_path / "a.json")["Turdus fuscater"]["nombre_comun"] == "Mirla"
    assert leer_fichas(tmp_path / "b.json")["Turdus fuscater"]["nombre_comun"] == "Mirla"

def test_json_roto_o_ausente(tmp_path):
    (tmp_path / "r.json").write_text("{")
    assert leer_fichas(tmp_path / "r.json") == {} and leer_fichas(tmp_path / "no.json") == {}

def test_datos_y_fuentes():
    f = {"Turdus fuscater": {
        "datos_curiosos": [{"texto": "Canta al amanecer", "fuente": "https://ebird.org/a"}, "Es común"],
        "fuentes": ["https://ebird.org/b"], "por_verificar": ["Dato secreto"]}}
    d = armar_ficha("Turdus fuscater", f, {}).datos
    assert d[0] == Dato("Canta al amanecer", ("https://ebird.org/a",))
    assert d[1] == Dato("Es común", ("https://ebird.org/b",))
    assert all("secreto" not in x.texto for x in d)

def test_dato_suelto_sin_fuentes_no_se_muestra():
    assert armar_ficha("Turdus fuscater", {"Turdus fuscater": {"datos_curiosos": ["x"]}}, {}).datos == ()

def test_amenaza():
    f = armar_ficha("Cistothorus apolinari", {"Cistothorus apolinari": {"categoria_uicn": "en"}}, {})
    assert (f.uicn, f.uicn_provisional) == ("EN", False)
    g = armar_ficha("Rallus semiplumbeus", {}, {})
    assert (g.uicn, g.uicn_provisional, g.colombia) == ("VU", True, "por verificar")
    assert armar_ficha("Turdus fuscater", {}, {}).comun == "Mirla patinaranja"

def test_fotos_csv(tmp_path):
    (tmp_path / "Turdus_fuscater.jpg").write_bytes(b"x")
    (tmp_path / "fotos.csv").write_text("especie,archivo,autor,licencia,url\n"
        "Turdus fuscater,Turdus_fuscater.jpg,Ana,cc-by,https://inat/1\n"
        "Mimus gilvus,Mimus_gilvus.jpg,Bo,cc0,https://inat/2\n")
    fotos = leer_fotos(tmp_path)
    assert list(fotos) == ["Turdus fuscater"] and fotos["Turdus fuscater"].autor == "Ana"
```

- [ ] **Paso 2: Correr y ver que fallan.** `.venv/bin/python -m pytest app/tests/test_fichas.py -q`
- [ ] **Paso 3: Implementar `fichas.py`**
  - Usa las reglas de "El formato de `app/fichas.json`" en `DISENO.md`.
  - La foto del campo `foto` de la ficha se usa solo si es una ruta local que existe, relativa a `app/`. Nunca una URL.
- [ ] **Paso 4: Correr y ver que pasan.**
- [ ] **Paso 5: Commit.** `git add app/fichas.py app/tests/test_fichas.py && git commit -m "app: fichas y fotos tolerantes al formato"`

### Task 5: Espectrograma

**Archivos:** Crear `app/espectrograma.py`. Pruebas: `app/tests/test_espectrograma.py`

**Interfaces:**
- Consume: `cargar`, `cortar` y `Mel` de `src/audio.py`, vía `config.preparar_rutas()`.
- Produce: `espectrograma(ruta: str, maximo: int = 6) -> np.ndarray`, una imagen RGB `uint8` de forma `(alto, ancho, 3)`.

- [ ] **Paso 1: Escribir las pruebas que fallan**

```python
def test_imagen_rgb(wav):
    img = espectrograma(str(wav))
    assert img.dtype == np.uint8 and img.ndim == 3 and img.shape[2] == 3 and img.shape[1] > img.shape[0]

def test_audio_corto_no_falla(tmp_path):
    sf.write(tmp_path / "c.wav", np.zeros(16000, dtype="float32"), 32000)
    assert espectrograma(str(tmp_path / "c.wav")).ndim == 3

def test_archivo_que_no_es_audio(tmp_path):
    (tmp_path / "x.wav").write_text("hola")
    with pytest.raises(Exception):
        espectrograma(str(tmp_path / "x.wav"))
```

- [ ] **Paso 2: Correr y ver que fallan.**
- [ ] **Paso 3: Implementar.** Mismos trozos que `predecir()`: así el espectrograma es lo que de verdad oyó el modelo.

```python
x = torch.from_numpy(cortar(cargar(ruta), maximo))
x = x / x.abs().amax(1, keepdim=True).clamp_min(1e-6) * 0.9
m = Mel()(x)[:, 0]                       # (trozos, 128, 313)
imagen = torch.cat(list(m), dim=1)       # los trozos uno tras otro en el tiempo
```

  - Se dibuja con matplotlib, `cmap="magma"` y `origin="lower"`, sobre fondo `#14110F`.
  - Entre trozos va una línea vertical fina y clara.
  - Rótulos discretos: "agudos" arriba, "graves" abajo, "trozo 1…n" abajo.
  - Tamaño unos 10×2,6 pulgadas a 100 dpi.
  - Se devuelve el arreglo del lienzo y se cierra la figura.

- [ ] **Paso 4: Correr y ver que pasan.**
- [ ] **Paso 5: Commit.** `git add app/espectrograma.py app/tests/test_espectrograma.py && git commit -m "app: espectrograma igual al que ve el modelo"`

### Task 6: Tarjetas HTML

**Archivos:** Crear `app/tarjetas.py`. Pruebas: `app/tests/test_tarjetas.py`

**Interfaces:**
- Consume: `Resultado` y `Alerta` (Tarea 2), `Modelo` (Tarea 3), `Ficha`, `Dato` y `Foto` (Tarea 4), `especies.nombre_comun`.
- Produce:
  - `porcentaje(p: float) -> str`;
  - `tarjeta(r: Resultado, ficha_de: Callable[[str], Ficha], alerta: Alerta | None, modelo: Modelo) -> str`;
  - `tarjeta_vacia(tipo: str) -> str`;
  - `tarjeta_error(mensaje: str) -> str`;
  - `aviso_modelo(modelo: Modelo) -> str`: devuelve `""` si el modelo es real;
  - `pie(modelos: list[Modelo]) -> str`.
- Todas las cadenas que vienen de archivos pasan por `html.escape`.

- [ ] **Paso 1: Escribir las pruebas que fallan.** Usar un `Modelo` real y uno de prueba hechos a mano, y `ficha_de = lambda c: armar_ficha(c, FICHAS, FOTOS)`.

```python
def test_porcentaje():
    assert porcentaje(.823) == "82 %" and porcentaje(.004) == "<1 %" and porcentaje(1.0) == "100 %"

def test_tarjeta_ave():
    h = tarjeta(decidir(P, .4), ficha_de, None, REAL_SONIDO)
    assert "Mirla patinaranja" in h and "<i>Turdus fuscater</i>" in h and "82 %" in h
    assert "MODELO DE PRUEBA" not in h

def test_modelo_de_prueba_se_ve():
    assert "MODELO DE PRUEBA" in tarjeta(decidir(P, .4), ficha_de, None, PRUEBA_SONIDO)

def test_no_la_conozco():
    r = decidir([("Turdus fuscater", .3), ("Mimus gilvus", .3), ("Zenaida auriculata", .2)], .4)
    h = tarjeta(r, ficha_de, None, REAL_SONIDO)
    assert "No la conozco" in h and "Acércate, graba 10 s más o sube una foto" in h and "se parece a" in h
    assert "Prueba con otra foto más de cerca o graba su canto" in tarjeta(r, ficha_de, None, REAL_FOTO)

def test_sin_ave():
    r = decidir([("sin_ave", .8), ("Turdus fuscater", .1), ("Mimus gilvus", .1)], .4)
    assert "No oigo ningún ave" in tarjeta(r, ficha_de, None, REAL_SONIDO)

def test_alerta():
    r = decidir([("Rallus semiplumbeus", .7), ("A", .2), ("B", .1)], .4)
    h = tarjeta(r, ficha_de, Alerta("Rallus semiplumbeus", "VU", True), REAL_SONIDO)
    for texto in ["Posible Tingua bogotana, especie vulnerable (VU) según la UICN", "por confirmar",
                  "Confírmala con una foto antes de reportarla.", "La app no envía nada ni guarda ubicaciones.",
                  "tel:3187125560", "tel:3188277733", "tel:6013778854",
                  "mailto:fauna@ambientebogota.gov.co", "Línea 123"]:
        assert texto in h

def test_escapa_html():
    f = lambda c: Ficha(c, "<script>x</script>", (), None, False, "por verificar", None)
    h = tarjeta(decidir(P, .4), f, None, REAL_SONIDO)
    assert "<script>" not in h and "&lt;script&gt;" in h

def test_dato_enlazado_y_credito_de_foto(tmp_path):
    foto = Foto(tmp_path / "f.jpg", "Ana", "cc-by", "https://inat/1")
    f = lambda c: Ficha(c, "Mirla", (Dato("Canta", ("https://ebird.org/a",)),), None, False, "por verificar", foto)
    h = tarjeta(decidir(P, .4), f, None, REAL_SONIDO)
    assert 'href="https://ebird.org/a"' in h and "Foto: Ana · cc-by" in h

def test_sin_foto_muestra_recuadro():
    assert 'class="sin-foto"' in tarjeta(decidir(P, .4), ficha_de, None, REAL_SONIDO)

def test_vacia_error_y_pie():
    assert "Sube un audio o elige un ejemplo." in tarjeta_vacia("sonido")
    assert "Sube una foto o tómala con la cámara." in tarjeta_vacia("foto")
    assert "No pude leer" in tarjeta_error("No pude leer este archivo.")
    p = pie([REAL_SONIDO, PRUEBA_FOTO])
    assert "Modelo entrenado hoy por el equipo con pesos propios." in p and "MODELO DE PRUEBA" in p
```

- [ ] **Paso 2: Correr y ver que fallan.**
- [ ] **Paso 3: Implementar `tarjetas.py`**
  - Estructura de la tarjeta: alerta (si hay) → aviso de modelo → foto grande + nombre común + nombre científico en cursiva + porcentaje grande → 2.º y 3.º con barra fina → ficha (datos con enlace a la fuente, UICN y Colombia).
  - Clases CSS estables para que la Tarea 8 las estilice: `.tarjeta`, `.alerta`, `.aviso-prueba`, `.principal`, `.porcentaje`, `.otras`, `.barra`, `.ficha`, `.sin-foto`, `.estado`.
  - **La foto** va como `<img src="/gradio_api/file=RUTA_ABSOLUTA">`. La ruta exacta de archivos de Gradio 6.34 se comprueba en la Tarea 8 y se deja en una constante `PREFIJO_ARCHIVOS`.
  - **El tipo de tarjeta** (sonido o foto) se decide con `modelo.tipo`.
- [ ] **Paso 4: Correr y ver que pasan.**
- [ ] **Paso 5: Commit.** `git add app/tarjetas.py app/tests/test_tarjetas.py && git commit -m "app: tarjetas de resultado, alerta y estados"`

### Task 7: Acciones y estado de la app

**Archivos:** Crear `app/acciones.py`. Pruebas: `app/tests/test_acciones.py`

**Interfaces:**
- Consume: las tareas 1 a 6.
- Produce:
  - `Estado()`: atributos `config`, `sonido: Modelo`, `foto: Modelo`, `fichas: dict`, `fotos: dict[str, Foto]`. Métodos: `recargar() -> None`, que vuelve a leer todo, y `ficha(cientifico) -> Ficha`.
  - `analizar_sonido(estado: Estado, ruta: str | None) -> tuple[str, np.ndarray | None]`, que devuelve `(html, espectrograma)`.
  - `analizar_foto(estado: Estado, ruta: str | None) -> str`.
  - `Ejemplo(archivo: Path, especie: str, caso: str, origen: str, autor: str, licencia: str)`.
  - `leer_ejemplos(carpeta: Path = config.EJEMPLOS) -> list[Ejemplo]`: lee `ejemplos.csv` y omite los archivos que faltan.
  - `etiqueta(e: Ejemplo) -> str`: por ejemplo `"Mirla patinaranja · validación"` o `"Barranquero · nunca entrenada"`.

- [ ] **Paso 1: Escribir las pruebas que fallan.** Incluyen los cinco casos de "Qué revisar con más cuidado".

```python
def test_sin_archivo(estado):
    html, img = analizar_sonido(estado, None)
    assert "Sube un audio o elige un ejemplo." in html and img is None

def test_sonido_real(estado, wav):
    html, img = analizar_sonido(estado, str(wav))
    assert "No pude leer" not in html and img.ndim == 3

def test_no_es_audio(estado, tmp_path):
    (tmp_path / "x.wav").write_text("hola")
    html, img = analizar_sonido(estado, str(tmp_path / "x.wav"))
    assert "No pude leer este archivo. Prueba con un .wav, .mp3 o .m4a." in html

def test_mudo_y_corto(estado, tmp_path):                       # revisar 2
    sf.write(tmp_path / "m.wav", np.zeros(16000, dtype="float32"), 32000)
    assert "No pude leer" not in analizar_sonido(estado, str(tmp_path / "m.wav"))[0]

def test_grabacion_larga(estado, tmp_path):                     # revisar 3
    t = np.arange(32000 * 180) / 32000
    sf.write(tmp_path / "l.wav", (0.1 * np.sin(2 * np.pi * 3000 * t)).astype("float32"), 32000)
    inicio = time.time()
    analizar_sonido(estado, str(tmp_path / "l.wav"))
    assert time.time() - inicio < 15

@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="sin ffmpeg")
def test_m4a(estado, wav, tmp_path):                            # revisar 1
    m4a = tmp_path / "nota.m4a"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(wav), str(m4a)], check=True)
    assert "No pude leer" not in analizar_sonido(estado, str(m4a))[0]

def test_foto_no_imagen(estado, tmp_path):                      # revisar 4
    (tmp_path / "x.jpg").write_text("hola")
    assert "No pude leer este archivo. Prueba con una foto .jpg o .png." in analizar_foto(estado, str(tmp_path / "x.jpg"))

def test_dos_a_la_vez(estado, wav):                             # revisar 5
    with ThreadPoolExecutor(2) as ex:
        res = list(ex.map(lambda _: analizar_sonido(estado, str(wav))[0], range(2)))
    assert all("No pude leer" not in h for h in res)

def test_foto_de_prueba_se_avisa(estado, jpg):
    assert "MODELO DE PRUEBA" in analizar_foto(estado, str(jpg))   # aún no hay imagen/predecir.py

def test_ejemplos(tmp_path):
    (tmp_path / "a.wav").write_bytes(b"x")
    (tmp_path / "ejemplos.csv").write_text("archivo,especie,autor,licencia,url,origen,caso\n"
        "a.wav,Turdus fuscater,Ana,cc-by,u,validación,ave\nb.wav,Mimus gilvus,Bo,cc0,u,calle,ave\n")
    ej = leer_ejemplos(tmp_path)
    assert len(ej) == 1 and etiqueta(ej[0]) == "Mirla patinaranja · validación"
```

`estado` es un fixture de `conftest.py` que crea un `Estado()` por sesión.

- [ ] **Paso 2: Correr y ver que fallan.**
- [ ] **Paso 3: Implementar `acciones.py`**
  - **Sonido:**
    - Si la extensión no es `.wav`, `.mp3`, `.flac` ni `.ogg` y existe `ffmpeg`, primero se convierte a un WAV temporal a 32 kHz.
    - Después se calcula `predecir` → `decidir` → `alerta_para` → `tarjeta`.
    - El espectrograma va en su propio `try`. Si falla, la tarjeta sale igual, con `None` en lugar de la imagen.
    - Cualquier otra excepción da `tarjeta_error` con el texto de sonido.
  - **Foto:**
    - Primero se valida con `PIL.Image.open(ruta).verify()`. Si falla, `tarjeta_error` con el texto de foto.
    - Después, la misma cadena que el sonido, con `usa_sin_ave=False` y `umbral_foto`.
  - **Pesos nuevos sin reiniciar:** si `estado.sonido` o `estado.foto` no es real, se vuelve a intentar cargarlo antes de predecir.
- [ ] **Paso 4: Correr y ver que pasan.** `.venv/bin/python -m pytest app/tests -q` → todo PASS.
- [ ] **Paso 5: Commit.** `git add app/acciones.py app/tests/test_acciones.py app/tests/conftest.py && git commit -m "app: acciones de sonido y foto a prueba de errores"`

### Task 8: Interfaz, estilo y arranque (Sonido y Foto)

**Archivos:**
- Crear: `app/estilo.py`, `app/interfaz.py`, `app/app.py`
- Modificar: `app/tarjetas.py` (constante `PREFIJO_ARCHIVOS`)
- Pruebas: `app/tests/test_app.py`

**Interfaces:**
- Consume: `Estado`, `analizar_sonido`, `analizar_foto`, `leer_ejemplos`, `etiqueta` y `tarjetas.pie`.
- Produce `estilo`:
  - colores `PAPEL = "#F6F1E7"`, `TINTA = "#1D1B16"`, `VERDE = "#1F4D3A"`, `TERRACOTA = "#B5523B"`, `NOCHE = "#14110F"`;
  - fuentes `SERIF = ["Iowan Old Style", "Palatino", "Georgia", "serif"]` y `SANS = ["-apple-system", "BlinkMacSystemFont", "Segoe UI", "Helvetica Neue", "Arial", "sans-serif"]`;
  - `tema() -> gr.themes.Base` y `CSS: str`.
- Produce `interfaz`: `construir(estado: Estado) -> gr.Blocks`, con las pestañas "Sonido", "Foto", "Resultados" y "Hackatón". Las dos últimas muestran por ahora `pendiente`.
- Produce `app`:
  - `parsear(argv: list[str] | None) -> argparse.Namespace`, con `--compartir`, `--red-local` y `--puerto` (por defecto 7860);
  - `ip_local() -> str`;
  - `main(argv=None) -> None`.
  - `rutas_permitidas() -> list[str]`: `app/fotos`, `app/hackaton`, `app/ejemplos`, `runs`, `resultados` e `imagen`.

- [ ] **Paso 1: Comprobar la API de Gradio 6.34 instalada** antes de escribir la interfaz.
  - Leer con `.venv/bin/python -c "import gradio as gr, inspect; print(gr.__version__); print(inspect.signature(gr.Blocks.launch))"` y las firmas de `gr.Audio`, `gr.Image`, `gr.Examples` y `gr.Gallery`.
  - Confirmar la ruta con la que Gradio sirve archivos locales (`/gradio_api/file=` u otra) y ponerla en `tarjetas.PREFIJO_ARCHIVOS`.

- [ ] **Paso 2: Escribir las pruebas que fallan**

```python
def test_arranca_y_sirve(estado):
    demo = construir(estado)
    demo.launch(prevent_thread_lock=True, server_port=7899, theme=tema(), css=CSS)
    try:
        r = requests.get("http://127.0.0.1:7899/", timeout=10)
        assert r.status_code == 200
        assert "fonts.googleapis" not in r.text
        tema_css = requests.get("http://127.0.0.1:7899/theme.css", timeout=10).text
        assert "fonts.googleapis" not in tema_css and "fonts.gstatic" not in tema_css
    finally:
        demo.close()

def test_argumentos():
    a = parsear(["--red-local", "--puerto", "8000"])
    assert a.red_local and a.puerto == 8000 and not a.compartir
```

- [ ] **Paso 3: Correr y ver que fallan.**

- [ ] **Paso 4: Implementar `estilo.py`, `interfaz.py` y `app.py`** según "Lo que ve la persona" y "Dirección visual" de `DISENO.md`.
  - **Pestaña Sonido:**
    - A la izquierda: `gr.Audio(sources=["upload", "microphone"], type="filepath")`, la lista de ejemplos y la nota de ejemplos.
    - A la derecha: tarjeta HTML y `gr.Image` del espectrograma, con el rótulo "Lo que oyó el modelo".
    - Un clic en un ejemplo carga el audio en el reproductor y predice. `.change` del audio también predice.
  - **Pestaña Foto:** `gr.Image(sources=["upload", "webcam", "clipboard"], type="filepath")`. `.change` predice.
  - **Pie** con `tarjetas.pie([estado.sonido, estado.foto])`.
  - **`app.py`:**
    - Pone `os.environ["GRADIO_ANALYTICS_ENABLED"] = "False"` antes de importar gradio.
    - Llama a `launch(inbrowser=True, theme=tema(), css=CSS, allowed_paths=rutas_permitidas(), share=args.compartir, server_name="0.0.0.0" if args.red_local else "127.0.0.1", server_port=args.puerto)`.
    - Con `--red-local` imprime `Abre en el celular: http://<ip_local()>:<puerto>`.
  - **Tamaños:** el porcentaje principal mide 48 px o más. Nombres de aves y titulares en `SERIF`. El panel del espectrograma con fondo `NOCHE`.

- [ ] **Paso 5: Correr y ver que pasan.** `.venv/bin/python -m pytest app/tests -q` → PASS.

- [ ] **Paso 6: Probar a mano.**
  - Correr `.venv/bin/python app/app.py`, subir un audio cualquiera y una foto.
  - Esperado:
    - la tarjeta de sonido con el modelo real;
    - el espectrograma;
    - la foto con el aviso `MODELO DE PRUEBA`.

- [ ] **Paso 7: Commit.** `git add app/estilo.py app/interfaz.py app/app.py app/tarjetas.py app/tests/test_app.py && git commit -m "app: interfaz de sonido y foto con estilo de guía de campo"`

**Aquí la demo ya funciona.**

### Task 9: Fotos de las 23 aves

**Archivos:**
- Crear: `app/bajar_fotos.py`
- Generar: `app/fotos/*.jpg` y `app/fotos/fotos.csv`
- Pruebas: `app/tests/test_bajar_fotos.py`

**Interfaces:**
- Consume: `especies.AVES` y `config.FOTOS`. Produce los archivos que lee `fichas.leer_fotos` (Tarea 4).
- Produce:
  - `INAT = "https://api.inaturalist.org/v1"`;
  - `LICENCIAS = {"cc0", "cc-by", "cc-by-sa", "cc-by-nc"}`;
  - `OTROS_NOMBRES = {"Troglodytes aedon": ["Troglodytes musculus"], "Pyrocephalus rubinus": ["Pyrocephalus obscurus"]}`;
  - `licencia_valida(codigo: str | None) -> bool`;
  - `elegir_foto(observaciones: list[dict]) -> dict | None`, que devuelve `{"url", "autor", "licencia", "pagina"}`;
  - `main(argv=None) -> int`, con la opción `--forzar`.

- [ ] **Paso 1: Escribir las pruebas que fallan**

```python
def test_licencias():
    assert licencia_valida("cc-by-nc") and licencia_valida("CC0")
    assert not licencia_valida("cc-by-nd") and not licencia_valida(None)

def test_elegir_foto_salta_licencias_cerradas():
    obs = [{"uri": "https://inat/o/1", "photos": [{"license_code": "cc-by-nd", "url": "https://s/1/square.jpg", "attribution": "(c) A"}]},
           {"uri": "https://inat/o/2", "photos": [{"license_code": "cc-by", "url": "https://s/2/square.jpg", "attribution": "(c) B"}]}]
    f = elegir_foto(obs)
    assert f == {"url": "https://s/2/large.jpg", "autor": "(c) B", "licencia": "cc-by", "pagina": "https://inat/o/2"}
```

- [ ] **Paso 2: Correr y ver que fallan.**
- [ ] **Paso 3: Implementar.**
  - Por cada ave, y si hace falta por sus `OTROS_NOMBRES`, pedir `GET {INAT}/observations` con:
    - `taxon_name=…`, `photos=true`, `quality_grade=research`;
    - `photo_license=cc0,cc-by,cc-by-sa,cc-by-nc`;
    - `order_by=votes`, `per_page=10`.
  - Primero con el `place_id` de Colombia (buscarlo una vez con `/places/autocomplete?q=Colombia`). Si no hay resultados, sin lugar.
  - Detalles técnicos:
    - cabecera `User-Agent: pajaros-hackathon-app/0.1`;
    - 1 s de pausa entre pedidos;
    - reducir con Pillow a 800 px de lado mayor y guardar como `Genero_especie.jpg`;
    - escribir `fotos.csv`.
  - Si ya existe la foto y no se pasa `--forzar`, se salta. Al final imprime las aves que quedaron sin foto.
- [ ] **Paso 4: Correr y ver que pasan las pruebas.**
- [ ] **Paso 5: Bajar las fotos.**
  - Correr `.venv/bin/python app/bajar_fotos.py`.
  - Esperado: 23 fotos o una lista corta de faltantes.
  - Abrir la app y ver la foto y el crédito en la tarjeta.
- [ ] **Paso 6: Commit.** `git add app/bajar_fotos.py app/tests/test_bajar_fotos.py app/fotos && git commit -m "app: una foto con licencia libre por cada ave"`

### Task 10: Pestaña Resultados

**Archivos:**
- Crear: `app/resultados.py`
- Modificar: `app/interfaz.py`
- Pruebas: `app/tests/test_resultados.py`

**Interfaces:**
- Consume: `config.RAIZ` y `config.leer_config()["modelo_principal"]`. Lee:
  - `resultados/*.json`;
  - `imagen/resultados.json`;
  - `runs/*/metricas.csv`;
  - las PNG de `runs/*/`, `resultados/` e `imagen/`.
- Produce:
  - `Prueba(top1, top3, f1_macro, ic95_top1: tuple[float, float] | None, n: int | None)`: cualquier campo puede ser `None`.
  - `ResultadoModelo(modelo: str, tipo: str, descripcion: str, pruebas: dict[str, Prueba], no_la_conozco: dict, figuras: list[Path], origen: str)`. `origen` es `"json"` o `"metricas.csv"`.
  - `cargar_resultados(raiz: Path = config.RAIZ) -> list[ResultadoModelo]`.
  - `figuras(raiz: Path = config.RAIZ) -> list[tuple[str, str]]`, con `(ruta absoluta, pie = nombre del archivo)`.
  - `html_resultados(lista: list[ResultadoModelo], principal: str) -> str`.

- [ ] **Paso 1: Escribir las pruebas que fallan.** Usan un `raiz` temporal con:
  - `resultados/R1-ajuste-ruido.json`: el ejemplo de `DISENO.md`;
  - `runs/R1-ajuste-ruido/metricas.csv`;
  - `runs/R2-desde-cero/metricas.csv`, con `f1` en `.50, .74, .73`;
  - `imagen/resultados.json` con `"tipo": "foto"`.

```python
def test_json_con_nulls(raiz):
    r1 = next(r for r in cargar_resultados(raiz) if r.modelo == "R1-ajuste-ruido")
    assert r1.origen == "json" and r1.pruebas["examen"].top1 is None and r1.pruebas["validacion"].n == 244

def test_run_sin_json_usa_mejor_f1(raiz):
    r2 = next(r for r in cargar_resultados(raiz) if r.modelo == "R2-desde-cero")
    assert r2.origen == "metricas.csv" and r2.pruebas["validacion"].f1_macro == .74

def test_sin_duplicados(raiz):
    assert [r.modelo for r in cargar_resultados(raiz)].count("R1-ajuste-ruido") == 1

def test_html(raiz):
    h = html_resultados(cargar_resultados(raiz), "R1-ajuste-ruido")
    for texto in ["78 %", "73–84 %", "n = 244", "pendiente", "validación, incluye ruido de ciudad", "Modelo de fotos"]:
        assert texto in h

def test_json_roto_se_ignora(raiz):
    (raiz / "resultados/roto.json").write_text("{")
    assert len(cargar_resultados(raiz)) == 3

def test_figuras(raiz):
    (raiz / "runs/R1-ajuste-ruido/curvas.png").write_bytes(b"png")
    assert any("curvas.png" in pie for _, pie in figuras(raiz))

def test_portada_nunca_sale_de_metricas_csv(raiz):
    h = html_resultados(cargar_resultados(raiz), "R2-desde-cero")   # R2 solo tiene metricas.csv
    portada = h.split('class="portada"')[1].split('class="corridas"')[0]
    assert "pendiente" in portada and "74 %" not in portada
```

- [ ] **Paso 2: Correr y ver que fallan.**
- [ ] **Paso 3: Implementar `resultados.py`**
  - Arriba va "Del internet a la calle" (bloque `class="portada"`), con tres barras (validación, examen, calle) del modelo `principal` en la misma escala, cada una con su IC y su `n`.
  - **La portada solo usa resultados con `origen == "json"`.** Si el principal solo tiene `metricas.csv`, las tres barras dicen `pendiente`.
  - La tabla de corridas va en un bloque `class="corridas"`.
  - Debajo: la línea de "no la conozco", la tabla de corridas de sonido y una sección aparte "Modelo de fotos".
- [ ] **Paso 4: Conectar en `interfaz.py`.** La pestaña Resultados lleva el HTML, un `gr.Gallery` de `figuras()` y un botón "Recargar" que vuelve a leer todo.
- [ ] **Paso 5: Correr y ver que pasan.** `.venv/bin/python -m pytest app/tests -q`
- [ ] **Paso 6: Commit.** `git add app/resultados.py app/interfaz.py app/tests/test_resultados.py && git commit -m "app: pestaña de resultados, del internet a la calle"`

### Task 11: Ejemplos de la demo

**Archivos:**
- Crear: `app/bajar_ejemplos.py`
- Generar: `app/ejemplos/ejemplos.csv` y audios locales (git ya los ignora por `*.wav` y `*.mp3`)
- Pruebas: `app/tests/test_bajar_ejemplos.py`

**Interfaces:**
- Consume:
  - `bajar(fila)` de `src/descargar.py`, que necesita `fila["segundos"]` como número y guarda en `data/audio/…`;
  - `data/manifiesto.csv` y `data/trozos.csv`;
  - `data/calle.csv` y `data/hoy.csv`, si existen;
  - `modelos.cargar_sonido`, `decision.decidir`, `decision.alerta_para`, `fichas.armar_ficha` y `config.leer_config`.
- Produce:
  - `Candidato(archivo: Path, especie: str, caso: str, origen: str, autor: str, licencia: str, url: str)`.
  - `candidatos(raiz: Path, por_especie: int = 2, semilla: int = 42) -> list[Candidato]`. Por caso:
    - **ave:** aves de la zona "Calle", parte `valida`, más `calle.csv` y `hoy.csv`;
    - **amenazada:** *Rallus semiplumbeus* y *Cistothorus apolinari*, parte `valida`;
    - **desconocida:** parte `desconocida`.
  - `sirve(c: Candidato, pred, config: dict) -> bool`.
  - `escoger(evaluados: list[tuple[Candidato, list]], config: dict) -> list[Candidato]`: hasta 3 "ave" de especies distintas, 1 "amenazada", 1 "desconocida" y 1 "ruido".
  - `main(argv=None) -> int`, con `--ruido ARCHIVO` y `--por-especie N`.

- [ ] **Paso 1: Escribir las pruebas que fallan**

```python
def test_nunca_entrena_ni_examen():
    grab = {f["grabacion"]: f["parte"] for f in csv.DictReader(open(RAIZ / "data/trozos.csv", encoding="utf-8"))}
    for c in candidatos(RAIZ, por_especie=3):
        assert grab.get(c.archivo.stem, "calle") not in {"entrena", "examen"}

def test_sirve_por_caso():
    cfg = {"umbral_sonido": .4, "umbral_alerta": .6}
    ave = Candidato(Path("a.wav"), "Turdus fuscater", "ave", "validación", "A", "cc-by", "u")
    assert sirve(ave, [("Turdus fuscater", .8), ("B", .1), ("C", .1)], cfg)
    assert not sirve(ave, [("Mimus gilvus", .8), ("B", .1), ("C", .1)], cfg)
    ame = Candidato(Path("b.wav"), "Rallus semiplumbeus", "amenazada", "validación", "A", "cc-by", "u")
    assert sirve(ame, [("Rallus semiplumbeus", .7), ("B", .2), ("C", .1)], cfg)
    assert not sirve(ame, [("Rallus semiplumbeus", .5), ("B", .3), ("C", .2)], cfg)
    des = Candidato(Path("c.wav"), "Momotus aequatorialis", "desconocida", "nunca entrenada", "A", "cc-by", "u")
    assert sirve(des, [("Turdus fuscater", .3), ("B", .3), ("C", .2)], cfg)

def test_escoger_tres_aves_distintas():
    cfg = {"umbral_sonido": .4, "umbral_alerta": .6}
    def ave(nombre, esp):
        return (Candidato(Path(nombre), esp, "ave", "validación", "A", "cc-by", "u"), [(esp, .9), ("B", .05), ("C", .05)])
    evaluados = [ave("1.wav", "Turdus fuscater"), ave("2.wav", "Turdus fuscater"),
                 ave("3.wav", "Zonotrichia capensis"), ave("4.wav", "Colibri coruscans")]
    elegidos = escoger(evaluados, cfg)
    assert len(elegidos) == 3 and len({c.especie for c in elegidos}) == 3
```

- [ ] **Paso 2: Correr y ver que fallan.**
- [ ] **Paso 3: Implementar.**
  - `sirve` aplica la regla de la app:
    - **ave:** estado "ave" y la primera es la especie real;
    - **amenazada:** la primera es la especie real y hay alerta;
    - **desconocida:** "no_la_conozco";
    - **ruido:** "sin_ave".
  - **No se cambian los umbrales para que un caso salga.**
  - `main`:
    1. baja los candidatos con `bajar`;
    2. los evalúa con el modelo real;
    3. copia los elegidos a `app/ejemplos/`;
    4. escribe `ejemplos.csv` (`archivo, especie, autor, licencia, url, origen, caso`);
    5. imprime los casos que quedaron vacíos.
- [ ] **Paso 4: Correr y ver que pasan las pruebas.**
- [ ] **Paso 5: Bajar los ejemplos.**
  - Correr `.venv/bin/python app/bajar_ejemplos.py`.
  - Esperado: hasta 6 ejemplos y la lista de casos vacíos. Si "amenazada" queda vacío, se anota en `app/LEEME.md` como dice `DISENO.md`: la alerta se muestra con foto o en la diapositiva.
- [ ] **Paso 6: Probar en la app.** Cada ejemplo, con un clic, muestra su caso. La nota de ejemplos se ve debajo de la lista.
- [ ] **Paso 7: Commit.** `git add app/bajar_ejemplos.py app/tests/test_bajar_ejemplos.py app/ejemplos/ejemplos.csv && git commit -m "app: ejemplos de la demo probados y con crédito"`

### Task 12: Pestaña Hackatón

**Archivos:**
- Crear: `app/hackaton.py`, `app/hackaton.md` (plantilla) y `app/hackaton/.gitkeep`
- Modificar: `app/interfaz.py`
- Pruebas: `app/tests/test_hackaton.py`

**Interfaces:**
- Consume: `config.HACKATON_MD`, `config.HACKATON_DIR`, `especies.ZONAS`, `especies.nombre_comun`, `fichas.Foto` y `tarjetas.PREFIJO_ARCHIVOS`.
- Produce:
  - `AYUDA = "> Ayuda:"`;
  - `leer_hackaton(ruta: Path = config.HACKATON_MD) -> str`;
  - `cuadricula_aves(fotos: dict[str, Foto]) -> str`.

- [ ] **Paso 1: Escribir las pruebas que fallan**

```python
def test_sin_archivo(tmp_path):
    assert "Pendiente: aquí va cómo se hizo el proyecto." in leer_hackaton(tmp_path / "no.md")

def test_seccion_sin_rellenar(tmp_path):
    (tmp_path / "h.md").write_text("## Los datos\n> Ayuda: cuántos cantos\n")
    t = leer_hackaton(tmp_path / "h.md")
    assert "## Los datos" in t and "Pendiente" in t and "Ayuda" not in t

def test_seccion_rellenada(tmp_path):
    (tmp_path / "h.md").write_text("## Los datos\n> Ayuda: cuántos cantos\n1.752 cantos\n")
    t = leer_hackaton(tmp_path / "h.md")
    assert "1.752 cantos" in t and "Ayuda" not in t and "Pendiente" not in t

def test_imagen_relativa(tmp_path):
    (tmp_path / "h.md").write_text("## A\n![red](hackaton/red.png)\n")
    assert PREFIJO_ARCHIVOS in leer_hackaton(tmp_path / "h.md")

def test_plantilla_tiene_siete_secciones():
    assert sum(1 for l in (APP / "hackaton.md").read_text().splitlines() if l.startswith("## ")) == 7

def test_cuadricula():
    h = cuadricula_aves({})
    assert all(z in h for z in ["Calle", "Barrio y cerros", "Sabana", "Con historia"])
    assert all(nombre_comun(a) in h for a in AVES)
```

- [ ] **Paso 2: Correr y ver que fallan.**
- [ ] **Paso 3: Implementar.**
  - **La plantilla `hackaton.md`** tiene estas 7 secciones `##`, cada una con una línea `> Ayuda:` que dice qué escribir:
    1. El reto y la idea
    2. El equipo
    3. Los datos
    4. El modelo de sonido
    5. El modelo de fotos
    6. Qué hace la app
    7. Trabajo futuro
  - **La pestaña** tiene un `gr.Markdown` con el texto, el HTML de la cuadrícula y un botón "Recargar".
- [ ] **Paso 4: Correr y ver que pasan.**
- [ ] **Paso 5: Commit.** `git add app/hackaton.py app/hackaton.md app/hackaton/.gitkeep app/interfaz.py app/tests/test_hackaton.py && git commit -m "app: pestaña hackatón con plantilla para el equipo"`

### Task 13: Revisión, pulido visual, prueba sin internet y celular

**Archivos:**
- Crear: `app/revisar.py` y `app/LEEME.md`
- Modificar: `app/estilo.py` (y `tarjetas.py` solo para clases CSS)
- Pruebas: `app/tests/test_revisar.py`

**Interfaces:**
- Consume: todo lo anterior.
- Produce:
  - `revisar(raiz: Path = config.RAIZ) -> list[tuple[str, str, str]]`, con `(pieza, estado, detalle)`. `estado` es `"real"`, `"prueba"`, `"listo"`, `"falta"` o `"provisional"`.
  - `main() -> int`: imprime la tabla.

- [ ] **Paso 1: Escribir la prueba que falla**

```python
def test_revisar_repo_actual():
    filas = {p: e for p, e, _ in revisar()}
    assert filas["Modelo de sonido"] == "real"
    assert filas["Modelo de fotos"] in {"real", "prueba"}
    assert set(filas) >= {"Fichas", "Fotos", "Ejemplos", "Resultados", "Umbrales", "Hackatón"}
```

- [ ] **Paso 2: Correr y ver que falla. Implementar `revisar.py`. Correr y ver que pasa.**

- [ ] **Paso 3: Pulido visual.**
  - Usar la skill `impeccable:impeccable` (o `taste-skill:design-taste-frontend`) para criticar las pantallas con la dirección visual de `DISENO.md`. Corregir solo `estilo.py` y las clases CSS.
  - Tomar capturas con la skill `playwright-cli` a 1920×1080 (proyector), 1280×800 y 390×844 (celular), en las 4 pestañas y en los estados ave, no la conozco, sin ave, alerta y error.
  - Esperado:
    - el porcentaje principal mide 48 px o más;
    - nada se corta a 390 px de ancho;
    - el aviso `MODELO DE PRUEBA` se ve sin hacer scroll.

- [ ] **Paso 4: Prueba sin internet.**
  - Con `playwright-cli`, abrir la app y registrar todas las peticiones de red.
  - Esperado: **cero** peticiones a otro host que no sea `127.0.0.1`.
  - Después, Juan Manuel apaga el wifi, arranca `.venv/bin/python app/app.py` y prueba un ejemplo de sonido y una foto.

- [ ] **Paso 5: Prueba con el celular.** Lo hace Juan Manuel en persona:
  1. Correr `.venv/bin/python app/app.py --red-local`.
  2. Abrir en el celular la dirección que imprime.
  3. En la pestaña Foto, tocar subir → "Tomar foto".
  - Esperado: la tarjeta sale sola.
  - Si el wifi del evento aísla los equipos, el Mac se conecta a la zona wifi del celular.

- [ ] **Paso 6: Escribir `app/LEEME.md`**
  - Cómo arrancar la app.
  - Cómo conectar cada pieza: la tabla "Cómo se conecta" de `DISENO.md`.
  - Cómo actualizar umbrales en `config.json`.
  - `revisar.py`.
  - Las pruebas de los pasos 4 y 5.
  - Qué hacer si falta el ejemplo de amenazada.

- [ ] **Paso 7: Correr todo.** `.venv/bin/python -m pytest app/tests -q` → PASS. `.venv/bin/python app/revisar.py` → la tabla con el estado real de cada pieza.

- [ ] **Paso 8: Commit.** `git add app/revisar.py app/LEEME.md app/estilo.py app/tarjetas.py app/tests/test_revisar.py && git commit -m "app: revisión de piezas, pulido visual y guía de uso"`

- [ ] **Paso 9: Subir al repo, solo cuando Juan Manuel lo diga.** `git pull --rebase && git push`
