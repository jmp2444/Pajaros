# ¿Quién canta? Mundo: estado del trabajo

Rama `mundo`, solo en la Vivobook. Nada se ha subido. Meta de David (24-dic-2026): reconocer la mayoría
de las aves del mundo. Horario: hasta las 9:00 p. m. del 25-dic, en modo autónomo. El cupo semanal está
recién reiniciado: David pidió usar los tokens que hagan falta.

## Reglas
- Sin push, PR, despliegue ni cambios en Hugging Face sin el sí de David.
- El examen (sonido y fotos) se mira UNA vez, con todo congelado. Para escoger se usa "ajuste".
- No inventar cifras: cada una con su prueba y su número de muestras.
- El disco externo queda intacto (la copia está verificada: 9.764 archivos, 22,73 GB).
- CPU: `source /c/CODEX/_recursos/limitar.sh aves` antes de cada trabajo pesado (hilos 6 a 13, acuerdo con la
  sesión de señas). La GPU es toda de este proyecto. Más de 1,5 GB de RAM libres siempre.

## Cómo va cada parte (ver `runs/registros/*.log`)
- Lista maestra: AviList 2025, 11.131 especies, 10.976 vivas, con cruces a cada modelo. LISTO.
- Sonido, modelos base: BirdNET completo y Perch 2; juntos conocen 10.719 vivas (97,7 %). De las otras 257
  casi no hay grabaciones públicas (solo 6 tienen).
- Sonido, prueba limpia: 8.290 cantos de ajuste y 7.993 de examen, grabados desde el 1-abr-2026.
- Sonido, cabeza propia (`mundo/entrenar_oido.py`): en un tanteo con 1.303 grabaciones, por especie pasó de
  72,6 % a 76,9 % con lugar. Falta entrenarla con la escuela completa (45.878 grabaciones, 8.857 especies).
- Lugar: modelo geográfico de BirdNET más un mapa propio (36,3 M de observaciones). LISTO.
- Foto: 152.832 fotos para entrenar (10.555 especies), 550.499 extra, 10.982 de ajuste, 17.051 de examen.
- Página mundial: agente en `web/publico/mundo/`. Fichas de especies: agente en `mundo/fichas.py`.
- Motor completo: `mundo/motor.py` y `mundo/servidor.py`, falta calibrar y probar.

## Sigue
1. Terminar de oír ajuste y la escuela (BirdNET y Perch en la GPU).
2. Entrenar `entrenar_oido.py navegador` y `completo`; decidir si Perch (25 MB) también va en el navegador.
3. Vectores de fotos: mediano para todo, grande por rondas. Entrenar `entrenar_ojo.py`.
4. Calibrar (seguridad, "quizá", "no la conozco", "no es un ave") con ajuste y `prueba_no_aves.csv`.
5. Integrar en la página y el servidor. Pruebas de punta a punta. Revisión independiente.
6. Examen único, README, créditos, ficha del modelo y resumen para David.
