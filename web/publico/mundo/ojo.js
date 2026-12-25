// El ojo: de una foto a los logits de cada especie. La misma cuenta de mirar(), en mundo/ojo.py, y puntaje_foto(), en decidir.py:
//   1. mira el cuadrado del centro. De ahí salen los logits y un mapa de dónde hay un ave
//   2. si el ave sale pequeña, o si la persona movió el cuadro, mira también ese recorte
//   3. junta las dos vistas. La del recorte pesa `peso_recorte`
// ojo.json trae: partes, bytes, entrada, lado, media, desv, rejilla, peso_recorte y especies. Entrada [1, 3, lado, lado] en RGB.
// Salidas: `logits`, una por especie y al final qué tanto parece un ave, y `mapa` [1, rejilla, rejilla].
import { el, traer } from "./datos.js";
import { achicar, cajaDelAve, mezclar } from "./cuenta.js";
import { pedir } from "./motor.js";
import { asegurar } from "./descarga.js";

export const hayOjo = traer("ojo.json", null).then(d => (d?.partes ? d : null));

const lienzo = lado => el("canvas", { width: lado, height: lado });
function copiar(de, x, y, ancho, a) {
  const c = lienzo(a), d = c.getContext("2d", { willReadFrequently: a < 600 });
  d.imageSmoothingEnabled = true;
  d.imageSmoothingQuality = "high";
  d.drawImage(de, x, y, ancho, ancho, 0, 0, a, a);
  return c;
}
// El recorte { x, y, ancho } de la imagen, llevado a `lado` píxeles. Si es mucho más grande, baja por mitades:
// de un solo salto el navegador se salta píxeles y la foto queda con dientes.
export function recortar(im, { x, y, ancho }, lado) {
  let de = im, w = ancho;
  while (w > lado * 2) {
    const a = Math.max(lado, Math.round(w / 2));
    de = copiar(de, x, y, w, a);
    x = y = 0; w = a;
  }
  return copiar(de, x, y, w, lado);
}
// La entrada del modelo: el recorte { x, y, ancho } de `im`, que es un canvas, achicado como en Python
export function entrada(im, corte, modelo) {
  const c = im.getContext("2d");
  return tensor(achicar(im, corte, modelo.lado, (x, y, w, h) => c.getImageData(x, y, w, h).data), modelo);
}
function tensor(d, { lado, media, desv }) {
  const L = lado * lado, x = new Float32Array(3 * L);
  for (let i = 0; i < L; i++) for (let k = 0; k < 3; k++) x[k * L + i] = (d[i * 3 + k] / 255 - media[k]) / desv[k];
  return x;
}

// El cuadrado del centro, en píxeles de la foto
export function delCentro(im) {
  const ancho = Math.min(im.width, im.height);
  return { x: (im.width - ancho) / 2, y: (im.height - ancho) / 2, ancho };
}
async function ver(im, corte) {
  const modelo = (await asegurar("ojo")).info, x = entrada(im, corte, modelo);
  return { modelo, ...await pedir("foto", { x, lado: modelo.lado }, [x.buffer]) };
}
// El centro se mira una sola vez por foto: sirve para ubicar el ave y para responder
const vistos = new WeakMap();
function verCentro(im) {
  if (!vistos.has(im)) {
    const p = ver(im, delCentro(im));
    vistos.set(im, p);
    p.catch(() => vistos.delete(im));
  }
  return vistos.get(im);
}

// Dónde está el ave, como { x, y, ancho }. null si no la ve o si ya llena el cuadro.
export const ubicar = async im => cajaDelAve((await verCentro(im)).mapa, im.width, im.height);

// Devuelve { logits, modelo }. La primera vez baja el modelo.
export async function mirar(im, corte) {
  const { modelo, logits } = await verCentro(im), c = delCentro(im);
  if (["x", "y", "ancho"].every(k => Math.abs(corte[k] - c[k]) < 1)) return { modelo, logits };
  return { modelo, logits: mezclar(logits, (await ver(im, corte)).logits, modelo.peso_recorte) };
}
