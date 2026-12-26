# ¿Quién canta? Mundo: estado del trabajo

Rama `mundo`. El 26-dic-2026, con el sí de David, se subió al repo del equipo ([PR #3](https://github.com/jmp2444/Pajaros/pull/3), sin fusionar) y se publicó la
página. Es la principal: <https://quiencanta.davidbajonero.com>. La de la hackatón, con las 23 aves de Bogotá, está en <https://quiencanta.davidbajonero.com/hackathon/>. Los modelos y los datos siguen solo en la Vivobook (`C:\CODEX\Pajaros`). El objetivo, de David: reconocer la mayoría de las aves del mundo.
Está hecho lo que se podía hacer aquí: reconoció de primera, al menos una vez, 8.562 especies en la página y 8.661 en el computador, de 10.976 vivas,
sabiendo dónde y cuándo se tomó cada canto o foto. Sin el lugar son 7.953 y 8.149.
Las cifras, el método y los límites están en [`mundo/README.md`](mundo/README.md).

**Para probarla:** doble clic en `abrir_mundo.cmd`, en esta carpeta. Se abre en el navegador y responde con las redes grandes de este computador.

## Lo que falta que decida David

El repo es del equipo: nada de esto se hace sin su sí, uno por uno.

| Qué | Cómo | Qué cambia | Cómo se devuelve |
|---|---|---|---|
| Fusionar el PR #3 | botón Merge, cuando el equipo lo revise | `main` queda con la carpeta `mundo/` y la página nueva. Cinco autores firman con su correo en Xeno-canto o iNaturalist, y así salen en las listas de `mundo/datos/` | el botón Revert del PR |
| Compartir los modelos | `mundo/armar_publicacion.py` los junta en `huggingface/mundo/`; después, `hf upload` a un repositorio nuevo | Pesos públicos con licencia CC BY-NC-SA 4.0. Va después del código: la ficha manda a leer `mundo/README.md` | borrar ese repositorio |

**Respaldo del 26-dic:** `_respaldo-aves-2026-12-25`, en la carpeta `Proyectos` del disco externo (12 GB, 15.822 archivos comprobados por huella). Trae el git completo,
los modelos, la página, las listas y los cálculos; su `LEEME.md` dice cómo abrirlo. No trae las redes base, los audios ni las fotos.

**Lo publicado el 26-dic:** versión `63bcbb86` de Cloudflare, con el diseño nuevo y la del mundo como principal. Los 142 archivos en vivo son iguales a los de aquí, y en
Chrome, en tamaño de celular, respondieron bien las dos páginas. David la probó en su celular con muchas aves (la versión anterior, con el mismo motor) y acertó en todas.
Para volver, desde `web/`: `npx wrangler rollback` y la versión. `00493a83-0aaf-46d4-ac24-7d9a6444ec02` es la del mundo con el diseño anterior y la de Bogotá de principal;
`446aa7e4-c9d3-40f9-8015-14b682904797`, la del 19-dic, solo con la de Bogotá.

**La página se publica solo desde este computador.** Las dos van en la misma carpeta y Cloudflare deja de servir lo que falte ahí: publicar sin los
modelos de Bogotá daña la que está en vivo. No van en git y aquí faltaban; el 25-dic se bajaron del sitio, son idénticos a los de `huggingface/`, y los
otros 38 archivos son iguales a los publicados. Lo cuidan `test_pagina.py` y `node correr.cjs bogota`.

## Reglas
- Sin push, PR, despliegue ni cambios en Hugging Face sin el sí de David.
- El examen (canto y foto) se contestó **una vez**, con todo congelado. No se repite ni se escoge nada con él. Para escoger se usa "ajuste". Los
  `medir_*.py --final` ya no contestan: vuelven a contar desde las respuestas guardadas (`calculos/examen_*.npz`), y se niegan si cambió algo del modelo.
- No inventar cifras: cada una con su prueba y su número de muestras. Las de los README las escribe `mundo/escribir_resultados.py`.
- El disco externo queda intacto (la copia está verificada: 9.764 archivos, 22,73 GB).
- iNaturalist: no pasar de 5 GB por hora ni 20 GB en 24 horas. El 25-dic a las 2:20 a. m. nos cerró los audios porque se habían bajado 25,2 GB. Antes de
  volver a pedir, una sola petición de prueba.
- Equipo compartido con otra sesión: `source /c/CODEX/_recursos/limitar.sh aves` antes de cada trabajo pesado y un solo entrenamiento a la vez.
- Las carpetas de datos son enormes: nunca `du` ni `grep -r` sobre todo el repo.

## Cómo está armado
La explicación larga está en `mundo/README.md` y la de la página en `web/publico/mundo/LEEME.md`.
- **Canto:** BirdNET+ V3 y Perch 2 congelados dan un vector por tramo de 5 s; encima va nuestra capa (`mundo/entrenar_oido.py`) y las de atención de
  BirdNET+ comprimidas (`mundo/atencion.py`). Es el mismo en la página y en el computador.
- **Foto:** Bio-DINO M/14 congelado da un vector; se mira la foto entera y el recorte del ave; encima va nuestra capa (`mundo/entrenar_ojo.py`). En el
  computador se junta con una red grande, BioCLIP 2.5 H/14 (1,3 GB, pide tarjeta). La página achica la foto con la misma cuenta de Pillow (`achicar`, en
  `cuenta.js`): cada navegador lo hacía a su manera y cambiaba respuestas.
- **Lugar:** modelo geográfico de BirdNET más un mapa propio con 30.758.378 observaciones de iNaturalist (`mundo/lugar.py`). La página lo toma de la foto
  si ella lo trae guardado.
- **La respuesta:** `mundo/decidir.py` con los números de `mundo/calibracion.json`, y la misma cuenta en `web/publico/mundo/cuenta.js`.
- **Página:** `web/publico/mundo/`, la arma `web/construir_mundo.py`. Servidor local: `abrir_mundo.cmd`.

## Datos
- 11.131 especies (AviList 2025). Canto: 19.728 grabaciones recientes para entrenar y 3.559 para escoger.
- Foto: 655.909 para entrenar, de 10.661 especies (la lista principal, la extra, las únicas que hay de algunas especies y las de Wikimedia Commons); unas
  10.000 para escoger.
- Exámenes: canto, 4.842 grabaciones de 2.730 especies (parejo) y 1.630 de lo que la gente sube (comunes); foto, 16.804 de 6.522 especies y 4.837 de otras
  2.315 ("raras"). Otras 5.214 grabaciones de iNaturalist quedaron por bajar: están en las listas como `examen_pendiente`.
- Antes del examen de fotos, 15 personas pasaron de las pruebas a entrenar porque tenían las únicas fotos libres de 41 especies: `datos/pasan_a_entrenar.csv`.
  Si alguien vuelve a sortear las listas (`listar_fotos.py sortear`), ese examen ya no sirve: hay que armar otro con fotos más nuevas.
- Los modelos, las fotos y los audios no van en git. Todo se vuelve a armar con la tabla "Rehacerlo todo" de `mundo/README.md`.

## Probado y descartado
Está en la tabla "Lo que probamos y no sirvió" de `mundo/README.md`. Léela antes de probar algo nuevo.

## Para que el computador aguante
- La tarjeta (DirectML) no devuelve memoria hasta terminar cada cuenta: los entrenamientos van de a 188 filas (`tarjeta.FILAS`) y la medición, en la CPU.
- Una cosa pesada por turno: mirar fotos con el ojo grande (3,6 GB) o entrenar (2,3 GB). Las dos a la vez no caben.
- La capa del ojo grande se entrena en la CPU en 15 minutos (`--cpu`), mientras la tarjeta hace otra cosa.

## Con qué seguir
1. Bajar los 5.214 cantos pendientes del examen y contestarlos una sola vez, sin mover nada: harían más finas las cifras por especie.
2. Probar la página en más celulares, sobre todo en los de poca memoria, con aves lejos y ruido.
3. Las 122 especies vivas que no conoce ni por canto ni por foto: no hay ninguna foto ni canto libres. Muchas llevan décadas sin verse. Habría que pedirle
   permiso a quien los tenga.
4. El ojo grande entrenó con 85.474 fotos y ya miró 90.000 de las 152.832 de la lista principal: `ver_fotos.py --grande --parte entrena` sigue donde iba
   (unas 2 horas por cada 60.000). Si se vuelve a
   entrenar cualquier capa, las cifras del README dejan de valer para ella: hace falta un examen nuevo, con fotos posteriores al 25 de diciembre de 2026.
