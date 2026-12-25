# ¿Quién canta? Mundo: estado del trabajo

Rama `mundo`, solo en la Vivobook. Nada se ha subido. Meta de David: reconocer la mayoría de las aves del mundo.
Horario: hasta las 9:00 p. m. del 25-dic-2026, en modo autónomo.

## Reglas
- Sin push, PR, despliegue ni cambios en Hugging Face sin el sí de David: el repo es del equipo.
- El examen (canto y foto) se mira UNA vez, con todo congelado. Para escoger se usa "ajuste".
- No inventar cifras: cada una con su prueba y su número de muestras.
- El disco externo queda intacto (la copia está verificada: 9.764 archivos, 22,73 GB).
- Equipo compartido con otra sesión: `source /c/CODEX/_recursos/limitar.sh aves` antes de cada trabajo pesado, 2 GB de
  memoria libres siempre, un solo entrenamiento a la vez y nunca junto con las pruebas.
- iNaturalist: no pasar de 20 GB en 24 horas. El 25-dic a las 2:20 a. m. empezó a rechazar audios (se habían bajado
  25,2 GB). No volver a pedirle audios antes de la noche del 25, y primero con una sola petición de prueba.
- Las carpetas de datos son enormes: nunca `du` ni `grep -r` sobre todo el repo.

## Cómo está armado
La explicación larga está en `mundo/README.md` y la de la página en `web/publico/mundo/LEEME.md`.
- Canto: BirdNET+ V3 y Perch 2 congelados dan un vector por tramo de 5 s; encima va nuestra cabeza
  (`mundo/entrenar_oido.py`). Es la misma en la página y en el computador. Los tramos que suenan más fuerte pesan más.
- Foto: Bio-DINO M/14 congelado da un vector; se mira la foto entera y el recorte del ave; encima va nuestra cabeza
  (`mundo/entrenar_ojo.py`). En el computador se junta con una red grande, BioCLIP 2.5 H/14 (1,3 GB, pide tarjeta).
- Nombres: BioCLIP también lee el nombre científico de las 11.131 especies (`mundo/nombres_ojo.py`). De ahí sale cómo debería verse
  cada una, y sus fotos corrigen esa idea. Es la mejora más grande del 25-dic: el ojo grande pasó de 62 % a 76 % con las mismas fotos.
- Lugar: modelo geográfico de BirdNET más un mapa propio con 30.758.378 observaciones de iNaturalist (`mundo/lugar.py`).
- La respuesta: `mundo/decidir.py` con los números de `mundo/calibracion.json`.
- Página: `web/publico/mundo/`, la arma `web/construir_mundo.py`. Servidor local: `abrir_mundo.cmd`.

## Datos
- 11.131 especies (AviList 2025). Canto: 21.000 grabaciones recientes para entrenar, unas 3.500 para escoger.
- Examen de canto: 4.842 grabaciones de 2.730 especies (parejo; 4.823 sin las repetidas) y 1.630 de lo que la gente sube (comunes; 1.624 sin repetidas). Otras 5.214 de
  iNaturalist quedaron por bajar: están en las listas como `examen_pendiente`.
- Foto: 139.872 para entrenar después de limpiar, 512.890 extra, 10.982 de ajuste. Examen: 17.051 fotos de 6.589 especies y
  4.837 de otras 2.315 ("raras"). Entre los dos, 8.904 especies.

## Probado y descartado (no repetir)
- Entrenar el oído con grabaciones viejas: los modelos base ya las conocían y no ayuda.
- Tramos corridos 2,5 s; otras diez formas de juntar los tramos (promedio, máximo, probabilidad por tramo, peso por posición y
  mezclas): ninguna pasa de +0,5 puntos.
- Comprimir las capas de atención de BirdNET+ con rango 256 (pierden lo que suman) y la recta de cada especie en 4 bits (−0,7 puntos). *Mixup*: el mismo
  error total. Ocho vueltas en vez de cuatro, adaptador de 2.048, acercar a la cabeza original: igual o peor.
- Espejo en las fotos, otros resúmenes del vector (más capas, promedio con peso) y entrenar con los recortes.
- Otras nueve fórmulas para el lugar, incluida qué tan común es cada ave por celda y por mes: ninguna mejora la actual.

## Para que el computador aguante
- La tarjeta (DirectML) no devuelve memoria hasta terminar cada cuenta: los entrenamientos van de a 188 filas (`tarjeta.FILAS`) y
  la medición, en la CPU. Con eso el oído pasó de pedir 4 GB y esperar, a 2,3 GB y 30 segundos por ronda.
- Una cosa pesada por turno: mirar fotos con el ojo grande (3,1 GB) o entrenar (2,3 GB). Las dos a la vez no caben con otra sesión abierta.
- Los tanteos del oído, uno por proceso: `bash runs/tanteos_oido.sh registro "filo=0.7" ...`

## Sigue
1. La tarjeta termina de mirar fotos (`runs/cola_tarjeta.sh`) y de oír el examen (`runs/cola_oido3.sh`); registros en `runs/registros/`.
2. Tanteos y entrenamiento final del oído; cabezas de los dos ojos; calibrar (`medir_sonido.py`, `medir_foto.py`).
3. Armar la página con lo nuevo y pruebas de punta a punta con audios y fotos de verdad.
4. Examen único, `contar_especies.py`, `creditos.py`, cifras en los README y resumen para David.
