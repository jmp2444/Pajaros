// El motor completo es opcional: un programa en este mismo computador, detrás de la misma dirección de la página.
//   GET  api/estado  -> {"motor":"completo","sonido":true,"foto":true,"ojo_grande":true}
//   POST api/sonido, api/foto  (multipart: archivo, lat, lon, fecha y, si el lugar tiene varios puntos, puntos=[[lat,lon],...])
//        api/foto recibe además caja="x,y,lado" si la persona movió el cuadro. Sin ella, recorta solo
// Responde con la misma forma que la cuenta de la página: { estado, lista, momentos, otra }. En la foto, también recorte y ojo_grande.
// Si la página se abrió desde ese computador, arranca prendido. Desde otro equipo de la casa hay que prenderlo.
import { $ } from "./datos.js";
import { puntosLugar, fechaLugar } from "./lugar.js";

const ESTADOS = ["ave", "quiza", "no_la_conozco", "no_es_ave", "vacio"], CLAVE = "mundo.completo";
let base = null, puede = {};
export const activo = que => !!base && $("usarCompleto").checked && !!puede[que];
export const hayCompleto = que => !!base && !!puede[que];
export const notaCompleto = () => (puede.ojo_grande ? "Para las fotos usa una red más grande, que acierta más. "
  : "Ahora responde con las mismas redes de la página: la red grande de fotos pide tarjeta gráfica y 4 GB de memoria libre. ")
  + "Lo que mandes va a ese computador y de ahí no sale.";

export async function buscarCompleto(alCambiar) {
  // en este computador puede estar junto a la página o en la raíz. En internet solo se mira al lado
  const cerca = /^(localhost|127\.|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|\[::1\])/.test(location.hostname);
  for (const b of new Set([new URL("api/", location.href).href, ...(cerca ? [new URL("/api/", location.href).href] : [])])) {
    try {
      const r = await fetch(b + "estado", { cache: "no-store", signal: AbortSignal.timeout(3000) }), d = r.ok && await r.json();
      if (d?.motor === "completo" && (d.sonido || d.foto)) { base = b; puede = d; break; }
    } catch { /* no hay motor completo */ }
  }
  if (!base) return;
  $("completo").hidden = false;
  $("usarCompleto").checked = /^(localhost|127\.|\[::1\])/.test(location.hostname);
  try { $("usarCompleto").checked = (localStorage.getItem(CLAVE) ?? +$("usarCompleto").checked) == 1; } catch { /* sin memoria local */ }
  $("usarCompleto").onchange = () => {
    try { localStorage.setItem(CLAVE, $("usarCompleto").checked ? "1" : "0"); } catch { /* sin memoria local */ }
    alCambiar();
  };
  alCambiar();
}

export async function preguntar(que, archivo, nombre, mas = {}) {
  const f = new FormData(), foto = que === "foto", puntos = puntosLugar(foto);
  f.append("archivo", archivo, nombre);
  if (puntos.length) { f.append("lat", puntos[0][0]); f.append("lon", puntos[0][1]); }
  if (puntos.length > 1) f.append("puntos", JSON.stringify(puntos));
  f.append("fecha", fechaLugar(foto));
  for (const [k, v] of Object.entries(mas)) f.append(k, v);
  const r = await fetch(base + que, { method: "POST", body: f, signal: AbortSignal.timeout(180000) });
  if (!r.ok) throw new Error(`motor completo: ${r.status}`);
  const d = await r.json();
  if (!ESTADOS.includes(d.estado) || d.estado !== "vacio" && !Array.isArray(d.lista)) throw new Error("motor completo: respuesta rara");
  puede.ojo_grande = d.ojo_grande ?? puede.ojo_grande;
  $("notaCompleto").textContent = notaCompleto();
  return { ...d, lista: (d.lista || []).slice(0, 5), momentos: d.momentos || [] };
}
