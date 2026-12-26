// La lista de aves y los ayudantes que comparte toda la página.
const AQUI = new URL("./", import.meta.url);

export const $ = id => document.getElementById(id);
export const el = (t, p = {}, ...h) => {
  const e = document.createElement(t);
  for (const [k, v] of Object.entries(p)) if (k in e) e[k] = v; else e.setAttribute(k, v);
  e.append(...h.filter(x => x !== null && x !== undefined && x !== false));
  return e;
};
export const mayus = t => t && t[0].toUpperCase() + t.slice(1);
export const miles = n => n.toLocaleString("es-CO");
export const megas = b => (b / 1e6).toFixed(1).replace(".", ",");
// Nunca "100 %": el modelo no puede estar seguro del todo. El espacio duro evita que el signo quede solo en otra línea
export const entero = p => (p > 0.99 ? "más de 99\u00a0%" : p < 0.01 ? "menos de 1\u00a0%" : Math.round(p * 100) + "\u00a0%");
export const reloj = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
export const enlace = (texto, href) => el("a", { href, textContent: texto, target: "_blank", rel: "noopener" });
// El nombre de una licencia, enlazado a su texto. Las de iNaturalist no dicen la versión: son la 4.0
export function licencia(nombre) {
  const [, tipo, version] = nombre.match(/^CC (BY[A-Z-]*) ?([\d.]*)$/) || [], ruta = nombre === "CC0" ? "publicdomain/zero/1.0" : tipo && `licenses/${tipo.toLowerCase()}/${version || "4.0"}`;
  return el("span", { className: "licencia" }, ruta ? enlace(nombre, `https://creativecommons.org/${ruta}/deed.es`) : nombre);
}
// Que no suene nada, o solo este
export const callar = (menos) => document.querySelectorAll("audio").forEach(a => { if (a !== menos) a.pause(); });

export async function traer(ruta, falta) {
  const url = new URL(ruta, AQUI);
  // se pregunta siempre si cambió; sin red sirve lo que haya guardado el navegador
  const r = await fetch(url, { cache: "no-cache" }).catch(() => fetch(url, { cache: "force-cache" })).catch(() => null);
  if (r?.ok) try { return await r.json(); } catch { /* un 404 disfrazado de página */ }
  if (falta === undefined) throw new Error(`No pude cargar ${ruta}`);
  return falta;
}

const UICN = {
  LC: "Preocupación menor", NT: "Casi amenazada", VU: "Vulnerable", EN: "En peligro", CR: "En peligro crítico",
  "CR (PE)": "En peligro crítico, posiblemente extinta", "CR (PEW)": "En peligro crítico, quizá solo en cautiverio",
  EW: "Extinta en la naturaleza", EX: "Extinta", DD: "Sin datos suficientes", NE: "Sin evaluar",
};
const FOTOS = "https://inaturalist-open-data.s3.amazonaws.com/photos/";

let E, curiosos = {};
export let cantos = [], calibracion;
export async function cargar() {
  const [lista, numeros, equipo, lejos] = await Promise.all([traer("especies.json"), traer("calibracion.json"), traer("../datos.json", {}), traer("cantos/cantos.json", [])]);
  E = { ...lista, extintas: new Set(lista.extintas) }; calibracion = numeros;
  // las 23 aves que el equipo ya documentó traen datos curiosos con su fuente
  curiosos = equipo.aves || {};
  // los de ejemplo: los del equipo, menos los de aves amenazadas (aquí no se ofrecen cantos que sirvan para atraerlas), y los de otros continentes
  const suyos = (equipo.cantos || []).filter(c => { const i = numeroDe(c.especie); return i < 0 || !ave(i).amenazada; });
  cantos = [...suyos.map((c, k) => ({ ...c, lugar: `Bogotá ${k + 1}`, archivo: new URL("../" + c.archivo, AQUI).href })), ...lejos.map(c => ({ ...c, archivo: new URL("cantos/" + c.archivo, AQUI).href }))];
  return E.n.length;
}
export const numeroDe = cientifico => E.n.indexOf(cientifico);
// Las especies de un modelo que todavía existen. Es el número que se le cuenta a la gente
export const vivas = m => { const solo = new Set(m?.sin_fotos); return new Set((m?.especies || []).filter(i => !E.extintas.has(i) && !solo.has(i))); };
export const conocidas = (...modelos) => new Set(modelos.flatMap(m => [...vivas(m)]));

export function ave(i) {
  const id = E.foto[i], categoria = E.categorias[E.u[i]], c = E.n[i];
  const foto = id ? { url: t => `${FOTOS}${id}/${t}.${E.extensiones[E.ext[i]]}`, pagina: `https://www.inaturalist.org/photos/${id}`, autor: E.autores[E.aut[i]], licencia: E.licencias[E.lic[i]][1] } : null;
  return {
    i, cientifico: c, es: E.es[i], en: E.en[i], otros: E.otros[i].split("|").filter(Boolean), nombre: mayus(E.es[i] || E.en[i] || c), familia: E.familias[E.f[i]], foto,
    categoria, uicn: UICN[categoria] || categoria,
    amenazada: ["VU", "EN", "CR"].includes(categoria.slice(0, 2)), extinta: E.extintas.has(i), quizaExtinta: E.extintas.has(i) || /^E[XW]|PE/.test(categoria),
    fichaUicn: curiosos[c]?.fuente_uicn || `https://www.iucnredlist.org/search?query=${encodeURIComponent(c)}&searchType=species`,
    datos: curiosos[c]?.datos || [],
  };
}

// ---------- el resumen y el canto de cada ave. Van aparte, en trozos: se baja solo el que hace falta
const trozos = new Map();
// { texto, enlace, fuente: [antes del enlace, qué dice el enlace, licencia], canto }. Null si no hay red o no se sabe nada de esa ave
export async function fichaDe(i) {
  const k = Math.floor(i / E.trozo);
  if (!trozos.has(k)) trozos.set(k, traer(`fichas/${k}.json`, null));
  const trozo = await trozos.get(k), f = trozo?.[i % E.trozo];
  if (!trozo) trozos.delete(k);                              // la próxima vez se pide otra vez
  return f ? { ...f, fuente: E.fuentes[f.fuente] } : null;
}

// ---------- buscar
const raras = /[^ -~]/, sobra = /[^a-z0-9 ]+/g;
export const plano = t => (raras.test(t) ? t.normalize("NFD").replace(/[\u0300-\u036f]/g, "") : t).toLowerCase().replace(sobra, " ").trim();
let indice;
// Una fila por especie, ya en orden alfabético: así buscar no tiene que ordenar nada y es rápido en un celular
function indexar() {
  indice = E.n.map((c, i) => { const n = [plano(E.es[i]), plano(E.otros[i]), plano(E.en[i]), c.toLowerCase()]; return { i, n, clave: n.find(Boolean) }; });
  indice.sort((a, b) => (a.clave < b.clave ? -1 : a.clave > b.clave ? 1 : 0));
}
// Primero las que se llaman justo así, luego las que empiezan por lo escrito, las que lo tienen al comienzo de otra
// palabra y las demás. A igual parecido va antes el nombre principal, luego los otros en español.
export function buscar(texto, filtro = () => true) {
  if (!indice) indexar();
  const todo = plano(texto).replace(/ +/g, " "), partes = todo.split(" ").filter(Boolean), cubos = Array.from({ length: 16 }, () => []);
  for (const { i, n } of indice) {
    if (!filtro(i)) continue;
    let nota = partes.length ? 16 : 0;
    for (let k = 0; k < 4 && partes.length; k++) {
      if (!partes.every(p => n[k].includes(p))) continue;
      const v = n[k] === todo ? 0 : n[k].startsWith(todo) ? 1 : partes.every(p => n[k].startsWith(p) || n[k].includes(" " + p)) ? 2 : 3;
      nota = Math.min(nota, v * 4 + k);
    }
    if (nota < 16) cubos[nota].push(i);
  }
  return cubos.flat();
}
