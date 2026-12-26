// La respuesta, igual para el sonido y la foto, y la ficha de cada ave.
import { $, el, ave, entero, enlace, fichaDe, licencia, traer } from "./datos.js";
import { enPalabras } from "./cuenta.js";
import { hayLugar, notaLugar, abrirLugar } from "./lugar.js";

const ALERTA = { VU: "vulnerable", EN: "en peligro", CR: "en peligro crítico" };
const boton = (texto, onclick, className = "boton") => el("button", { type: "button", className, textContent: texto, onclick });
const enInat = a => `https://www.inaturalist.org/taxa/${encodeURIComponent(a.cientifico)}`;

// ---------- piezas
export function figura(a) {
  const vacia = t => el("div", { className: "sinfoto" }, el("span", { textContent: t }));
  if (!a.foto) return el("figure", {}, vacia("Sin foto libre"), el("figcaption", {}, enlace("Buscar fotos en iNaturalist", enInat(a))));
  const img = el("img", { src: a.foto.url("medium"), alt: `Foto de ${a.nombre}`, decoding: "async", referrerPolicy: "no-referrer" });
  // mientras llega guarda un espacio de 4 a 3; después toma su forma, sin recortarla
  img.onload = () => {
    img.style.aspectRatio = `${img.naturalWidth}/${img.naturalHeight}`;
    img.parentElement?.style.setProperty("--forma", (img.naturalWidth / img.naturalHeight).toFixed(3));      // al lado de la foto de la persona, las dos quedan del mismo alto
  };
  img.onerror = () => img.replaceWith(vacia("La foto no cargó"));
  return el("figure", {}, img, el("figcaption", {}, "Foto: ", enlace(a.foto.autor || "iNaturalist", a.foto.pagina), ", ", licencia(a.foto.licencia)));
}
// En las láminas de la lista la foto sale grande y se pide de 240 píxeles; en las filas basta la de 75
export function miniatura(a, tamano = "square") {
  const caja = el("span", { className: "mini", "aria-hidden": "true" });
  if (a.foto) {
    const i = el("img", { loading: "lazy", alt: "", width: 48, height: 48, referrerPolicy: "no-referrer", src: a.foto.url(tamano) });
    i.onerror = () => i.remove();
    caja.append(i);
  }
  return caja;
}
function alerta(a) {
  const caja = (titulo, texto) => el("div", { className: "alerta" }, el("strong", { textContent: titulo }), el("p", {}, texto + " ", enlace("Ver su ficha en la UICN", a.fichaUicn)));
  if (a.quizaExtinta) return caja(/^E[XW]|PE/.test(a.categoria) ? a.uicn : "Extinta", "Si crees que la oíste o la viste, lo más seguro es que el modelo se equivoque.");
  return a.amenazada && caja(`Posible especie amenazada: ${ALERTA[a.categoria]}`, "No reproduzcas su canto para atraerla: por eso aquí no lo pongo. Tampoco publiques el lugar exacto.");
}
// Qué ave es y cómo suena. Llega después que la respuesta, que no lo espera: sin red queda vacío
function sobre(a) {
  const caja = el("div", { className: "sobre" });
  fichaDe(a.i).then(f => {
    if (f?.texto) caja.append(el("p", {}, f.texto + " ", el("small", {}, f.fuente[0] + " ", enlace(f.fuente[1], f.enlace), ", ", licencia(f.fuente[2]), ".")));
    if (f?.canto && !a.amenazada) caja.append(canto(a, f.canto));
  });
  return caja;
}
// No se pide nada a Xeno-canto hasta que la persona toque el botón
const SUENA = { canto: "su canto", "canto y llamado": "su canto", llamado: "su llamado", tamborileo: "su tamborileo" };
function canto(a, { url, pagina, autor, licencia: permiso, tipo }) {
  const b = boton(`▶ Oír ${SUENA[tipo] || "cómo suena"}`, () => {
    const s = el("audio", { controls: true, src: url, "aria-label": `Canto de ${a.nombre}` });
    s.onerror = () => {
      const otro = enlace("Óyelo en Xeno-canto", pagina), tenia = document.activeElement === s;
      s.replaceWith(el("p", {}, "El canto no cargó. ", otro));
      if (tenia) otro.focus();
    };
    b.replaceWith(s);
    s.focus();
    s.play().catch(() => {});
  });
  return el("div", { className: "canto" }, b, el("small", {}, `Grabación: ${autor}, en `, enlace("Xeno-canto", pagina), ", ", licencia(permiso), "."));
}
const otrosNombres = a => el("p", { className: "otros", textContent: [a.otros.length && `También: ${a.otros.join(", ")}`, a.es && a.en && `En inglés: ${a.en}`, `Familia ${a.familia}`].filter(Boolean).join("\n") });
// Lo que ya estaba pintado se vuelve a usar: así las fotos no parpadean mientras la respuesta se afina
function usar(caja, clave, nueva) {
  const e = caja.querySelector(`[data-pieza="${clave}"]`) || nueva();
  e.dataset.pieza = clave;
  return e;
}
const alla = g => (g === null || g === undefined ? "" : g >= 0.5 ? "común allí" : g >= 0.1 ? "se ve allí" : g >= 0.03 ? "rara allí" : "no se espera allí");

function opciones(lista, caja) {
  return el("ol", { className: "opciones" }, ...lista.map(({ i, p, lugar }) => {
    // de una amenazada no se dice si es común allí: cambiando de lugar se sabría dónde buscarla
    const a = ave(i), barra = el("b"), donde = a.amenazada ? "" : alla(lugar);
    barra.style.width = Math.max(p * 100, 0.6) + "%";
    return el("li", {}, el("button", { type: "button", onclick: () => ficha(i) }, usar(caja, `mini${i}`, () => miniatura(a)),
      el("span", { className: "quienes" }, a.nombre, el("small", {}, el("em", { textContent: a.cientifico }), donde && `, ${donde}`)),
      el("span", { className: "num", textContent: entero(p).replace("menos de ", "<\u00a0").replace("más de ", ">\u00a0") }), el("i", {}, barra)));
  }));
}

// ---------- la respuesta
let otras;
export const traerOtras = () => (otras ||= traer("otras.json").catch(() => { otras = null; return {}; }));
async function queParece(nombre) {
  // [texto] para lo común; [grupo, nombre] para ranas, insectos y demás. Sin nombre en español queda el científico.
  // El motor completo distingue más cosas que el del navegador: esas están en otro archivo
  const [grupo, propio] = (await traerOtras())[nombre] || (await traer("otras_completo.json", {}))[nombre] || [nombre];
  return [grupo, propio === "" ? nombre : propio];
}

const parrafo = (t, clase = "corta") => el("p", { className: clase, textContent: t });
const hayUna = r => r.estado === "ave" || r.estado === "quiza";
const titular = (a, { estado, lista: [{ p }] }) => [
  el("p", { className: "seguro" + (estado === "quiza" ? " duda" : ""), textContent: `${enPalabras(p, estado)} · ${entero(p)}` }),
  el("h2", { textContent: a.nombre }), parrafo(a.cientifico, "cientifico")];
const parecidas = (caja, titulo, lista, sinLugar, foto) => el("section", { className: "comparar" }, el("h3", { className: "parecidas", textContent: titulo }), opciones(lista, caja),
  sinLugar ? parrafo("No pude usar el lugar esta vez. La respuesta es sin él.", "nota")
    : hayLugar(foto) ? parrafo(notaLugar(foto), "nota")
    : el("p", { className: "nota" }, "Dime dónde fue y afino la respuesta. ", boton("Poner el lugar", abrirLugar, "de-texto")));

function poner(caja, fotos, texto, abajo, aMedias = false) {
  caja.espera = null;
  const c = el("div", { className: "carta" }, fotos.length > 0 && el("div", { className: "fotos" }, ...fotos), el("div", { className: "texto" }, ...texto), el("div", { className: "abajo" }, ...abajo));
  c.classList.toggle("sola", !fotos.length);
  // la entrada se ve una sola vez: no se repite cuando la respuesta se afina ni al volver a la pestaña
  if (!caja.classList.contains("llena")) { c.classList.add("entra"); setTimeout(() => c.classList.remove("entra"), 2400); }
  caja.replaceChildren(c);
  caja.classList.add("llena");
  caja.setAttribute("aria-busy", aMedias);                   // el lector de pantalla espera a la respuesta final
}

// Mientras faltan tramos por oír, la respuesta va a medias: dice menos que la final y avisa que puede cambiar.
export function pintarAvance(caja, r, { oidos, total, sinLugar }) {
  const a = ave(r.lista[0].i), van = `Voy en ${oidos} de ${total} tramos.`;
  if (hayUna(r)) fichaDe(a.i);                               // se va bajando: así entra de una con la respuesta final
  poner(caja, hayUna(r) ? [usar(caja, `foto${a.i}`, () => figura(a))] : [],
    hayUna(r) ? [...titular(a, r), parrafo(`${van} La respuesta puede cambiar.`)] : [el("h2", { textContent: "Sigo escuchando" }), parrafo(`Todavía no oigo un ave con claridad. ${van}`)],
    [parecidas(caja, "Las más parecidas hasta ahora", r.lista, sinLugar)], true);
}

// r: { estado, lista, otra }. extra: { miFoto, dice, bajito, cortado, sinLugar, repetir: [texto, función] }
export async function pintarRespuesta(caja, r, { miFoto, dice, bajito, cortado, sinLugar, repetir }) {
  const mia = caja.espera = {}, a = r.lista?.length ? ave(r.lista[0].i) : null, [parece, propio] = r.otra ? await queParece(r.otra) : [];
  if (caja.espera !== mia) return;                           // mientras se buscaba el nombre empezó otra cosa
  const texto = [], fotos = [], abajo = [];
  if (miFoto) fotos.push(el("figure", { style: "--forma:1" }, miFoto, el("figcaption", { textContent: "Tu foto" })));

  if (hayUna(r)) {
    fotos.push(usar(caja, `foto${a.i}`, () => figura(a)));
    texto.push(...titular(a, r), r.estado === "quiza" && parrafo("No estoy seguro. Compárala con las otras antes de creerme."));
  } else if (r.estado === "no_es_ave") {
    texto.push(el("h2", { textContent: "Eso no parece un ave" }), parrafo(parece ? `${miFoto ? "Se parece" : "Suena"} más a ${parece}.`
      : miFoto ? "Si hay una, acércala hasta que llene el cuadro y prueba otra vez." : "Si hay una, acércate más y graba otra vez."),
      propio && parrafo(`Lo más cercano en mi lista: ${propio}.`, "nota"));
  } else if (r.estado === "vacio") {
    texto.push(el("h2", { textContent: "No se oye nada" }), parrafo("El audio está en silencio o dura menos de medio segundo. Revisa que el micrófono no esté tapado y prueba otra vez."));
  } else {
    texto.push(el("h2", { textContent: "No la conozco" }), parrafo(miFoto
      ? "Ningún ave se le parece lo suficiente. Acerca más la imagen o prueba con otra foto."
      : "Ningún ave se le parece lo suficiente. Puede estar lejos, tener mucho ruido o no estar en mi lista."));
  }
  if (dice) texto.push(el("p", { className: "dice" }, "Quien grabó este canto dice que es: ", el("strong", { textContent: dice }), "."));
  if (bajito && !["ave", "vacio"].includes(r.estado)) texto.push(parrafo("La grabación quedó muy bajita. Acércate más y graba otra vez."));
  if (a) {
    // si no está segura, primero va con qué compararla
    const saber = hayUna(r) && el("section", { className: "saber" }, otrosNombres(a), usar(caja, `sobre${a.i}`, () => sobre(a)),
      a.datos.length > 0 && r.estado === "ave" && el("ul", { className: "datos" }, ...a.datos.map(d => el("li", {}, d.texto + " ", enlace("Fuente", d.fuente)))));
    const comparar = parecidas(caja, r.estado !== "no_es_ave" ? "Las 5 más parecidas" : miFoto ? "Si es un ave, sería una de estas" : "Si de fondo hay un ave, sería una de estas", r.lista, sinLugar, !!miFoto);
    abajo.push(...[hayUna(r) && alerta(a)].filter(Boolean), ...(r.estado === "ave" ? [saber, comparar] : [comparar, saber]).filter(Boolean));
  }
  if (cortado) abajo.push(parrafo("El audio es largo. Oí solo los primeros 5 minutos.", "nota"));
  if (repetir) abajo.push(boton(...repetir));
  poner(caja, fotos, texto, abajo);
}

export function vaciar(caja, texto) {
  caja.espera = null;
  caja.classList.remove("llena");
  caja.removeAttribute("aria-busy");
  caja.replaceChildren(el("div", { className: "vacia" }, el("p", { textContent: texto })));
}

// ---------- ficha de un ave, en una ventana
let reconoce = () => ({});
export const alPreguntarSiReconoce = f => { reconoce = f; };
export function insignias(i) {
  const { sonido, foto } = reconoce(i), una = (texto, si) => el("span", { className: "insignia" + (si ? " si" : ""), textContent: texto });
  return !sonido && !foto ? [una(ave(i).extinta ? "Extinta" : "No la reconozco")] : [sonido && una("Por su canto", true), foto && una("Por foto", true)].filter(Boolean);
}
export function ficha(i) {
  const a = ave(i), v = $("ficha");
  $("fichaCuerpo").replaceChildren(figura(a), el("div", { className: "hoja" }, el("h2", { id: "fichaTitulo", textContent: a.nombre }), el("p", { className: "cientifico", textContent: a.cientifico }), otrosNombres(a),
    el("p", { className: "insignias" }, ...insignias(i)), alerta(a) || el("p", { className: "nota", textContent: `UICN: ${a.uicn.toLowerCase()}.` }), sobre(a),
    el("p", { className: "donde" }, !a.amenazada && enlace("Sus cantos en Xeno-canto", `https://xeno-canto.org/species/${a.cientifico.replace(" ", "-")}`), enlace("Verla en iNaturalist", enInat(a)))));
  v.showModal();
  v.scrollTop = 0;
}
export function iniciarFicha() {
  const v = $("ficha");
  $("cerrarFicha").onclick = () => v.close();
  v.onclose = () => $("fichaCuerpo").replaceChildren();      // y se calla el canto que estuviera sonando
  v.onclick = e => { if (e.target === v) v.close(); };       // tocar por fuera también la cierra
}
