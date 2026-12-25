# ¿Quién canta? Mundo: estado del trabajo

Rama `mundo`, solo en la Vivobook. Nada se ha subido. Meta de David (24-dic-2026): reconocer la mayoría
de las aves del mundo. Horario: hasta las 9:00 p. m. del 25-dic, en modo autónomo.

## Reglas
- Sin push, PR, despliegue ni cambios en Hugging Face sin el sí de David.
- El examen (sonido y fotos) se mira UNA vez, con todo congelado. Para escoger se usa "ajuste".
- No inventar cifras: cada una con su prueba y su número de muestras.
- El disco externo queda intacto (la copia está verificada: 9.764 archivos, 22,73 GB).

## Hecho
- Copia del disco verificada, entorno `.venv` (CPU) y `.venv-gpu` (DirectML, Radeon 780M).
- Lista maestra AviList 2025: 11.131 especies, 10.976 vivas, con cruces a cada modelo.
- BirdNET con todas sus clases (16.852) en la GPU: `mundo/armar_birdnet.py`.
- Oído para el navegador: 10.652 aves vivas en 74 MB: `mundo/armar_navegador.py`.

## En curso
- Listado de cantos limpios (grabados desde el 1-abr-2026): `mundo/listar_sonido.py`.
- Catálogo abierto de iNaturalist (35 GB): `mundo/bajar_catalogo.py`, luego `mundo/listar_fotos.py`.
- Página mundial: agente en `web/publico/mundo/`.

## Sigue
1. Sortear la prueba de sonido, bajarla y escucharla con BirdNET (GPU) y Perch (CPU).
2. Medir en ajuste: cada modelo, los dos juntos, con lugar. Calibrar y fijar el umbral de "no la conozco".
3. Fotos: vectores con BioCLIP 2.5 en la GPU, entrenar la cabeza propia, medir en ajuste.
4. Refuerzo con cabezas propias para especies débiles y para Colombia.
5. Servidor local completo y conexión con la página.
6. Examen único, README, créditos y resumen.
