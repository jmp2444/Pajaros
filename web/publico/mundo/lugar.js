// "¿Dónde la oíste?": ubicación del equipo, un lugar de la lista o no sé. Y la fecha. El lugar es uno para toda la página, pero si la
// foto trae guardado dónde o cuándo se tomó, para ella vale eso hasta que la persona diga otra cosa.
// El modelo de lugar dice qué tan esperada es cada especie allí en esa semana. Corre aquí: el lugar no sale del equipo.
import { $, el, mayus, miles } from "./datos.js";
import { pedir } from "./motor.js";
import { intentar } from "./descarga.js";
import { semana } from "./cuenta.js";
import { LUGARES } from "./lugares.js";

const CLAVE = "mundo.lugar";
const hoy = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
const enPalabras = f => (f === hoy() ? "hoy" : new Date(f + "T12:00").toLocaleDateString("es-CO", { day: "numeric", month: "long", year: "numeric" }));

// sitio: null mientras la persona no diga nada, { nose: true } o { nombre, puntos }
let sitio = null, fecha = "", cuantas = 0, avisar = () => {}, ultima = {};
// deFoto: lo que trae la foto, { sitio, fecha }. enFoto: ¿la tarjeta está en la pestaña de la foto?
let deFoto = {}, enFoto = false;

// En todas, `foto` dice por quién se pregunta: un canto puede estar contestando mientras la persona mira la otra pestaña
const sitioDe = foto => (foto && deFoto.sitio) || sitio;
export const hayLugar = foto => !!sitioDe(foto)?.puntos;
export const fechaLugar = foto => (foto && deFoto.fecha) || fecha || hoy();
// Para el motor completo: el punto principal y, si el lugar es grande, todos
export const puntosLugar = foto => sitioDe(foto)?.puntos || [];
export const notaLugar = foto => (foto && deFoto.sitio ? `Tuve en cuenta dónde ${deFoto.fecha ? "y cuándo " : ""}se tomó: la foto lo trae guardado.` : `Tuve en cuenta el lugar: ${sitio?.nombre}.`);

// Qué tan esperada es cada especie, o null si no hay lugar. Con el mismo lugar y la misma semana no se vuelve a calcular.
export function esperadas(foto) {
  if (!hayLugar(foto)) return Promise.resolve(null);
  const lugares = puntosLugar(foto), s = semana(fechaLugar(foto)), clave = JSON.stringify([lugares, s]);
  if (ultima.clave !== clave) {
    const puntos = lugares.map(([lat, lon]) => [lat, lon, s]), p = intentar("lugar").then(() => pedir("lugar", { puntos, cuantas }));
    ultima = { clave, p };
    p.catch(() => { if (ultima.p === p) ultima = {}; });
  }
  return ultima.p;
}

function pintar() {
  const este = sitioDe(enFoto), listo = !!este, suyo = enFoto && deFoto.sitio, dia = fechaLugar(enFoto);
  $("fecha").value = dia;
  $("lugarForma").hidden = listo;
  $("lugarResumen").hidden = !listo;
  $("listoLugar").hidden = !listo;                       // solo hace falta para cerrar sin cambiar nada
  if (listo) $("lugarTexto").replaceChildren(
    el("strong", { textContent: este.puntos ? este.nombre : "Sin lugar" }),
    el("span", { textContent: suyo ? `${deFoto.fecha ? mayus(enPalabras(dia)) + ". " : ""}La foto lo trae guardado, y no sale de tu equipo.` : este.puntos ? mayus(enPalabras(dia)) : `Busco entre las ${miles(cuantas)} aves del mundo` }));
}
// La tarjeta pasó a la pestaña de la foto, o a la otra
export function tarjetaEn(foto) {
  enFoto = foto;
  if (deFoto.sitio || deFoto.fecha) pintar();
}
// Lo que trae la foto que se acaba de abrir: { punto: [lat, lon] o null, fecha }. Lo de la anterior se olvida
export function lugarDeFoto({ punto, fecha }) {
  const tenia = deFoto.sitio || deFoto.fecha;
  deFoto = { sitio: punto && { nombre: "Donde se tomó la foto", puntos: [punto] }, fecha };
  if (tenia || punto || fecha) pintar();
}
// suya: la foto que deja de usar el lugar que trae, porque la persona escogió este para ella
function poner(nuevo, decir = true, suya = enFoto && deFoto) {
  sitio = nuevo;
  if (suya) suya.sitio = null;
  $("notaLugar").textContent = "";
  try { nuevo?.guardar ? localStorage.setItem(CLAVE, nuevo.nombre) : localStorage.removeItem(CLAVE); } catch { /* sin memoria local */ }
  pintar();
  if (decir) avisar();
}

export function abrirLugar() {
  $("lugarForma").hidden = false;
  $("lugarResumen").hidden = true;
  $("lugar").scrollIntoView({ block: "nearest" });
  $("ubicacion").focus({ preventScroll: true });
}

const lejos = ([a, b], [c, d]) => Math.hypot(a - c, (b - d) * Math.cos(a * Math.PI / 180)) * 111;
function cerca(punto) {
  const todos = LUGARES[0][1].slice(0, -1).flatMap(([n, ps]) => ps.map(p => [lejos(punto, p), n])).sort((a, b) => a[0] - b[0]);
  return todos[0][0] < 60 ? `Cerca de ${todos[0][1]}` : "Tu ubicación";
}
function ubicar() {
  const antes = sitio, suya = enFoto && deFoto, b = $("ubicacion"), nota = $("notaLugar"), no = t => { b.disabled = false; b.textContent = "Usar mi ubicación"; nota.textContent = t; };
  const permitido = document.permissionsPolicy?.allowsFeature?.("geolocation") ?? document.featurePolicy?.allowsFeature?.("geolocation") ?? true;
  if (!navigator.geolocation || !isSecureContext || !permitido) return no("Este navegador no me deja ver tu ubicación. Escoge un lugar de la lista.");
  b.disabled = true; b.textContent = "Buscando…"; nota.textContent = "";
  // puede tardar: si mientras tanto escogió otro lugar o "No sé", eso manda; y si abrió otra foto, esa sigue con el suyo
  navigator.geolocation.getCurrentPosition(
    ({ coords: c }) => { no(""); const p = [c.latitude, c.longitude]; if (sitio === antes) poner({ nombre: cerca(p), puntos: [p] }, true, suya); },
    e => no(sitio !== antes ? "" : e.code === 1 ? "No tengo permiso para ver tu ubicación. Escoge un lugar de la lista." : "No pude encontrar tu ubicación. Escoge un lugar de la lista."),
    { timeout: 15000, maximumAge: 600000 });
}

export function iniciarLugar(total, alCambiar) {
  cuantas = total; avisar = alCambiar;
  const sel = $("sitio");
  sel.append(...LUGARES.map(([grupo, lista]) => el("optgroup", { label: grupo }, ...lista.map(([n]) => el("option", { value: n, textContent: n })))));
  const buscar = n => { for (const [, l] of LUGARES) for (const [m, puntos] of l) if (m === n) return { nombre: m, puntos, guardar: true }; };
  sel.onchange = () => { const s = buscar(sel.value); sel.value = ""; if (s) { poner(s); $("cambiarLugar").focus({ preventScroll: true }); } };
  $("ubicacion").onclick = ubicar;
  $("nose").onclick = () => { poner({ nose: true }); $("cambiarLugar").focus({ preventScroll: true }); };
  $("cambiarLugar").onclick = abrirLugar;
  $("listoLugar").onclick = () => { pintar(); $("cambiarLugar").focus({ preventScroll: true }); };
  $("fecha").value = fecha = hoy();
  $("fecha").max = hoy();
  $("fecha").onchange = () => {
    $("fecha").value = fecha = $("fecha").value || hoy();
    if (enFoto) deFoto.fecha = "";
    if (hayLugar(enFoto)) avisar();
  };
  let guardado;
  try { guardado = buscar(localStorage.getItem(CLAVE)); } catch { /* sin memoria local */ }
  poner(guardado || null, false);
}
