# Guion de 3 minutos

Los nombres son una propuesta. Antes de empezar: wifi probado, sonido probado, página abierta en la pestaña Sonido y video de respaldo listo.

## 0:00 a 0:25 · La pregunta (David)
*Suena el Canto 1, sin mostrar la respuesta.*

"¿Alguien sabe quién canta? Es una tingua bogotana. Solo vive en Colombia y está amenazada. Muchos hemos pasado al lado de un humedal sin saber que estaba ahí."

## 0:25 a 0:55 · Los datos (Luis Ángel)
"Le enseñamos a un modelo 23 aves de Bogotá con 3.441 cantos. Quien grabó para entrenar no aparece en las pruebas. Además lo llevamos a la calle: 394 audios de 76 personas en Bogotá que el modelo nunca había oído."

## 0:55 a 1:25 · Cómo aprende (Camilo)
*Se ve el espectrograma.*

"El canto se vuelve una imagen. La red adivina, mide su error y corrige sus pesos: eso es backprop. Con fotos hicimos lo mismo, y dañamos la mitad a propósito para que aguante las de celular."

## 1:25 a 2:10 · La demo (Juan Manuel)
1. Canto 1: revela la tingua y la alerta de especie amenazada.
2. Canto 2: que el público adivine. Es un toche.
3. Una foto: responde en segundos.

"Todo corre en el navegador. Ni el audio ni la foto salen del celular."

## 2:10 a 2:45 · El hallazgo (David)
*Pestaña Resultados.*

"Entrenar con ruido nos subió de 67 a 76 % en el examen. Con más cantos llegamos a 79. Y cuando el ruido tapa el canto, el que entrenó con ruido acierta el 71 % y el otro el 34 %.

En la calle bajamos a 65 %. BirdNET, de Cornell, logra 84 con muchísimos más datos. Nosotros llegamos hasta aquí en un día y con un portátil."

## 2:45 a 3:00 · El cierre (David)
*Diapositiva con el código QR.*

"Está en línea ahora mismo. Escanéenlo, salgan al parque y pregunten: ¿quién canta?"

---

# Preguntas difíciles

**¿Por qué no usar BirdNET?**
En la calle es mejor: 84 % contra 65 %. Queríamos entrenar el nuestro y entender qué lo hace aguantar el ruido.

**¿Partieron de un modelo ya entrenado?**
Sí, de una red que aprendió con fotos de ImageNet. Ajustamos todos sus pesos con cantos. Desde cero, con la primera tanda de audios, el examen dio 65,5 %; con ese punto de partida, 75,7 %.

**¿Cómo saben que no memorizó?**
Repartimos por autor. El examen se miró una sola vez, con el modelo ya escogido.

**¿Por qué baja tanto en la calle?**
Creemos que es por los celulares, el ruido y las aves que cantan al tiempo. Además, una persona grabó casi la mitad de los audios. Por eso calculamos el margen por autor: entre 58,5 y 69,7 %.

**¿Qué pasa si canta un ave que no conoce?**
A veces dice «no la conozco», pero todavía falla. En la calle rechazó el 61,5 % de las aves nuevas.

**¿El de fotos miró el examen dos veces?**
La primera versión dio 60 % y después entrenamos la red completa, que dio 70 %. La escogimos solo con validación, pero ya habíamos visto ese primer número. Está en el README.

**¿Usaron inteligencia artificial para programar?**
Sí, Claude Code como apoyo. Los modelos los entrenamos nosotros, con nuestros datos y nuestro ciclo de entrenamiento.
