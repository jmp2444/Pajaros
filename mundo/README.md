# ¿Quién canta? Aves del mundo

Dice qué ave es, por su canto o por una foto, entre las 11.131 especies de la lista [AviList 2025](https://www.avilist.org).
De las 10.976 que viven hoy puede nombrar 10.733 por el canto y 10.658 por una foto. Es la continuación del modelo de 23 aves de Bogotá
que el equipo entrenó en la hackathon.

- **En la página** (`web/publico/mundo/`): los modelos corren en el navegador. El audio, la foto y el lugar no salen del equipo.
- **En el computador** (`abrir_mundo.cmd`): la misma página, con una red de fotos más grande. Pide tarjeta gráfica y 4 GB de memoria libre;
  si no los hay, responde la de la página y lo dice.

## Qué tan bien le va

<!-- resultados -->
**Reconoció 8.661 especies de aves**, el 79 % de las 10.976 que viven hoy: las acertó de primera, al menos una vez, con cantos y fotos recientes de personas que no entrenaron nada de esa especie, y sabiendo dónde y cuándo se tomaron. En 8.501 acertó la mitad de las veces o más. Sin decirle el lugar son 8.149 y 7.724. En la página, que no usa la red grande, son 8.562 y 8.323 con lugar. De 3.049 solo había una o dos pruebas. Otras 2.012 no quedaron en ningún examen: de la mayoría no hay un canto ni una foto reciente de alguien que no haya entrenado.

| Con qué | Especies con prueba | Acertó alguna vez | Acertó la mitad o más | Alguna vez, sin lugar |
|---|---|---|---|---|
| Canto | 2.753 | 2.346 (85 %) | 2.307 (84 %) | 2.278 (83 %) |
| Foto, en la página | 8.837 | 8.445 (96 %) | 8.183 (93 %) | 7.757 (88 %) |
| Foto, en el computador | 8.837 | 8.544 (97 %) | 8.381 (95 %) | 7.992 (90 %) |
| Canto o foto, en la página | 8.964 | 8.562 (96 %) | 8.323 (93 %) | 7.953 (89 %) |
| Canto o foto, en el computador | 8.964 | 8.661 (97 %) | 8.501 (95 %) | 8.149 (91 %) |
| Canto o foto, en la página, aves de Colombia | 1.432 | 1.394 (97 %) | 1.358 (95 %) | 1.340 (94 %) |
| Canto o foto, en el computador, aves de Colombia | 1.432 | 1.407 (98 %) | 1.386 (97 %) | 1.359 (95 %) |

### Qué tan seguido acierta

La respuesta de primera, con el lugar puesto y entre paréntesis el intervalo de 95 %. "Por especie": todas pesan igual, y fallar en una rara cuesta lo mismo que en una común. "Como lo hace la gente": cada especie pesa lo que pesa entre lo que se sube.

| Examen | Muestras | Especies | Por especie | Entre las 5 primeras | Como lo hace la gente | Por especie, sin lugar | Como la gente, sin lugar |
|---|---|---|---|---|---|---|---|
| Canto, parejo | 4.811 | 2.725 | **78,4 %** (76,1 a 80,5) | 90,4 % | 85,1 % (80,9 a 88,8) | 75,4 % | 84,3 % |
| Canto, aves comunes | 1.603 | 430 | **85,6 %** (83,1 a 88,2) | 96,4 % | 86,7 % (84,4 a 89,0) | 85,7 % | 86,0 % |
| Foto en la página | 16.491 | 6.522 | **89,6 %** (88,9 a 90,3) | 96,3 % | 88,0 % (86,1 a 89,8) | 77,4 % | 76,8 % |
| Foto en la página, solo tomadas desde agosto | 6.672 | 4.408 | **88,4 %** (87,3 a 89,4) | 95,9 % | 83,7 % (79,6 a 87,7) | 76,4 % | 70,4 % |
| Foto en la página, especies raras | 4.837 | 2.315 | **83,4 %** (82,2 a 84,7) | 95,0 % | 86,4 % (85,2 a 87,7) | 64,8 % | 72,7 % |
| Foto en el computador | 16.491 | 6.522 | **92,1 %** (91,5 a 92,6) | 97,4 % | 93,0 % (91,5 a 94,4) | 83,6 % | 90,2 % |
| Foto en el computador, solo tomadas desde agosto | 6.672 | 4.408 | **91,5 %** (90,6 a 92,3) | 97,1 % | 89,9 % (86,2 a 93,0) | 83,5 % | 86,7 % |
| Foto en el computador, especies raras | 4.837 | 2.315 | **87,4 %** (86,1 a 88,5) | 97,1 % | 88,7 % (87,5 a 90,0) | 69,3 % | 76,3 % |

En una grabación suelen cantar varias aves y la persona anotó una sola. La página también dice qué oye en cada momento: ahí aparece la anotada en el 92,8 % de las grabaciones de aves comunes, en listas de 1,4 aves en promedio.

### Frente al modelo de la hackathon

Las grabaciones de campo de Bogotá con que se midió el modelo de 23 aves: 388, de 20 especies y 74 personas; una sola hizo 184. Quedaron fuera las 6 que este modelo usó para entrenar o calibrar. Aquí los dos contestan siempre un ave, sin rechazos. Es una referencia y no un examen limpio: casi todas son de antes de abril de 2026, y las redes de partida pudieron oírlas al entrenarse.

| Modelo | Acierta de primera | Entre las 3 primeras | Por especie |
|---|---|---|---|
| El de la hackathon, entre 23 aves | **68,3 %** (61,7 a 73,6) | 84,5 % | 61,5 % |
| Este, entre las mismas 23 | **88,7 %** (86,1 a 93,1) | 97,2 % | 85,0 % |
| Este, entre las 11.131 | **80,4 %** (77,8 a 86,6) | 92,3 % | 74,5 % |
| Este, entre las 11.131, diciendo que es en Bogotá | **86,1 %** (83,6 a 91,1) | 95,4 % | 79,7 % |

### Por región

Aciertos por especie, con el lugar puesto. En las fotos van juntos el examen parejo y el de especies raras.

| Región | Canto | Foto, página | Foto, computador |
|---|---|---|---|
| Colombia | 75,9 % de 54 especies, 65 grabaciones | 88,8 % de 541 especies, 829 fotos | 91,9 % de 541 especies, 829 fotos |
| Suramérica | 78,4 % de 570 especies, 749 grabaciones | 87,9 % de 2.469 especies, 5.443 fotos | 90,7 % de 2.469 especies, 5.443 fotos |
| Norteamérica, Centroamérica y el Caribe | 84,2 % de 544 especies, 954 grabaciones | 88,4 % de 1.524 especies, 3.635 fotos | 91,8 % de 1.524 especies, 3.635 fotos |
| Europa | 83,4 % de 369 especies, 842 grabaciones | 82,6 % de 431 especies, 928 fotos | 89,7 % de 431 especies, 928 fotos |
| África | 70,1 % de 376 especies, 638 grabaciones | 89,3 % de 1.562 especies, 3.548 fotos | 91,9 % de 1.562 especies, 3.548 fotos |
| Asia | 77,4 % de 701 especies, 1.081 grabaciones | 87,4 % de 2.369 especies, 5.207 fotos | 90,3 % de 2.369 especies, 5.207 fotos |
| Oceanía | 74,2 % de 249 especies, 428 grabaciones | 86,7 % de 1.130 especies, 2.547 fotos | 89,3 % de 1.130 especies, 2.547 fotos |

### Cuándo creerle

| Con el lugar puesto | Canto | Foto, página | Foto, computador |
|---|---|---|---|
| De lo que la gente sube, responde "ave" sin dudar en | 89,2 % | 91,1 % | 95,6 % |
| Y entonces acierta | 91,9 % | 94,2 % | 96,9 % |
| Si cada especie pesa igual, responde "ave" en | 82,5 % | 93,3 % | 95,2 % |
| Y entonces acierta | 87,7 % | 94,2 % | 95,3 % |
| Aves de las que dice "no es un ave" | 1,9 % | 1,8 % | 1,8 % |
| Aves de las que dice "no la conozco" | 1,6 % | 1,0 % | 0,1 % |

| Lo que no es un ave, sin decir el lugar | Pruebas | Dijo un ave, segura o quizá | Dijo un ave segura |
|---|---|---|---|
| Cantos de ranas, insectos y mamíferos | 596 | 9,1 % | 4,5 % |
| Ruidos de casa y de calle | 736 | 1,5 % | 0,7 % |
| Fotos de insectos | 121 | 0,0 % | 0,0 % |
| Fotos de ranas | 131 | 0,0 % | 0,0 % |
| Fotos de cosas, gente y animales de casa | 568 | 0,5 % | 0,2 % |
| Fotos de arañas | 120 | 0,0 % | 0,0 % |
| Fotos de caracoles y otros moluscos | 116 | 0,0 % | 0,0 % |
| Fotos de hongos | 101 | 0,0 % | 0,0 % |
| Fotos de mamíferos | 119 | 0,8 % | 0,8 % |
| Fotos de reptiles | 103 | 0,0 % | 0,0 % |
| Fotos de peces | 110 | 0,0 % | 0,0 % |
| Fotos de plantas | 115 | 0,0 % | 0,0 % |

### Cuánto aporta lo nuestro

Las mismas pruebas y el mismo lugar, sin lo que entrenamos. Aquí no se cuentan los rechazos.

**Canto.** BirdNET+ V3.0.1 completo, sin nuestra capa ni Perch. No es la app de BirdNET, que tiene sus propios ajustes.

| Examen | Con lo nuestro | BirdNET+ solo | Diferencia en puntos (95 %) |
|---|---|---|---|
| Canto, parejo, por especie, con lugar | 79,4 % | 71,6 % | entre +6,7 y +9,2 |
| Canto, parejo, por especie, sin lugar | 76,1 % | 69,5 % | entre +5,6 y +7,7 |
| Canto, parejo, como lo hace la gente, con lugar | 86,1 % | 85,5 % | entre −3,6 y +4,2 |
| Canto, parejo, como lo hace la gente, sin lugar | 85,2 % | 84,8 % | entre −3,6 y +4,2 |
| Canto, aves comunes, como lo hace la gente, con lugar | 87,8 % | 86,0 % | entre +0,5 y +3,1 |
| Canto, aves comunes, como lo hace la gente, sin lugar | 86,6 % | 85,7 % | entre −0,5 y +2,4 |

**Foto, en el computador.** BioCLIP 2.5 sin nuestra capa, que escoge la especie cuyo nombre se parece más a la foto, contra esa misma red con nuestra capa y junto al ojo de la página.

| Examen | Con lo nuestro | BioCLIP 2.5 solo | Diferencia en puntos (95 %) |
|---|---|---|---|
| Foto, parejo, por especie, con lugar | 93,1 % | 86,3 % | entre +6,1 y +7,5 |
| Foto, parejo, por especie, sin lugar | 84,4 % | 72,0 % | entre +11,3 y +13,5 |
| Foto, parejo, como lo hace la gente, con lugar | 95,2 % | 94,5 % | entre +0,2 y +1,3 |
| Foto, parejo, como lo hace la gente, sin lugar | 92,1 % | 90,9 % | entre +0,3 y +2,3 |
| Foto, especies raras, por especie, con lugar | 87,9 % | 72,7 % | entre +13,8 y +16,7 |
| Foto, especies raras, por especie, sin lugar | 70,2 % | 45,4 % | entre +23,1 y +26,6 |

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
| Canto | [BirdNET+ V3.0.1](https://birdnet.cornell.edu) y [Perch 2](https://arxiv.org/abs/2508.04665) convierten cada 5 segundos en 2.816 números | Las capas de atención que trae el BirdNET+ completo y no su versión liviana, comprimidas a 25 MB, y una capa que corrige lo que dicen los dos, entrenada con <!--=cantos-->19.728<!--=--> grabaciones hechas desde abril de 2026, que ellos no pudieron oír |
| Foto, página | [Bio-DINO M/14](https://huggingface.co/birder-project/rope_deit3_m14_dino-v2-dist-bio) convierte la foto en 1.024 números | Una capa entrenada con <!--=fotos_mediano-->655.909<!--=--> fotos de <!--=especies_mediano-->10.661<!--=--> especies y con sus nombres, y otra que ubica el ave para recortarla |
| Foto, computador | [BioCLIP 2.5 H/14](https://huggingface.co/imageomics/bioclip-2.5-vith14), que pesa 1,3 GB | Otra capa igual, con <!--=fotos_grande-->85.474<!--=--> fotos. Las dos respuestas se juntan |
| Lugar | El modelo geográfico de BirdNET | Un mapa propio con 30.758.378 observaciones de iNaturalist, para las aves que el otro no conoce |

La respuesta junta todo así (`decidir.py`, la misma cuenta en la página y en el computador):

1. Cada tramo de 5 segundos, o cada foto y su recorte, da un puntaje por especie.
2. Los tramos se juntan dándoles más peso al mejor momento y a los que suenan más fuerte: casi siempre es el ave que la persona quiso grabar.
3. Se suma el lugar: qué tan probable es ver esa ave ahí en esa semana del año. Si no se sabe el lugar, en las fotos cuenta un poco qué tan común es
   cada ave en el mundo, según cuántas veces la han visto en iNaturalist.
4. Si no parece un ave, lo dice. Si es un ave y no está seguro, dice "quizá" o "no la conozco" y muestra las cinco más parecidas.

**Las especies con pocas fotos.** De la mitad de las aves del mundo hay <!--=mediana_mediano-->71<!--=--> fotos o menos para entrenar, y de
<!--=sin_fotos_mediano-->318<!--=--> no hay ninguna. BioCLIP trae además una red que lee nombres (el científico, el orden, la familia y el nombre en
inglés) y los convierte en números comparables con los de una foto, porque aprendió viendo las dos cosas juntas. De ahí sacamos cómo debería verse
cada especie, y sus fotos van corrigiendo esa idea (`nombres_ojo.py` y `entrenar_ojo.py`). En las fotos de ajuste, sin decir el lugar:

- **El ojo grande** acierta 74 % solo con el nombre, 62 % solo con 22.600 fotos y 76 % con las dos cosas. Casi todo lo trae BioCLIP de antes. Con las
  <!--=fotos_grande-->85.474<!--=--> fotos de ahora llega a 81 %.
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
- **Con otras personas.** Quien está en el examen no entrena; en el de fotos raras, no entrena con esa especie. De cada observación cuenta una sola foto. También se buscaron sus otras cuentas (49), los audios subidos dos veces, lo
  grabado el mismo día en el mismo sitio y sus fotos en Commons, donde a veces firman con otro nombre (`limpieza.py`).
- **Una sola vez.** Todo se escogió y se calibró con otras personas ("ajuste"). El examen se contestó al final, con todo congelado, y las
  respuestas quedaron guardadas una por una.
- **En el computador, con las redes sin comprimir.** La página las lleva en 8 bits para que pesen menos, y casi no cambia. En 800 fotos de ajuste con
  lugar dijo la misma ave en 98,8 % y acertó 90,1 % contra 90,5 %; sin lugar, la misma en 97,2 % y 79,8 % contra 80,2 %. En 60 cantos, la misma en todos.
- **Lo que la página rechaza cuenta como error**, aunque la especie fuera la correcta.
- **Los intervalos son de 95 %** y remuestrean personas, no grabaciones.

Los exámenes:

| Examen | Qué tiene | Para qué sirve |
|---|---|---|
| Canto, parejo | De cada especie, hasta 3 grabaciones de Xeno-canto y 3 de iNaturalist | Cuántas especies reconoce |
| Canto, aves comunes | Lo que la gente sube a iNaturalist, con un tope de 80 por especie y 12 por persona. Sus especies son el 74 % de lo que se sube. El 83 % es de Norteamérica, Centroamérica y Europa, y de Colombia no hay nada | Cómo le va con lo que más se oye |
| Foto, parejo | Hasta 3 fotos por especie | Cuántas especies reconoce |
| Foto, raras | Hasta 3 fotos de 2.315 especies que al anterior no le tocaron. Quien tomó la foto pudo entrenar con otras especies, no con esa | Cubrir más especies |

**Lo que estos números no dicen**

- Los audios se evaluaron con su primer minuto, o menos: para no cargar a las fuentes, de los archivos pesados se bajó solo el comienzo. La
  página acepta hasta cinco minutos.
- "Especie correcta" es la que anotó la persona o la comunidad de iNaturalist, y a veces se equivocan.
- En 41 de las 2.660 grabaciones de Xeno-canto del examen que dicen el sitio, la especie anotada no vive ahí, según el modelo de lugar, pero una hermana suya sí. Unas son
  aves perdidas y otras llevan el nombre de antes de que la especie se dividiera. No las cambiamos: si ahí la respuesta es la hermana, cuenta como error.
- Casi todo viene de gente que sabe grabar y fotografiar aves. Con un celular lejos del ave le va peor.
- "Con lugar" usa el punto exacto y la fecha. Si en la página se escoge un país entero, el lugar ayuda menos; eso no lo medimos.
- El modelo de lugar pudo conocer parte de las observaciones del examen. Por eso siempre damos también la cifra sin lugar.
- De las especies que nadie grabó ni fotografió desde marzo de 2026 no hay ninguna cifra. Tampoco hay cifra de foto de unas 70 con tan pocas que se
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

Cada script explica arriba qué necesita y qué deja. Todos se pueden cortar y volver a correr, menos `listar_fotos.py sortear`:
vuelve a repartir las fotos y el examen que ya se contestó deja de servir. El orden:

| Paso | Con | Scripts |
|---|---|---|
| Lista de especies y nombres | `.venv` | `inat_taxones.py`, `lista_maestra.py`, `armar_fichas.py` |
| Qué fotos y qué cantos | `.venv` | `bajar_catalogo.py`, `listar_fotos.py`, `listar_no_aves_foto.py`, `listar_sonido.py`, `listar_escuela.py`, `listar_no_aves.py`, `listar_ruido.py`, `listar_examen.py` |
| Bajarlos | `.venv` | `fotos.py`, `listar_commons.py`, `listar_fotos.py unicas`, `bajar_sonidos.py`, `audios_repetidos.py` |
| Preparar los modelos de partida | `.venv` | `armar_birdnet.py`, `armar_perch.py`, `armar_navegador.py --original`, `exportar_ojo.py`, `exportar_ojo_grande.py`, `nombres_ojo.py --exportar`, `armar_mapa.py`, `entrenar_recorte.py`, `atencion.py --comprimir` |
| Medir qué tan fuerte suena cada tramo | `.venv` | `volumen.py` |
| Oír y mirar todo | `.venv-gpu` | `escuchar.py --modelo birdnet,perch --liviano`, `ver_fotos.py --de-a-varias`, `ver_fotos.py --grande`, `nombres_ojo.py` |
| Sacar de lo que vino de Commons las fotos sin un ave a la vista | `.venv` | `listar_commons.py --revisar` |
| Oír con BirdNET+ completo lo que se usa para comparar, y con sus capas de atención lo que valida y el examen | `.venv` | `escuchar.py --modelo birdnet --cpu`, `atencion.py --oir valida examen` |
| Entrenar | `.venv-dml` | `entrenar_oido.py`, `entrenar_ojo.py --red grande`, `entrenar_ojo.py` |
| Sumarle al oído las capas de atención | `.venv` | `atencion.py --juntar` |
| Calibrar | `.venv` | `medir_sonido.py`, `medir_foto.py`, `medir_foto.py --grande` |
| Armar la página | `.venv` | `armar_navegador.py`, `armar_ojo.py`, `web/construir_mundo.py` |
| El examen, una sola vez | `.venv` | `medir_sonido.py`, `medir_foto.py` y `medir_foto.py --grande`, los tres con `--final`; `medir_bogota.py`, `contar_especies.py` |
| Las cifras en los README y en la página, y los créditos | `.venv` | `escribir_resultados.py`, `creditos.py`, otra vez `web/construir_mundo.py` |
| Juntar lo que iría a Hugging Face, sin subirlo | `.venv` | `armar_publicacion.py` |

Antes de empezar, estos archivos van en `modelos_base/`. Los demás los dejan los scripts:

| Dónde | Qué | De dónde |
|---|---|---|
| `avilist/avilist_2025.rda` | La lista de especies | `data/` del paquete de R [avilistr](https://github.com/dalyanalytics/avilistr) |
| `birdnet/birdnet.onnx` | BirdNET+ V3.0.1 | `full/birdnet-plus-v3.0.1-fp32-b1.onnx` de [tphakala/BirdNET-Plus-V3.0](https://huggingface.co/tphakala/BirdNET-Plus-V3.0) |
| `zenodo/birdnet_fp16_pruned.onnx`, `labels.csv` | El BirdNET+ liviano | `…_Global_12K_FP16_pruned.onnx` y `…_Global_12K_Labels.csv` de [Zenodo 24362980](https://zenodo.org/records/24362980) |
| `zenodo/x_bnl/`, `x_source_checkpoint/`, `x_taxonomy/` | El BirdNET+ completo y sus nombres | `…_10K_BNL.zip`, `…_Source_Checkpoint.zip` y `…_Taxonomy_v0.5-Nov2026.zip`, de ahí mismo, descomprimidos |
| `geo/geomodel.onnx`, `taxonomy.csv`, `labels_upstream.txt` | BirdNET Geomodel 3.0.4 | [tphakala/BirdNET-Geomodel](https://huggingface.co/tphakala/BirdNET-Geomodel) |
| `perch/perch_v2_no_dft.onnx` | Perch 2 | [justinchuby/Perch-onnx](https://huggingface.co/justinchuby/Perch-onnx) |
| `perch/class_names.json` | Sus nombres | `assets/` de [Arm/perch-v2-int8-litert](https://huggingface.co/Arm/perch-v2-int8-litert) |
| `biodino/rope_deit3_m14_dino-v2-dist-bio/` | Bio-DINO M/14 | [birder-project](https://huggingface.co/birder-project/rope_deit3_m14_dino-v2-dist-bio), completo |
| `bioclip25/open_clip_model.safetensors`, `open_clip_config.json` | BioCLIP 2.5 H/14 | [imageomics](https://huggingface.co/imageomics/bioclip-2.5-vith14) |
| `xeno_dwca/archivo.zip` | El catálogo de Xeno-canto | [Naturalis](https://api.biodiversitydata.nl/v2/specimen/dwca/getDataSet/wildlife-sounds-birds) |
| `coco/val2017.zip`, `annotations_trainval2017.zip` | Fotos sin aves | [COCO](https://cocodataset.org/#download) |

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
