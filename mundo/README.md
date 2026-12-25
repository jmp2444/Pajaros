# ¿Quién canta? Aves del mundo

Dice qué ave es, por su canto o por una foto, entre las 11.131 especies de la lista [AviList 2025](https://www.avilist.org).
Es la continuación del modelo de 23 aves de Bogotá que el equipo entrenó en la hackathon.

- **En la página** (`web/publico/mundo/`): los modelos corren en el navegador. El audio, la foto y el lugar no salen del equipo.
- **En el computador** (`abrir_mundo.cmd`): la misma página, con una red de fotos más grande. Pide tarjeta gráfica y 4 GB de memoria libre;
  si no los hay, responde la de la página y lo dice.

## Qué tan bien le va

<!-- resultados -->
<!-- fin resultados -->

## Cómo se usa

En Windows, doble clic en `abrir_mundo.cmd` (raíz del repo) y se abre <http://127.0.0.1:7890/mundo/>. Hace falta lo que arma la
sección [Rehacerlo todo](#rehacerlo-todo): los modelos no van en git porque pesan demasiado.

Consejos que sí cambian la respuesta: decir dónde y cuándo se oyó, grabar cerca y varios segundos, y en fotos dejar que el ave llene
el cuadro. Si la foto trae guardado dónde y cuándo se tomó, la página lo usa sola y lo dice.

## Cómo funciona

No entrenamos las redes desde cero: eso pide millones de audios y de fotos, y muchas tarjetas gráficas. Partimos de cinco modelos
abiertos, congelados, y encima entrenamos lo nuestro en un portátil.

| Parte | Modelo de partida | Lo que le agregamos |
|---|---|---|
| Canto | [BirdNET+ V3.0.1](https://birdnet.cornell.edu) y [Perch 2](https://arxiv.org/abs/2508.04665) convierten cada 5 segundos en 2.816 números | Las capas de atención que trae el BirdNET+ completo y no su versión liviana, comprimidas a 25 MB, y una capa que corrige lo que dicen los dos, entrenada con <!--=cantos-->CUANTOS<!--=--> grabaciones hechas desde abril de 2026, que ellos no pudieron oír |
| Foto, página | [Bio-DINO M/14](https://huggingface.co/birder-project/rope_deit3_m14_dino-v2-dist-bio) convierte la foto en 1.024 números | Una capa entrenada con <!--=fotos_mediano-->CUANTAS<!--=--> fotos de <!--=especies_mediano-->CUANTAS<!--=--> especies y con sus nombres, y otra que ubica el ave para recortarla |
| Foto, computador | [BioCLIP 2.5 H/14](https://huggingface.co/imageomics/bioclip-2.5-vith14), que pesa 1,3 GB | Otra capa igual, con <!--=fotos_grande-->CUANTAS<!--=--> fotos. Las dos respuestas se juntan |
| Lugar | El modelo geográfico de BirdNET | Un mapa propio con 30.758.378 observaciones de iNaturalist, para las aves que el otro no conoce |

La respuesta junta todo así (`decidir.py`, la misma cuenta en la página y en el computador):

1. Cada tramo de 5 segundos, o cada foto y su recorte, da un puntaje por especie.
2. Los tramos se juntan dándoles más peso al mejor momento y a los que suenan más fuerte: casi siempre es el ave que la persona quiso grabar.
3. Se suma el lugar: qué tan probable es ver esa ave ahí en esa semana del año. Si no se sabe el lugar, en las fotos cuenta un poco qué tan común es
   cada ave en el mundo, según cuántas veces la han visto en iNaturalist.
4. Si no parece un ave, lo dice. Si es un ave y no está seguro, dice "quizá" o "no la conozco" y muestra las cinco más parecidas.

**Las especies con pocas fotos.** De la mitad de las aves del mundo hay <!--=mediana_mediano-->CUANTAS<!--=--> fotos o menos para entrenar, y de
<!--=sin_fotos_mediano-->CUANTAS<!--=--> no hay ninguna. BioCLIP trae además una red que lee nombres (el científico, el orden, la familia y el nombre en
inglés) y los convierte en números comparables con los de una foto, porque aprendió viendo las dos cosas juntas. De ahí sacamos cómo debería verse
cada especie, y sus fotos van corrigiendo esa idea (`nombres_ojo.py` y `entrenar_ojo.py`). En las fotos de ajuste, sin decir el lugar:

- **El ojo grande** acierta 74 % solo con el nombre, 62 % solo con 22.600 fotos y 76 % con las dos cosas. Casi todo lo trae BioCLIP de antes.
- **El de la página** pasa de 67 % a 68 %.

Para las que tienen menos de 12 buscamos dos cosas más, y así 108 especies vivas que no tenían ninguna foto ahora tienen:

- **Wikimedia Commons** (`listar_commons.py`): 1.669 fotos de 779 especies.
- **Las únicas que hay** (`listar_fotos.py unicas`): de 41 especies, todas las fotos libres eran de alguien que el sorteo había dejado en el examen o en el
  ajuste. Antes de contestar el examen de fotos, 15 personas pasaron de ahí a entrenar (están en `datos/pasan_a_entrenar.csv`). Con eso y con lo de otra
  gente que no está en ninguna prueba entraron 1.353 fotos de 524 especies. El examen perdió 247 fotos.

Al entrenar la capa hacemos dos cosas más. Descontamos cuántas fotos tiene cada especie: sin eso, ante la duda gana la más fotografiada. Y una
quinta parte de cada respuesta se reparte según qué tanto se parece esa especie a cada una, ella incluida, para el ojo grande: a las otras les llega
un 7 %. Lo probamos con 5.025 especies, dejándoles a 609 entre 1 y 20 fotos a propósito: esas pasaron de 39,2 % a 54,5 % de aciertos, y las demás,
de 81,0 % a 80,1 %. Casi todo viene del descuento, que él solo ya da 54,4 %; el reparto baja un poco más el error.

## Cómo se midió

- **Con material que los modelos no pudieron ver.** Los cantos del examen se grabaron desde el 1 de abril de 2026 y las fotos se tomaron
  desde el 1 de marzo. [BirdNET+ V3.0.1](https://zenodo.org/records/24362980) se entrenó con grabaciones hasta el 17 de marzo de 2026 (las de
  Macaulay; las de Xeno-canto e iNaturalist, hasta enero), [Perch 2](https://arxiv.org/abs/2508.04665) se publicó en agosto de 2025 y BioCLIP 2.5, el
  10 de febrero de 2026. De Bio-DINO no hay fecha de los datos, solo que se publicó el 31 de julio: por eso las fotos tomadas desde agosto se
  cuentan aparte.
- **Con otras personas.** Quien está en el examen no entrena, y en las fotos cuenta una sola por observación. También se buscaron sus otras cuentas (49), los audios subidos dos veces, lo
  grabado el mismo día en el mismo sitio y sus fotos en Commons, donde a veces firman con otro nombre (`limpieza.py`).
- **Una sola vez.** Todo se escogió y se calibró con otras personas ("ajuste"). El examen se contestó al final, con todo congelado, y las
  respuestas quedaron guardadas una por una.
- **Lo que la página rechaza cuenta como error**, aunque la especie fuera la correcta.
- **Los intervalos son de 95 %** y remuestrean personas, no grabaciones.

Los exámenes:

| Examen | Qué tiene | Para qué sirve |
|---|---|---|
| Canto, parejo | De cada especie, hasta 3 grabaciones de Xeno-canto y 3 de iNaturalist | Cuántas especies reconoce |
| Canto, aves comunes | Lo que la gente sube a iNaturalist, en su proporción, con un tope de 80 por especie y 12 por persona | Cómo le va con lo que más se oye |
| Foto, parejo | Hasta 3 fotos por especie | Cuántas especies reconoce |
| Foto, raras | Hasta 3 fotos de 2.315 especies que al anterior no le tocaron. Quien tomó la foto pudo entrenar con otras especies, no con esa | Cubrir más especies |

**Lo que estos números no dicen**

- Los audios se evaluaron con su primer minuto, o menos: para no cargar a las fuentes, de los archivos pesados se bajó solo el comienzo. La
  página acepta hasta cinco minutos.
- "Especie correcta" es la que anotó la persona o la comunidad de iNaturalist, y a veces se equivocan.
- En 41 de las 2.660 grabaciones de Xeno-canto del examen la especie anotada no vive ahí, según el modelo de lugar, pero una hermana suya sí. Unas son
  aves perdidas y otras llevan el nombre de antes de que la especie se dividiera. No las cambiamos: si ahí la respuesta es la hermana, cuenta como error.
- Casi todo viene de gente que sabe grabar y fotografiar aves. Con un celular lejos del ave le va peor.
- "Con lugar" usa el punto exacto y la fecha. Si en la página se escoge un país entero, el lugar ayuda menos; eso no lo medimos.
- El modelo de lugar pudo conocer parte de las observaciones del examen. Por eso siempre damos también la cifra sin lugar.
- De las especies que nadie grabó ni fotografió desde marzo de 2026 no hay ninguna cifra. Tampoco de unas 70 con tan pocas fotos que se
  dejaron todas para entrenar, ni de las 67 cuyas únicas fotos de examen eran de las 15 personas que pasaron a entrenar.

## Lo que probamos y no sirvió

Se probó con las personas de ajuste. Lo dejamos escrito para que nadie lo repita.

| Idea | Qué pasó |
|---|---|
| Entrenar el oído con miles de grabaciones viejas de Xeno-canto | No ayuda: los modelos de partida ya las habían oído |
| Tramos montados unos sobre otros, cada 2,5 segundos | Entre −0,2 y +0,6 puntos, dentro del ruido, y tarda el doble |
| Otras diez formas de juntar los tramos: el promedio, el máximo, la probabilidad de cada tramo, que pesen más los primeros, y mezclas | La mejor sube 0,3 puntos, dentro del ruido |
| Mirar la foto también en espejo | No mueve el resultado |
| Entrenar el ojo también con los recortes | Baja de 86,0 % a 85,6 % en 800 especies |
| Un adaptador más ancho en el ojo: 8.192 en vez de 4.096 | Acierta 75,9 % contra 75,8 % y pesa el doble. De 1.024 a 4.096 sí se notó: 74,9 % a 75,8 %. Se probaron mientras bajaban más fotos (168.000, 183.000 y 192.000): parte de la diferencia puede ser de ahí |
| Entrenar el ojo tres veces, de maneras distintas, y promediar | El mejor solo acierta 75,9 % y los mejores dos juntos, 76,1 %, con el mismo error: quedó uno |
| Buscar en Observation.org fotos de las 1.607 especies que tienen menos de 12 | De 8,77 millones de observaciones con foto, solo unas 760 son de ellas, y muchas prohíben obras derivadas |
| Otras nueve fórmulas para el lugar, contando qué tan común es cada ave por mes | Ninguna mejora la actual |
| Achicar las capas de atención de BirdNET+ con matrices de rango 256 | Queda peor que sin ellas: le baja un punto justo a la especie correcta. En 4 bits sí conservan lo suyo |
| Guardar también en 4 bits la recta de cada especie | La página pesa 15 MB menos y pierde 0,7 puntos: quedó en 8 bits |
| Mezclar pares de grabaciones al entrenar (*mixup*) | Acierta más en las raras y menos en las comunes; el error total queda igual |
| Descontar en el canto cuántas grabaciones hay de cada especie, como en las fotos | Si todas las especies pesan igual, sube de 0,8 a 1 punto; en lo que la gente sube, baja de 0,2 a 0,6. El error total queda igual |
| WebGPU en los celulares | Pide más memoria de la que hay: se usa la CPU |

## Rehacerlo todo

Tres entornos, porque la tarjeta es AMD: `requisitos/general.txt` (`.venv`), `requisitos/tarjeta.txt` (`.venv-gpu`) y
`requisitos/entrenar.txt` (`.venv-dml`). Cada archivo trae el comando para crearlo. También hace falta `ffmpeg`.

Cada script explica arriba qué necesita y qué deja. Todos se pueden cortar y volver a correr. El orden:

| Paso | Con | Scripts |
|---|---|---|
| Lista de especies y nombres | `.venv` | `inat_taxones.py`, `lista_maestra.py`, `armar_fichas.py` |
| Qué fotos y qué cantos | `.venv` | `bajar_catalogo.py`, `listar_fotos.py`, `listar_no_aves_foto.py`, `listar_sonido.py`, `listar_escuela.py`, `listar_no_aves.py`, `listar_ruido.py`, `listar_examen.py` |
| Bajarlos | `.venv` | `fotos.py`, `listar_commons.py`, `listar_fotos.py unicas`, `bajar_sonidos.py`, `audios_repetidos.py` |
| Preparar los modelos de partida | `.venv` | `armar_perch.py`, `armar_navegador.py --original`, `exportar_ojo.py`, `exportar_ojo_grande.py`, `nombres_ojo.py --exportar`, `armar_mapa.py`, `entrenar_recorte.py`, `atencion.py --comprimir` |
| Medir qué tan fuerte suena cada tramo | `.venv` | `volumen.py` |
| Oír y mirar todo | `.venv-gpu` | `escuchar.py --liviano`, `ver_fotos.py --de-a-varias`, `ver_fotos.py --grande`, `nombres_ojo.py` |
| Sacar de lo que vino de Commons las fotos sin un ave a la vista | `.venv` | `listar_commons.py --revisar` |
| Oír con BirdNET+ completo lo que se usa para comparar, y con sus capas de atención lo que valida y el examen | `.venv` | `escuchar.py --modelo birdnet --cpu`, `atencion.py --oir valida examen` |
| Entrenar | `.venv-dml` | `entrenar_oido.py`, `entrenar_ojo.py --red grande`, `entrenar_ojo.py` |
| Sumarle al oído las capas de atención | `.venv` | `atencion.py --juntar` |
| Calibrar | `.venv` | `medir_sonido.py`, `medir_foto.py`, `medir_foto.py --grande` |
| Armar la página | `.venv` | `armar_navegador.py`, `armar_ojo.py`, `web/construir_mundo.py` |
| El examen, una sola vez | `.venv` | `medir_sonido.py`, `medir_foto.py` y `medir_foto.py --grande`, los tres con `--final`; `medir_bogota.py`, `contar_especies.py` |
| Las cifras en los README y en la página, y los créditos | `.venv` | `escribir_resultados.py`, `creditos.py`, otra vez `web/construir_mundo.py` |
| Juntar lo que iría a Hugging Face, sin subirlo | `.venv` | `armar_publicacion.py` |

Un cuidado: iNaturalist pide no bajar más de 5 GB de audio por hora ni 24 GB por día. El 25 de diciembre de 2026 nos pasamos (25,2 GB) y nos
cerró la descarga; `bajar_sonidos.py` ahora se frena solo antes. Las fotos salen de su cubo público en Amazon y no cuentan ahí.

## Pruebas

```
.venv/Scripts/python -m pytest                  las de la app de Bogotá y las de aquí
cd web/pruebas_mundo && node correr.cjs         la página, en un navegador sin ventana
```

## Licencias

Uso académico y no comercial: muchas de las grabaciones y fotos con que se entrenó tienen licencia CC BY-NC o CC BY-NC-SA. Ninguna de las que
entrenan prohíbe obras derivadas (ND). El autor y la licencia de cada una están en las listas de `datos/`, y las cuentas y los modelos de partida
en [CREDITOS.md](CREDITOS.md).
