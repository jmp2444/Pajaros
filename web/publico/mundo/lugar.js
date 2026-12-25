// "¿Dónde la oíste?": ubicación del equipo, un lugar de la lista o no sé. Y la fecha.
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
let sitio = null, cuantas = 0, avisar = () => {}, ultima = {};

export const hayLugar = () => !!sitio?.puntos;
export const nombreLugar = () => sitio?.nombre || "";
export const fechaLugar = () => $("fecha").value || hoy();
// Para el motor completo: el punto principal y, si el lugar es grande, todos
export const puntosLugar = () => sitio?.puntos || [];

// Qué tan esperada es cada especie, o null si no hay lugar. Con el mismo lugar y la misma semana no se vuelve a calcular.
export function esperadas() {
  if (!hayLugar()) return Promise.resolve(null);
  const s = semana(fechaLugar()), clave = JSON.stringify([sitio.puntos, s]);
  if (ultima.clave !== clave) {
    const puntos = sitio.puntos.map(([lat, lon]) => [lat, lon, s]), p = intentar("lugar").then(() => pedir("lugar", { puntos, cuantas }));
    ultima = { clave, p };
    p.catch(() => { if (ultima.p === p) ultima = {}; });
  }
  return ultima.p;
}

function pintar() {
  const listo = !!sitio;
  $("lugarForma").hidden = listo;
  $("lugarResumen").hidden = !listo;
  $("listoLugar").hidden = !listo;                       // solo hace falta para cerrar sin cambiar nada
  if (listo) $("lugarTexto").replaceChildren(
    el("strong", { textContent: sitio.puntos ? sitio.nombre : "Sin lugar" }),
    el("span", { textContent: sitio.puntos ? mayus(enPalabras(fechaLugar())) : `Busco entre las ${miles(cuantas)} aves del mundo` }));
}
function poner(nuevo, decir = true) {
  sitio = nuevo;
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
  const antes = sitio, b = $("ubicacion"), nota = $("notaLugar"), no = t => { b.disabled = false; b.textContent = "Usar mi ubicación"; nota.textContent = t; };
  const permitido = document.permissionsPolicy?.allowsFeature?.("geolocation") ?? document.featurePolicy?.allowsFeature?.("geolocation") ?? true;
  if (!navigator.geolocation || !isSecureContext || !permitido) return no("Este navegador no me deja ver tu ubicación. Escoge un lugar de la lista.");
  b.disabled = true; b.textContent = "Buscando…"; nota.textContent = "";
  // si mientras tanto escogió otro lugar o "No sé", eso manda
  navigator.geolocation.getCurrentPosition(
    ({ coords: c }) => { no(""); const p = [c.latitude, c.longitude]; if (sitio === antes) poner({ nombre: cerca(p), puntos: [p] }); },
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
  $("fecha").value = hoy();
  $("fecha").max = hoy();
  $("fecha").onchange = () => { if (!$("fecha").value) $("fecha").value = hoy(); if (hayLugar()) avisar(); };
  let guardado;
  try { guardado = buscar(localStorage.getItem(CLAVE)); } catch { /* sin memoria local */ }
  poner(guardado || null, false);
}
