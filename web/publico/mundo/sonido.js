// La pestaña de sonido: grabar, subir o probar un canto, la línea de tiempo y las aves de la grabación.
import { $, el, ave, reloj, entero, cantos, calibracion, callar, numeroDe, enlace } from "./datos.js";
import { leerAudio, duracion, aWav, FILAS, MAX_S } from "./audio.js";
import { pedir } from "./motor.js";
import { asegurar } from "./descarga.js";
import { responder, momento, detectadas, cortes } from "./cuenta.js";
import { esperadas, hayLugar } from "./lugar.js";
import { pintarAvance, pintarRespuesta, vaciar } from "./respuesta.js";
import { activo, preguntar } from "./completo.js";

const MINIMO = 5, MAXIMO = 30, PESADO = 300e6, PACIENCIA = 1500;
let turno = 0, actual = null, url;

// ---------- mensajes
const decir = (t, detalle, boton) => $("aviso").replaceChildren(...(t ? [el("span", {}, t, detalle && el("small", { textContent: detalle }), boton)] : []));
function pastilla(texto, numero, alTocar) {
  const q = $("quien");
  q.hidden = !texto;
  if (!texto) return;
  q.replaceChildren(el("span", { textContent: texto }), ...(numero ? [el("span", { className: "num", textContent: numero })] : []));
  q.disabled = !alTocar;
  q.onclick = alTocar;
}
const espera = ms => new Promise(listo => setTimeout(listo, ms));
const suave = () => (matchMedia("(prefers-reduced-motion:reduce)").matches ? "auto" : "smooth");
const verLienzo = () => $("lienzo").scrollIntoView({ behavior: suave(), block: "nearest" });
// con un audio puesto la portada se recoge, y la bajada que ya iba en camino dejaba el dibujo y el nombre del ave debajo de las pestañas
const portadaQuieta = () => Promise.allSettled(document.querySelector(".portada").getAnimations({ subtree: true }).map(x => x.finished));
const bajarARespuesta = () => $("respuesta").scrollIntoView({ behavior: suave(), block: "start" });

// abierto: el lienzo oscuro del dibujo. Cerrado solo queda el mensaje sobre el verde
function limpiar(texto, abierto = false) {
  $("lienzo").classList.toggle("abierto", abierto);
  actual = null;
  callar();
  $("largo").style.width = "";
  $("pista").scrollLeft = 0;
  $("tramos").replaceChildren(); $("tiempos").replaceChildren();
  $("aguja").hidden = $("detectadas").hidden = $("parar").hidden = true;
  $("ejes").replaceChildren();
  const x = $("espectro").getContext("2d");
  x.clearRect(0, 0, x.canvas.width, x.canvas.height);
  pastilla("");
  vaciar($("respuesta"), "Aquí sale la respuesta.");
  decir(texto);
}
function noPude(titulo, detalle) { limpiar(); decir(titulo, detalle); marcar(); $("audio").hidden = true; }
// Vuelve al principio. Si el modelo venía bajando, sigue: servirá para el próximo canto
function cancelar() { turno++; noPude(INICIO); $("grabar").focus({ preventScroll: true }); }

// ---------- dibujo
// del verde del monte de noche al naranja del canto. Siempre más claro donde suena más fuerte
const PALETA = [[13, 36, 25], [17, 50, 37], [30, 80, 59], [92, 114, 66], [245, 160, 76], [255, 241, 208]];
const COLORES = Uint8ClampedArray.from({ length: 1024 }, (_, k) => {
  if (k % 4 === 3) return 255;
  const x = (k >> 2) / 255.01 * (PALETA.length - 1), i = x | 0;
  return PALETA[i][k % 4] + (PALETA[i + 1][k % 4] - PALETA[i][k % 4]) * (x - i);
});
function dibujar({ espectro, filas, columnas }) {
  const im = new ImageData(columnas, filas), c = el("canvas", { width: columnas, height: filas });
  for (let f = 0; f < filas; f++) for (let t = 0; t < columnas; t++) {
    const v = espectro[f * columnas + t] * 4;
    im.data.set(COLORES.subarray(v, v + 4), ((filas - 1 - f) * columnas + t) * 4);
  }
  c.getContext("2d").putImageData(im, 0, 0);
  const e = $("espectro"), x = e.getContext("2d");
  ajustarLienzo();
  x.imageSmoothingQuality = "high";
  x.drawImage(c, 0, 0, e.width, e.height);
}
function ajustarLienzo() {
  const e = $("espectro"), d = Math.min(devicePixelRatio || 1, 2);
  e.width = Math.min(e.clientWidth * d, 6000); e.height = e.clientHeight * d;
}
// En una pestaña oculta el lienzo mide cero: se dibuja otra vez al volver, y también si giran el celular
new ResizeObserver(() => { if (actual) dibujar(actual.dibujo); }).observe($("pista"));

// La aguja va con el audio. Lo que falta por sonar queda más oscuro.
function seguirAguja() {
  const a = $("audio"), g = $("aguja"), mio = turno, dura = actual?.dura;
  if (!dura) return;
  const paso = () => {
    if (mio !== turno) return;
    const x = Math.min(a.currentTime / dura, 1), p = $("pista"), ancho = $("largo").clientWidth;
    g.hidden = a.paused && !a.currentTime;                 // antes de sonar no oscurece nada
    g.style.left = x * 100 + "%";
    if (!a.paused && ancho > p.clientWidth && (x * ancho < p.scrollLeft || x * ancho > p.scrollLeft + p.clientWidth - 40)) p.scrollLeft = x * ancho - 60;
    if (a.ended) g.hidden = true; else if (!a.paused) requestAnimationFrame(paso);
  };
  paso();
}
function sonarDesde(s) { const a = $("audio"); a.currentTime = s; a.play().catch(() => {}); }

// ---------- línea de tiempo
// Cada ave lleva un número; las tres más seguras, además, un color. Así no depende solo del color.
const clase = n => (n <= 3 ? `c${n}` : "c0");
function pintarTramos(aves = []) {
  const { tramos, dura, momentos: lista, completo } = actual, orden = new Map(aves.map((x, k) => [x.i, k + 1])), foco = $("tramos").contains(document.activeElement) ? elegido : -1;
  // el último puede montarse sobre el anterior: cada uno se dibuja hasta la mitad del camino al siguiente
  const borde = k => (k <= 0 ? 0 : k >= tramos.length ? dura : (tramos[k - 1].fin + tramos[k].ini) / 2);
  $("tramos").replaceChildren(...tramos.map((t, k) => {
    const m = lista.find(m => Math.abs(m.ini - t.ini) < 0.01), n = m && orden.get(m.i);
    const oido = completo || t.logits, que = m ? `${m.duda ? "quizá " : ""}${ave(m.i).nombre}, ${entero(m.p)}` : oido ? "ningún ave clara" : "falta por oír";
    const b = el("button", { type: "button", className: m ? `${clase(n)}${m.duda ? " duda" : ""}` : oido ? "nada" : "falta", tabIndex: k === elegido ? 0 : -1,
      title: `${reloj(t.ini)} a ${reloj(t.fin)}: ${que}`, "aria-label": `${n ? `${n}. ` : ""}Oír de ${reloj(t.ini)} a ${reloj(t.fin)}: ${que}`, onclick: () => { elegir(k); sonarDesde(t.ini); } }, el("b", { textContent: n || "" }));
    b.style.left = borde(k) / dura * 100 + "%"; b.style.width = (borde(k + 1) - borde(k)) / dura * 100 + "%";
    return b;
  }));
  if (foco >= 0) $("tramos").children[foco].focus({ preventScroll: true });
}
// Con el teclado la línea es una sola parada: adentro se camina con las flechas.
let elegido = 0;
function elegir(k) {
  const b = [...$("tramos").children];
  if (!b[k]) return;
  b[elegido] && (b[elegido].tabIndex = -1);
  b[elegido = k].tabIndex = 0;
  b[k].focus();
}

// La lista de aves solo hace falta si hay varios tramos: con uno solo repite la respuesta.
function pintarDetectadas() {
  const { tramos, momentos: lista, oidos, fuertes, completo, parado } = actual, aves = detectadas(lista), n = tramos.length, faltan = !completo && oidos < n, cuantos = parado ? oidos : n;
  pintarTramos(aves);
  $("detectadas").hidden = n < 2;
  $("pararResto").hidden = !faltan || parado || oidos < fuertes.length;
  $("notaDetectadas").textContent = faltan ? (oidos < fuertes.length ? "Se van sumando mientras escucho." : `${parado ? "Paré" : "Voy"} en ${oidos} de ${n} tramos de 5 segundos.`)
    : aves.length ? "Toca un tramo de la línea de tiempo o un momento de esta lista para oírlo." : "En ningún tramo de 5 segundos se oye un ave con claridad.";
  $("listaAves").replaceChildren(...aves.map(({ i, veces, mejor }, k) => el("li", {},
    el("span", { className: `numero ${clase(k + 1)}`, textContent: k + 1 }),
    el("span", { className: "quienes" }, ave(i).nombre, el("small", { textContent: mejor.duda ? `Quizá suena en ${veces} de ${cuantos} tramos, ${entero(mejor.p)}` : `Suena en ${veces} de ${cuantos} tramos` })),
    el("button", { type: "button", className: "boton oir", onclick: () => sonarDesde(mejor.ini), "aria-label": `Oír el mejor momento de ${ave(i).nombre}, en ${reloj(mejor.ini)}` }, `▶ ${reloj(mejor.ini)}`))));
}
function ponerEjes() {
  const { dura, tramos } = actual, cada = [5, 10, 15, 30, 60].find(s => dura / s <= Math.max(6, tramos.length / 3)) || 60, marcas = [];
  for (let s = 0; s < dura - cada * 0.4; s += cada) { const m = el("span", { textContent: reloj(s) }); m.style.left = s / dura * 100 + "%"; marcas.push(m); }
  $("ejes").replaceChildren(el("span", { textContent: "Grave abajo, agudo arriba" }), el("span", { textContent: `Dura ${reloj(dura)}` }));
  return marcas;
}

// ---------- reconocer
async function reconocer(archivo, { sonar, ...origen } = {}) {
  const { dice, grabado } = origen, mio = ++turno, sigo = () => mio === turno, a = $("audio");
  const poner = cosa => { if (url) URL.revokeObjectURL(url); a.src = url = URL.createObjectURL(cosa); a.hidden = false; portadaQuieta().then(() => sigo() && verLienzo()); };
  limpiar("Leyendo el audio…", true);
  $("parar").hidden = false;
  verLienzo();      // el canto se escogió más abajo y la respuesta sale arriba
  let leido;
  try {
    if (!grabado) {
      if (archivo.size > PESADO) return noPude("Ese archivo es muy pesado", `Tiene ${Math.round(archivo.size / 1e6)} MB. Prueba con uno de menos de 300.`);
      const s = await duracion(archivo);
      if (s > MAX_S * 2) return sigo() && noPude(`Ese audio dura ${Math.round(s / 60)} minutos`, "El máximo es 5. Recorta el pedazo donde canta el ave y súbelo.");
    }
    leido = await leerAudio(archivo);
  } catch (e) {
    if (grabado && sigo()) { poner(archivo); return fallo(e, sigo, archivo, origen); }
    console.error(e);
    return sigo() && noPude("No pude leer ese archivo", "Prueba con un MP3, M4A o WAV, o con un video MP4.");
  }
  if (!sigo()) return;
  poner(grabado ? aWav(leido.x) : archivo);
  if (sonar) a.play().catch(() => {});
  try {
    const dura = leido.x.length / leido.de, cortado = leido.segundos > MAX_S + 1;
    const e = await pedir("escuchar", leido, [leido.x.buffer]);
    if (!sigo()) return;
    if (e.vacio) { limpiar("No se oye nada"); return pintarRespuesta($("respuesta"), { estado: "vacio" }, { repetir }); }
    decir("");
    actual = { archivo, origen, dice, cortado, dura, dibujo: e.dibujo, tramos: e.tramos, momentos: [], oidos: 0, bajito: e.pico < 0.01 };
    // en grabaciones largas cada tramo mide al menos lo que un dedo, y la línea se corre de lado. En las cortas manda el min-width del CSS
    $("largo").style.width = e.tramos.length * 44 + "px";
    dibujar(e.dibujo);
    $("tiempos").replaceChildren(...ponerEjes());
    elegido = 0;
    pintarTramos();
    seguirAguja();
    await (activo("sonido") ? conCompleto(sigo) : conNavegador(sigo));
  } catch (e) { fallo(e, sigo, archivo, origen); }
}
// Una falla nuestra no le puede costar a la persona su grabación: queda en el reproductor y se puede probar otra vez con ella
function fallo(e, sigo, archivo, origen) {
  if (!sigo()) return console.error(e);
  if (actual?.r) { console.error(e); actual.parado = true; return pintarDetectadas(); }      // ya respondió: solo faltaba la línea de tiempo
  if (e.clase === "sin_audio") return reconocer(archivo, origen);      // el trabajador arrancó de cero mientras llegaba el modelo: se le da otra vez
  console.error(e);
  limpiar();
  decir("Algo falló mientras escuchaba", "Tu audio sigue aquí.", el("button", { type: "button", className: "boton", textContent: "Probar otra vez", onclick: () => reconocer(archivo, origen) }));
}

async function conNavegador(sigo) {
  const yo = actual, sigue = () => sigo() && yo === actual;
  vaciar($("respuesta"), "Escuchando…");
  pastilla("Esperando el modelo…");
  esperadas().catch(() => {});                               // el modelo de lugar se va abriendo de una vez
  yo.modelo = (await asegurar("oido")).info;
  if (!sigo()) return;
  // primero los tramos con más canto, que son los que deciden. Después el resto, para la línea de tiempo
  yo.fuertes = [...yo.tramos].sort((p, q) => q.energia - p.energia).slice(0, yo.modelo.cuenta.ventanas);
  yo.pintado = performance.now();
  for (const t of new Set([...yo.fuertes, ...yo.tramos])) {
    const decide = yo.oidos < yo.fuertes.length;
    if (decide) pastilla(`Escuchando ${yo.oidos + 1} de ${yo.fuertes.length}`);
    t.logits = await pedir("tramo", { k: t.k });
    if (!sigue()) return;
    yo.oidos++;
    // El trabajador hace una cosa a la vez. Si el modelo de lugar viene bajando, entre tramo y tramo se le deja un rato libre:
    // sin eso la descarga casi no avanza. Y lo que no decide se oye después de la respuesta
    if (decide) await Promise.race([responderAhora().catch(e => fallo(e, sigo, yo.archivo, yo.origen)), espera(PACIENCIA)]);
    else { ponerMomentos([t]); pintarDetectadas(); }
    // tampoco se oye mientras la persona está en la foto: en un celular no caben los dos modelos y habría que cerrar el otro
    while (yo.oidos >= yo.fuertes.length && (yo.cuenta || !$("foto-panel").hidden) && sigue()) await espera(100);
    if (!sigue() || yo.parado) return;
  }
}

// Qué ave suena en cada tramo. Queda guardado en el tramo: uno nuevo no obliga a repetir los demás.
function ponerMomentos(tramos) {
  const yo = actual;
  for (const t of tramos) t.momento = momento(t, yo.modelo, yo.lugar, yo.modelo.cuenta);
  yo.momentos = yo.tramos.map(t => t.momento).filter(Boolean);
}

// La cuenta con lo que se ha oído. Se repite sin volver a oír nada cuando cambia el lugar o la fecha.
async function responderAhora() {
  const yo = actual;
  if (!yo?.fuertes || !yo.oidos) return;
  const mia = yo.cuenta = {}, lugar = await esperadas().catch(e => { console.error(e); return null; });
  if (yo !== actual || yo.cuenta !== mia) return;            // empezó otra grabación, o hay una cuenta más nueva
  yo.cuenta = null;
  const oidos = yo.fuertes.filter(t => t.logits), otroLugar = yo.lugar !== lugar;
  yo.lugar = lugar;
  ponerMomentos(yo.tramos.filter(t => t.logits && (otroLugar || t.momento === undefined)));
  const r = responder(oidos.map(t => t.logits), yo.modelo, lugar, yo.modelo.cuenta, { energia: oidos.map(t => t.energia) }), sinLugar = hayLugar() && !lugar;
  if (oidos.length === yo.fuertes.length) return mostrar(r, sinLugar);
  // Faltan tramos: si la espera se está sintiendo, se muestra cómo va. En un equipo rápido solo estorbaría
  pintarDetectadas();
  if (performance.now() - yo.pintado < PACIENCIA) return;
  yo.pintado = performance.now();
  pintarAvance($("respuesta"), r, { oidos: oidos.length, total: yo.fuertes.length, sinLugar });
}

async function conCompleto(sigo) {
  const yo = actual;
  vaciar($("respuesta"), "Escuchando con el motor completo…");
  pastilla("Escuchando…");
  try {
    const r = await preguntar("sonido", yo.archivo, yo.archivo.name || "grabacion");
    if (!sigo()) return;
    const seguro = cortes(calibracion.sonido, hayLugar()).umbral_ave;
    yo.momentos = r.momentos.map(m => ({ ...m, duda: m.p < seguro })); yo.completo = true;
    mostrar(r);
  } catch (e) {
    console.error(e);
    if (!sigo()) return;
    $("notaCompleto").textContent = "El motor completo no respondió. Sigo con el del navegador.";
    await conNavegador(sigo);
  }
}

const repetir = ["Grabar otra vez", () => { $("lienzo").scrollIntoView({ behavior: suave(), block: "center" }); $("grabar").focus({ preventScroll: true }); }];
function mostrar(r, sinLugar) {
  const yo = actual, nombre = { no_es_ave: "No parece un ave", no_la_conozco: "No la conozco", vacio: "No se oye nada" }[r.estado];
  yo.r = r;
  $("parar").hidden = true;
  pintarRespuesta($("respuesta"), r, { dice: yo.dice, bajito: yo.bajito, sinLugar, cortado: yo.cortado, repetir });
  pintarDetectadas();
  if (nombre) pastilla(nombre, "", bajarARespuesta);
  else pastilla(r.estado === "quiza" ? `Quizá: ${ave(r.lista[0].i).nombre}` : ave(r.lista[0].i).nombre, entero(r.lista[0].p), bajarARespuesta);
}

// Cambió el lugar, la fecha o el motor.
export function volverAResponder(otroMotor) {
  if (!actual) return;
  if (otroMotor || activo("sonido")) reconocer(actual.archivo, actual.origen); else responderAhora();
}

// ---------- grabar
let grabando = null, ocupado = false;
// Mientras dan el permiso o se cierra el archivo, el botón no hace nada. Con `disabled` perdería el foco del teclado
function ocupar(si) { ocupado = si; $("grabar").setAttribute("aria-disabled", si); }
async function grabar() {
  if (grabando) return grabando.parar();
  if (ocupado) return;
  if (!navigator.mediaDevices || !window.MediaRecorder) return noPude("Aquí no puedo usar el micrófono", isSecureContext ? "Este navegador no deja grabar. Sube un audio." : "Para grabar, abre la página por https. También puedes subir un audio.");
  let flujo, g, ctx, oye;
  ocupar(true);
  try { flujo = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false } }); }
  catch (e) {
    turno++;
    if (/NotFound|Overconstrained/.test(e.name)) return noPude("No encuentro un micrófono", "Conecta uno o sube un audio.");
    if (/NotReadable|Abort/.test(e.name)) return noPude("El micrófono está ocupado", "Cierra la otra aplicación que lo usa y prueba otra vez.");
    return noPude("No tengo permiso para usar el micrófono", "Permítelo en el candado de la barra de direcciones. También puedes subir un audio.");
  } finally { ocupar(false); }

  turno++; marcar(); limpiar("", true); $("audio").hidden = true;
  try {
    g = new MediaRecorder(flujo, { audioBitsPerSecond: 160000 }); ctx = new AudioContext(); oye = ctx.createAnalyser();
    oye.fftSize = 2048; oye.smoothingTimeConstant = 0; oye.minDecibels = -95; oye.maxDecibels = -42;
    ctx.createMediaStreamSource(flujo).connect(oye);
    g.start(1000);
  } catch (e) {
    console.error(e);
    flujo.getTracks().forEach(t => t.stop());                // que no quede el micrófono abierto
    ctx?.close();
    return noPude("No pude empezar a grabar", "Prueba otra vez o sube un audio.");
  }
  asegurar("oido").catch(() => {});                          // se va bajando mientras graba
  const partes = [], b = $("grabar");
  let inicio = 0, guardar = true, reja;
  const van = () => (inicio ? (performance.now() - inicio) / 1000 : 0);
  // Los botones vuelven a su sitio al tocar: el navegador a veces se demora en cerrar el archivo
  const soltar = () => {
    if (grabando !== esta) return;
    grabando = null;
    clearInterval(reja); ctx.close();
    b.textContent = "Grabar el canto"; b.classList.remove("graba"); b.removeAttribute("aria-disabled");
    $("cuenta").hidden = $("cancelar").hidden = true; $("otros").hidden = false;
  };
  const parar = () => {
    if (van() < MINIMO || g.state === "inactive") return;
    soltar(); decir("Un momento…");
    ocupar(true);
    g.stop();
  };
  g.onstart = () => { inicio = performance.now(); };         // la cuenta arranca cuando de verdad está grabando
  g.ondataavailable = e => partes.push(e.data);
  g.onstop = () => {
    flujo.getTracks().forEach(t => t.stop());
    if (!guardar) return;
    ocupar(false);
    soltar();                                                // por si paró sola: se desconectó el micrófono
    if (partes.length) reconocer(new File(partes, "grabacion." + (/mp4/.test(g.mimeType) ? "m4a" : "webm"), { type: g.mimeType }), { grabado: true });
    else limpiar(INICIO);
  };
  const esta = grabando = { parar };
  $("cancelar").onclick = () => { guardar = false; soltar(); cancelar(); if (g.state !== "inactive") g.stop(); };
  $("cuenta").hidden = $("cancelar").hidden = false; $("otros").hidden = true;
  $("ejes").replaceChildren(el("span", { textContent: "Acerca el micrófono al ave y no hables." }));
  b.classList.add("graba");

  // el canto se va dibujando mientras suena, de izquierda a derecha hasta los 30 segundos
  const bandas = new Uint8Array(oye.frequencyBinCount), columna = el("canvas", { width: 1, height: FILAS }), cx = columna.getContext("2d"), im = cx.createImageData(1, FILAS);
  const mel = f => 2595 * Math.log10(1 + f / 700), aHertz = m => 700 * (10 ** (m / 2595) - 1), paso = ctx.sampleRate / oye.fftSize;
  const filas = Array.from({ length: FILAS }, (_, f) => Math.min(bandas.length - 1, Math.round(aHertz(mel(150) + (mel(15000) - mel(150)) * f / FILAS) / paso)));
  ajustarLienzo();
  const e = $("espectro"), x = e.getContext("2d");
  let antes = 0;
  const quieto = suave() === "auto";                         // quien pide menos movimiento no ve crecer el botón con el sonido
  const cuadro = () => {
    if (grabando !== esta) return;
    const s = Math.min(van(), MAXIMO), ahora = s / MAXIMO * e.width;
    oye.getByteFrequencyData(bandas);
    if (!quieto) b.style.setProperty("--nivel", (Math.max(...filas.map(k => bandas[k])) / 255).toFixed(2));
    for (let f = 0; f < FILAS; f++) im.data.set(COLORES.subarray(bandas[filas[f]] * 4, bandas[filas[f]] * 4 + 4), (FILAS - 1 - f) * 4);
    cx.putImageData(im, 0, 0);
    x.drawImage(columna, 0, 0, 1, FILAS, antes, 0, Math.max(1, ahora - antes + 0.5), e.height);
    antes = ahora;
    requestAnimationFrame(cuadro);
  };
  cuadro();
  const contar = () => {
    const s = van(), falta = Math.ceil(MINIMO - s);
    $("cuentaSegundos").textContent = reloj(Math.min(s, MAXIMO));
    b.style.setProperty("--van", Math.min(s / MAXIMO, 1).toFixed(3));
    b.textContent = falta > 0 ? `Espera ${falta} s` : "Parar y reconocer";
    if (falta > 0) b.setAttribute("aria-disabled", "true"); else b.removeAttribute("aria-disabled");
    if (s >= MAXIMO) parar();
  };
  contar();
  reja = setInterval(contar, 200);
}

// ---------- cantos de ejemplo
const marcar = b => document.querySelectorAll("#cantos button").forEach(x => x.setAttribute("aria-pressed", x === b));
const INICIO = "Graba un canto y te digo quién canta.";
let pedido = 0;
async function traerCanto(c, k, b) {
  if (grabando) return;
  const mio = ++pedido, antes = turno, nota = $("notaCantos");
  nota.textContent = "Trayendo el canto…";
  const trajo = await fetch(c.archivo).then(r => (r.ok ? r.blob() : null)).catch(() => null);
  if (mio !== pedido) return;                                // ya tocó otro
  nota.textContent = trajo ? "" : "No pude traer ese canto. Revisa tu conexión y prueba otra vez.";
  if (!trajo || grabando || turno !== antes) return;         // si mientras llegaba grabó o subió algo, eso va primero
  marcar(b);
  const i = numeroDe(c.especie);
  reconocer(new File([trajo], `canto${k + 1}.mp3`, { type: "audio/mpeg" }), { sonar: true, dice: i < 0 ? c.especie : ave(i).nombre });
}
export function iniciarSonido() {
  limpiar(INICIO);
  $("grabar").disabled = $("archivo").disabled = false;      // antes de esto no hay quien responda
  $("grabar").onclick = grabar;
  $("parar").onclick = cancelar;
  $("pararResto").onclick = () => { actual.parado = true; pintarDetectadas(); $("notaDetectadas").focus({ preventScroll: true }); };
  $("archivo").onchange = e => { const f = e.target.files[0]; e.target.value = ""; if (f) { marcar(); reconocer(f); } };
  $("tramos").onkeydown = e => {
    const k = { ArrowRight: elegido + 1, ArrowLeft: elegido - 1, Home: 0, End: $("tramos").childElementCount - 1 }[e.key];
    if (k !== undefined) { e.preventDefault(); elegir(k); }
  };
  $("dibujo").onclick = e => { if (actual) sonarDesde((e.clientX - $("dibujo").getBoundingClientRect().left) / $("dibujo").clientWidth * actual.dura); };
  $("audio").onplay = seguirAguja;
  $("audio").onseeked = seguirAguja;
  $("cantos").hidden = !cantos.length;
  $("cantos").querySelector(".fila").append(...cantos.map((c, k) => {
    const b = el("button", { type: "button", textContent: c.lugar, "aria-pressed": "false" });
    b.onclick = () => traerCanto(c, k, b);
    return b;
  }));
  $("creditosCantos").append(...cantos.map(c => el("p", {}, `${c.lugar}: ${c.autor}, `, enlace(c.id, c.url), ", ", enlace("licencia Creative Commons", c.licencia), ". Recortado a 20 segundos.")));
}
export const estadoSonido = () => actual;
export { reconocer };
