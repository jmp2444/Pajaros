// El arranque: trae la lista, conecta las pestañas y vuelve a hacer la cuenta cuando cambia el lugar, la fecha o el motor.
import { $, callar, cargar, miles, traer, vivas } from "./datos.js";
import { abrirModelo, alAvanzar, pedir } from "./motor.js";
import { asegurar, avisoDeBajada, estaGuardado } from "./descarga.js";
import { iniciarLugar } from "./lugar.js";
import { iniciarFicha, traerOtras } from "./respuesta.js";
import { iniciarSonido, volverAResponder, estadoSonido, reconocer } from "./sonido.js";
import { iniciarFoto, volverAMirar, encuadreActual } from "./foto.js";
import { iniciarLista } from "./lista.js";
import { activo, buscarCompleto } from "./completo.js";
import { hayOjo } from "./ojo.js";

// ---------- pestañas
const pestanas = [...document.querySelectorAll("[role=tab]")];
function ver(id, tocada) {
  const b = pestanas.find(x => x.dataset.ver === id) || pestanas[0], panel = $(b.dataset.ver);
  if (panel.hidden) callar();
  pestanas.forEach(x => { x.setAttribute("aria-selected", x === b); x.tabIndex = x === b ? 0 : -1; $(x.dataset.ver).hidden = x !== b; });
  // el lugar es el mismo para el canto y la foto: la tarjeta pasa de una pestaña a la otra
  panel.querySelector(".hueco")?.append($("lugar"));
  $("lugarTitulo").textContent = b.id === "t-foto" ? "¿Dónde la viste?" : "¿Dónde la oíste?";
  if (!tocada) return;
  history.replaceState(null, "", "#" + b.dataset.ver);
  const nav = document.querySelector("nav").parentElement.querySelector("main").offsetTop - 70;
  if (scrollY > nav) scrollTo(0, nav);
}
pestanas.forEach((b, i) => {
  b.onclick = () => ver(b.dataset.ver, true);
  b.onkeydown = e => {
    const n = { ArrowRight: (i + 1) % pestanas.length, ArrowLeft: (i + pestanas.length - 1) % pestanas.length, Home: 0, End: pestanas.length - 1 }[e.key];
    if (n === undefined) return;
    e.preventDefault(); pestanas[n].focus(); ver(pestanas[n].dataset.ver, true);
  };
});
addEventListener("hashchange", () => ver(location.hash.slice(1)));
$("irASonido").onclick = () => { ver("sonido", true); $("t-sonido").focus(); };
ver(location.hash.slice(1));
document.addEventListener("play", e => callar(e.target), true);      // suena una sola cosa a la vez

// ---------- el modelo de sonido se baja antes de que haga falta, si eso no le cuesta datos a la persona
async function adelantar(oido) {
  const red = navigator.connection, celular = matchMedia("(pointer:coarse)").matches;
  const gratis = !red?.saveData && (red?.type ? ["wifi", "ethernet"].includes(red.type) : !celular);
  if (gratis || await estaGuardado("oido")) {
    await asegurar("oido");
    // el del lugar es pequeño y casi siempre hace falta después
    if (gratis || await estaGuardado("lugar")) await pedir("abrir", { cual: "lugar" });
    return;
  }
  $("primeraTexto").textContent = await avisoDeBajada("oido", oido);
  $("primera").hidden = false;
  $("bajarYa").onclick = () => asegurar("oido");
  alAvanzar(a => { if (a.cual === "oido") $("primera").hidden = true; });
}

// ---------- arranque
function cambioElMotor() {
  const s = activo("sonido"), f = activo("foto");
  $("notaCompleto").textContent = "Es el modelo grande. Lo que mandes va a ese computador y de ahí no sale.";
  $("privado").textContent = s ? "Tu audio va al motor completo y no sale de ese computador." : "Tu audio no sale de este equipo.";
  volverAResponder(true);
  volverAMirar(true);
  return s || f;
}
try {
  const [total, oido, ojo] = await Promise.all([cargar(), traer("oido.json", null), hayOjo]);
  if (oido) $("lema").textContent = `${miles(vivas(oido).size)} aves del mundo, por ${ojo ? "canto o foto" : "su canto"}.`;
  iniciarFicha();
  iniciarLugar(total, () => { volverAResponder(); volverAMirar(); });
  iniciarSonido();
  await iniciarFoto();
  iniciarLista(total, oido, ojo);
  buscarCompleto(cambioElMotor);
  traerOtras();                                                    // desde ya, por si después no hay red
  if (oido) adelantar(oido).catch(e => console.warn(e));
  window.quienCanta = { listo: true, pedir, abrirModelo, estadoSonido, reconocer, encuadreActual };      // para las pruebas
} catch (e) {
  console.error(e);
  $("aviso").textContent = navigator.onLine === false ? "Sin conexión. Conéctate y recarga la página." : "La página no cargó completa. Revisa tu conexión y recárgala.";
}
