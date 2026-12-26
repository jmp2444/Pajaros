// "Las aves": un buscador sobre toda la lista. Pinta de a pocas filas, así corre bien en un celular.
import { $, el, ave, buscar, calibracion, entero, miles, plano, vivas } from "./datos.js";
import { ficha, insignias, miniatura, alPreguntarSiReconoce } from "./respuesta.js";

const PRIMERA = 12, TANDA = 40;                 // lo que cabe en la pantalla sale de una; el resto, enseguida
const ancha = matchMedia("(min-width:861px)");  // el mismo corte de mundo.css, donde la lista pasa de filas a láminas
let hallazgos = [], van = 0, total = 0, sonido = new Set(), foto = null;

function fila(i) {
  // si lo escrito está en otro de sus nombres, se muestra ese y no el inglés
  const a = ave(i), q = plano($("buscar").value), otro = q && !plano(a.nombre).includes(q) && a.otros.find(n => plano(n).includes(q));
  return el("li", {}, el("button", { type: "button", onclick: () => ficha(i) }, miniatura(a, ancha.matches ? "small" : "square"),
    el("span", { className: "quienes" }, a.nombre, el("small", {}, el("em", { textContent: a.cientifico }), (otro || a.es && a.en) && `, ${otro || a.en}`)),
    el("span", { className: "insignias" }, ...insignias(i))));
}
const vigia = new IntersectionObserver(v => { if (v.at(-1).isIntersecting) seguir(); }, { rootMargin: "600px" });
function seguir() {
  if (van >= hallazgos.length) return;
  $("listaTodas").append(...hallazgos.slice(van, van += van ? TANDA : PRIMERA).map(fila));
  $("finLista").hidden = van >= hallazgos.length;
  // se vuelve a mirar dónde quedó el final: si sigue cerca de la pantalla, trae otra tanda
  vigia.unobserve($("finLista")); vigia.observe($("finLista"));
}
function filtrar() {
  const cual = document.querySelector("[name=filtro]:checked").value, texto = $("buscar").value;
  hallazgos = buscar(texto, { todas: () => true, sonido: i => sonido.has(i), foto: i => !!foto?.has(i), ninguna: i => !sonido.has(i) && !foto?.has(i) }[cual]);
  van = 0;
  $("listaTodas").replaceChildren();
  $("cuantas").textContent = !hallazgos.length ? "Ninguna ave se llama así. Prueba con menos letras." : hallazgos.length === 1 ? "1 ave" : `${miles(hallazgos.length)} aves`;
  $("finLista").hidden = !hallazgos.length;
  seguir();
}

export function iniciarLista(n, oido, ojo) {
  total = n;
  sonido = vivas(oido); foto = ojo && vivas(ojo);
  alPreguntarSiReconoce(i => ({ sonido: sonido.has(i), foto: !!foto?.has(i) }));
  $("resumenLista").textContent = `Existen ${miles(total)} especies en la lista AviList 2025, contando las extintas. Conozco ${miles(sonido.size)} por su canto`
    + (foto ? ` y ${miles(foto.size)} por foto.` : ". Las fotos llegan pronto.");
  const e = calibracion.examen;
  if (e && foto) $("resumenLista").append(` En la prueba, con cantos y fotos nuevos para mí, sabiendo el lugar y contando igual a las raras y a las comunes, acerté de primera el ${entero(e.sonido)} de los cantos y el ${entero(e.foto)} de las fotos.`
    + (e.especies ? ` Fueron ${miles(e.especies)} especies distintas las que acerté al menos una vez.` : ""));
  $("filtroFoto").hidden = !foto;
  let reloj;
  $("buscar").oninput = () => { clearTimeout(reloj); reloj = setTimeout(filtrar, 120); };
  document.querySelectorAll("[name=filtro]").forEach(x => { x.onchange = filtrar; });
  $("verMas").onclick = seguir;
  filtrar();
}
