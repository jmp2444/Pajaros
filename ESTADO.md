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
- Canto: BirdNET+ V3 y Perch 2 congelados dan un vector por tramo de 5 s; encima va nuestra cabeza
  (`mundo/entrenar_oido.py`). Es la misma en la página y en el computador.
- Foto: Bio-DINO M/14 congelado da un vector; se mira la foto entera y el recorte del ave; encima va nuestra cabeza
  (`mundo/entrenar_ojo.py`).
- Lugar: modelo geográfico de BirdNET más un mapa propio de iNaturalist (`mundo/lugar.py`).
- La respuesta: `mundo/decidir.py` con los números de `mundo/calibracion.json`.
- Página: `web/publico/mundo/`, la arma `web/construir_mundo.py`. Servidor local: `abrir_mundo.cmd`.

## Datos
- 11.131 especies (AviList 2025). Canto: 21.000 grabaciones recientes para entrenar, unas 3.500 para escoger.
- Examen de canto: 4.842 grabaciones de 2.730 especies y 1.630 al azar de lo que la gente sube.
- Foto: 152.832 para entrenar, 550.499 extra, 10.982 de ajuste y 17.051 de examen (6.589 especies).

## Probado y descartado (no repetir)
- Entrenar el oído con grabaciones viejas: los modelos base ya las conocían y empeora.
- Espejo en las fotos, y otros resúmenes del vector (más capas, promedio con peso): no mueven el resultado.
- Once fórmulas para el lugar, incluida qué tan común es cada ave por celda y por mes: ninguna mejora la actual.

## Sigue
1. Terminar de mirar fotos y oír cantos (`runs/cola_*.sh`, registros en `runs/registros/`).
2. Entrenar el ojo, escoger el oído final, calibrar los dos.
3. Decidir si el computador lleva además una red de fotos grande (BioCLIP 2.5): falta la prueba.
4. Integrar las fichas y la página; pruebas de punta a punta; revisión independiente.
5. Examen único, documentos y resumen para David.
