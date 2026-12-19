## El reto y la idea
Colombia es el país con más especies de aves del mundo, y muchas se oyen antes de verse. **¿Quién canta?** oye un canto y dice cuál de 23 aves de Bogotá es. También las reconoce por foto.

Participamos en el reto **AI for Science**. Nuestra pregunta fue: ¿cuánto aguanta un modelo cuando sale del laboratorio y llega a la calle?

## El equipo
![El equipo en la hackatón](hackaton/equipo.jpg)

- **David Bajonero:** modelo de sonido, entrenamientos y página web.
- **Luis Ángel:** prueba de la calle, comparación con BirdNET y fichas de cada ave con sus fuentes.
- **Juan Manuel Triviño:** app de la demo y diseño visual.
- **Camilo Márquez:** modelo de fotos. Propuso unir sonido e imagen, armó la lista de fotos y la idea de entrenar con fotos dañadas.

## Los datos
- **Para aprender:** 3.441 cantos de Xeno-canto, de 23 aves. Cada uno se cortó en trozos de 5 segundos.
- **Para la calle:** 394 audios grabados en Bogotá por 76 personas y publicados en iNaturalist. Nunca se usaron para entrenar.
- **Para las fotos:** 2.968 imágenes de iNaturalist con licencia libre.

Repartimos por autor: quien grabó o fotografió para entrenar no aparece en las pruebas. Así el modelo no acierta por reconocer un micrófono o un lugar.

## El modelo de sonido
El canto se convierte en una imagen del sonido. Una red EfficientNet-B0, que partió de pesos de ImageNet, se ajustó completa con nuestros cantos y con un ciclo de entrenamiento propio.

- **Examen, mirado una sola vez:** acierta a la primera el **78,6 %** de 267 grabaciones.
- **La calle:** **65,0 %** de 394. BirdNET, de la Universidad de Cornell, logra 83,8 % en los mismos audios y aprendió con muchísimos más datos.

**El hallazgo:** entrenamos dos modelos con los mismos cantos, uno con ruido de fondo y otro sin él. Sin ruido añadido, en validación quedan cerca: 78 % y 75 %. Con el ruido más fuerte que el canto, uno acierta el 71 % y el otro el 34 %. En el examen también ganó el que oyó ruido: 75,7 % contra 67,4 %.

![Acierto de cada modelo a medida que sube el ruido](hackaton/ruido.png)

## El modelo de fotos
Otra EfficientNet-B0, ajustada con 1.783 fotos. La mitad se daña a propósito con baja resolución, compresión y cambios de luz, para que aguante fotos de celular.

Acierta a la primera el **70,3 %** de 468 fotos de examen. La primera versión solo entrenaba la última capa y logró 60,0 %. Después de ver ese número entrenamos la red completa.

## Qué hace la app
- Muestra las tres aves más probables, su foto y datos curiosos con fuente.
- Si no está segura, responde «no la conozco». Todavía falla: en la calle rechazó el 61,5 % de las aves que nunca había oído.
- Avisa si el ave está amenazada. No envía nada ni muestra ubicaciones.
- En la página, los modelos corren en tu navegador: tu audio y tu foto no salen de tu dispositivo.

## Trabajo futuro
- Reconocer más aves. Ya probamos un modelo de 50 y acierta a la primera el 76,2 % de 593 grabaciones de validación. Todavía no tiene examen.
- Mejorar el «no la conozco».
- Distinguir varias aves que cantan al mismo tiempo.
- Analizar grabaciones largas de parques y humedales.
- Llevar las observaciones confirmadas a eBird, siempre con la aprobación de la persona.
