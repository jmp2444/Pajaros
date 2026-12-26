// La pestaña de foto: tomarla o subirla, encuadrar el ave y reconocerla.
import { $, el } from "./datos.js";
import { responder } from "./cuenta.js";
import { esperadas, hayLugar, lugarDeFoto } from "./lugar.js";
import { leerExif } from "./exif.js";
import { pintarRespuesta, vaciar } from "./respuesta.js";
import { delCentro, hayOjo, mirar, recortar, ubicar } from "./ojo.js";
import { activo, hayCompleto, preguntar } from "./completo.js";
import { avisoDeBajada } from "./descarga.js";

const GRANDE = 4096, ENVIO = 2048, ACERCA = 16;   // lado máximo que se guarda de la foto, el que se le manda al motor completo y tope del acercamiento
let turno = 0, mirando = -1, im = null, ultima = null;      // mirando: el turno del último reconocimiento que empezó
let abriendo = 0;                            // la última foto que escogió, que puede no haber abierto todavía
let corte = { x: 0, y: 0, ancho: 1 };        // el cuadro, en píxeles de la foto
let tocado = false, buscando = null;         // ¿la persona ya movió el cuadro? y la búsqueda del ave que va en camino
let porBajar = "";                           // cuánto pesa el modelo, si todavía no está en el equipo

// ---------- abrir
// Una copia con el lado mayor en `tope` píxeles o menos. Va por mitades, para que no queden dientes.
function achicar(de, w, h, tope) {
  do {
    const e = Math.max(0.5, Math.min(1, tope / Math.max(w, h)));
    w = Math.round(w * e); h = Math.round(h * e);
    const c = el("canvas", { width: w, height: h }), x = c.getContext("2d");
    x.imageSmoothingQuality = "high";
    x.fillStyle = "#fff"; x.fillRect(0, 0, w, h);
    x.drawImage(de, 0, 0, w, h);
    de = c;
  } while (Math.max(w, h) > tope);
  return de;
}
// <img> ya trae la foto derecha: el navegador lee la rotación que guardó el celular (EXIF).
async function abrir(archivo) {
  const url = URL.createObjectURL(archivo), foto = new Image();
  try {
    foto.src = url;
    await foto.decode();
    if (!foto.naturalWidth || !foto.naturalHeight) throw new Error("foto vacía");
    return achicar(foto, foto.naturalWidth, foto.naturalHeight, GRANDE);
  } finally { URL.revokeObjectURL(url); }
}

// ---------- encuadre
const entre = (v, a, b) => Math.max(a, Math.min(b, v)), mayor = () => Math.min(im.width, im.height), menor = () => Math.max(Math.min(48, mayor()), mayor() / ACERCA);
function dibujar() {
  const c = $("cuadro"), d = Math.min(devicePixelRatio || 1, 2), lado = Math.round(c.clientWidth * d);
  if (c.width !== lado) c.width = c.height = lado;
  const x = c.getContext("2d");
  x.imageSmoothingQuality = "high";
  x.drawImage(im, corte.x, corte.y, corte.ancho, corte.ancho, 0, 0, lado, lado);
  $("acercar").value = Math.round(100 * Math.log(mayor() / corte.ancho) / Math.log(mayor() / menor()) || 0);
}
// Cambia el ancho del cuadro sin mover el punto (u, v), que va de 0 a 1 dentro del cuadro. Después lo corre.
function mover(ancho, u = 0.5, v = 0.5, dx = 0, dy = 0) {
  const a = entre(ancho, menor(), mayor());
  tocado = true;
  corte.x = entre(corte.x + (corte.ancho - a) * u + dx, 0, im.width - a);
  corte.y = entre(corte.y + (corte.ancho - a) * v + dy, 0, im.height - a);
  corte.ancho = a;
  dibujar();
}
function centrar() { corte = delCentro(im); tocado = true; dibujar(); }
// Lleva el cuadro a donde un modelo vio el ave. Si la persona ya lo movió, no lo toca.
function acercar(caja) {
  if (tocado) return;
  corte = caja || delCentro(im);
  dibujar();
  if (caja) $("notaFoto").textContent = "Acerqué la foto al ave. Si no quedó bien, muévela.";
}
// Baja el modelo y ubica el ave mientras la persona encuadra.
async function acercarSolo() {
  const mia = im, caja = await ubicar(mia).catch(e => { console.warn(e); return null; });
  if (im === mia) acercar(caja);
}

function escucharGestos() {
  const c = $("cuadro"), dedos = new Map();
  const donde = e => { const r = c.getBoundingClientRect(); return [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height]; };
  const medio = () => { const v = [...dedos.values()]; return [0, 1].map(k => v.reduce((t, p) => t + p[k], 0) / v.length); };
  const ancho = () => { const v = [...dedos.values()]; return v.length > 1 ? Math.hypot(v[0][0] - v[1][0], v[0][1] - v[1][1]) : 0; };
  c.onpointerdown = e => { if (!im) return; c.setPointerCapture(e.pointerId); dedos.set(e.pointerId, donde(e)); };
  c.onpointermove = e => {
    if (!dedos.has(e.pointerId)) return;
    const [u, v] = medio(), antes = ancho();
    dedos.set(e.pointerId, donde(e));
    const [p, q] = medio(), ahora = ancho();
    mover(antes && ahora ? corte.ancho * antes / ahora : corte.ancho, p, q, (u - p) * corte.ancho, (v - q) * corte.ancho);
  };
  c.onpointerup = c.onpointercancel = e => dedos.delete(e.pointerId);
  c.addEventListener("wheel", e => { if (!im) return; e.preventDefault(); mover(corte.ancho * Math.exp(entre(e.deltaY, -120, 120) * 0.002), ...donde(e)); }, { passive: false });
  c.onkeydown = e => {
    const p = corte.ancho * 0.08, k = { ArrowLeft: [-p, 0], ArrowRight: [p, 0], ArrowUp: [0, -p], ArrowDown: [0, p] }[e.key];
    if (k) mover(corte.ancho, 0.5, 0.5, ...k);
    else if (e.key === "+" || e.key === "=") mover(corte.ancho / 1.2);
    else if (e.key === "-") mover(corte.ancho * 1.2);
    else if (e.key === "0") centrar();
    else return;
    e.preventDefault();
  };
  $("mas").onclick = () => mover(corte.ancho / 1.3);
  $("menos").onclick = () => mover(corte.ancho * 1.3);
  $("centrar").onclick = centrar;
  $("acercar").oninput = e => mover(mayor() * (menor() / mayor()) ** (e.target.value / 100));
  // cambia de tamaño al girar el celular y al volver de otra pestaña, donde mide cero
  new ResizeObserver(() => { if (im) dibujar(); }).observe(c);
}

// ---------- reconocer
async function escoger(archivo) {
  const mia = ++abriendo, nota = $("notaFoto");
  nota.textContent = "Abriendo la foto…";
  let nueva, suyo;                                // suyo: dónde y cuándo se tomó, si lo trae guardado
  try { [nueva, suyo] = await Promise.all([abrir(archivo), leerExif(archivo)]); }
  catch (e) {
    console.error(e);
    if (mia === abriendo) nota.textContent = "No pude leer esa foto. Prueba con un JPG o un PNG.";
    return;
  }
  if (mia !== abriendo) return;
  turno++;                                        // hasta aquí la foto anterior seguía sirviendo
  im = nueva; ultima = null; porBajar = "";       // desde aquí la franja de abajo cuenta la descarga
  lugarDeFoto(suyo);
  nota.textContent = NOTA();
  $("encuadre").hidden = false;
  $("subirFotoTexto").textContent = "Cambiar la foto";
  vaciar($("respuestaFoto"), "Cuando el ave llene el cuadro, toca Reconocer.");
  centrar();
  tocado = false;
  buscando = activo("foto") ? null : acercarSolo();
  $("cuadro").scrollIntoView({ block: "nearest" });      // sus márgenes, en mundo.css, dejan a la vista el título y Reconocer
}

// Lo que miró el modelo, para mostrarlo con la respuesta
function miFoto(corte) {
  const c = recortar(im, corte, Math.min(1024, Math.round(corte.ancho)));
  c.setAttribute("role", "img"); c.setAttribute("aria-label", "Tu foto, recortada");
  return c;
}
// El motor completo recibe la foto entera. El cuadro solo va si la persona lo movió: si no, él mismo ubica el ave.
async function conCompleto() {
  const { width: w, height: h } = im, m = mayor(), suyo = tocado && { ...corte };
  const blob = await new Promise(listo => achicar(im, w, h, ENVIO).toBlob(listo, "image/jpeg", 0.95));
  const r = await preguntar("foto", blob, "foto.jpg", suyo ? { caja: [suyo.x / w, suyo.y / h, suyo.ancho / m].map(v => v.toFixed(5)).join() } : {});
  if (suyo || !r.recorte) return { r, donde: suyo };
  // recorte: [x, y, ancho, alto] en partes de la foto. Llega redondeado: que no se salga del borde
  const [x, y, a] = r.recorte, ancho = Math.min(a * w, m);
  return { r, donde: { x: entre(x * w, 0, w - ancho), y: entre(y * h, 0, h - ancho), ancho } };
}
async function reconocer() {
  if (!im) return;
  const mio = mirando = ++turno, sigo = () => mio === turno;
  ultima = null;
  vaciar($("respuestaFoto"), "Mirando la foto…");
  try {
    if (activo("foto")) {
      try {
        const { r, donde } = await conCompleto();
        if (!sigo()) return;
        acercar(donde);
        ultima = { r };
        return mostrar(r, miFoto(donde || delCentro(im)));
      } catch (e) {
        console.error(e);
        if (!sigo()) return;
        if (!await hayOjo) throw e;
        $("notaCompleto").textContent = "El motor completo no respondió. Sigo con el del navegador.";
      }
    }
    if (!tocado) await (buscando ||= acercarSolo());         // si todavía está ubicando el ave, vale la pena esperar
    if (!sigo()) return;
    const donde = { ...corte }, { logits, modelo } = await mirar(im, donde);
    if (!sigo()) return;
    ultima = { logits, modelo, mia: miFoto(donde) };
    await responderAhora();
  } catch (e) {
    console.error(e);
    if (sigo()) vaciar($("respuestaFoto"), "No pude reconocer esa foto. Prueba otra vez.");
  }
}
async function responderAhora() {
  const yo = ultima, mia = yo.cuenta = {}, lugar = await esperadas(true).catch(() => null);
  if (yo !== ultima || yo.cuenta !== mia) return;            // hay otra foto, o una cuenta más nueva
  mostrar(responder([yo.logits], yo.modelo, lugar, yo.modelo.cuenta), yo.mia, hayLugar(true) && !lugar);
}
function mostrar(r, mia, sinLugar) {
  pintarRespuesta($("respuestaFoto"), r, { miFoto: mia, sinLugar });
  $("respuestaFoto").scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion:reduce)").matches ? "auto" : "smooth", block: "nearest" });
}
export function volverAMirar(otroMotor) {
  mirarSiHay();
  if (!ultima && mirando !== turno) return;
  // el motor completo recibe el lugar con la foto: si todavía no contesta, también se le vuelve a preguntar
  if (otroMotor || activo("foto")) reconocer(); else if (ultima) responderAhora();
}

const NOTA = () => (activo("foto") ? "Tu foto va al motor de este computador y no sale de ahí." : `Tu foto no sale de este equipo. ${porBajar}`.trim());
// Sin modelo de fotos en la página ni motor completo, la pestaña avisa y ya.
async function mirarSiHay() {
  const ojo = await hayOjo, si = !!ojo || activo("foto");
  if (hayCompleto("foto")) $("textoPronto").textContent = "Aquí todavía no, pero el motor completo sí reconoce fotos. Préndelo arriba.";
  $("fotoPronto").hidden = si;
  $("fotoLista").hidden = $("creditoFoto").hidden = !si;
  if (!im) $("notaFoto").textContent = NOTA();
  if (ojo && !im) avisoDeBajada("ojo", ojo).then(t => { if (!im) { porBajar = t; $("notaFoto").textContent = NOTA(); } });
}
export function iniciarFoto() {
  escucharGestos();
  for (const id of ["foto", "fotoCamara"]) $(id).onchange = e => { const f = e.target.files[0]; e.target.value = ""; if (f) escoger(f); };
  $("reconocerFoto").onclick = reconocer;
  vaciar($("respuestaFoto"), "Aquí sale la respuesta.");
  return mirarSiHay();
}
export const encuadreActual = () => ({ ...corte, im });
