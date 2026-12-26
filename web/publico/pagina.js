import { Modelo, leerAudio, FORMA } from "./modelo.js";

const $ = id => document.getElementById(id);
const el = (t, p = {}, ...h) => { const e = Object.assign(document.createElement(t), p); e.append(...h); return e; };
const pct = v => (v * 100).toFixed(1).replace(".", ",") + " %";
const entero = v => Math.round(v * 100) + " %";
const mayus = t => t[0].toUpperCase() + t.slice(1);
const enlace = (texto, href) => el("a", { href, textContent: texto, target: "_blank", rel: "noopener" });
const licencia = u => {
  const m = u.match(/(licenses|publicdomain)\/([a-z-]+)\/([\d.]+)/);
  return !m ? u : m[2] === "zero" ? "CC0" : `CC ${m[2].toUpperCase()} ${m[3]}`;
};
let modelo, turno = 0, url;

// ---------- espectrograma
const PALETA = [[10, 8, 7], [38, 20, 46], [104, 32, 74], [184, 60, 58], [242, 140, 72], [255, 238, 200]];
function color(v) {
  const x = Math.min(Math.max(v, 0), 0.9999) * (PALETA.length - 1), i = x | 0, f = x - i;
  return PALETA[i].map((c, k) => c + (PALETA[i + 1][k] - c) * f);
}
function dibujar(mel) {
  const { BANDAS, MARCOS } = FORMA, im = new ImageData(MARCOS, BANDAS);
  let max = -Infinity;
  for (const v of mel) if (v > max) max = v;
  for (let b = 0; b < BANDAS; b++) for (let t = 0; t < MARCOS; t++) {
    const [r, g, a] = color((mel[b * MARCOS + t] - max + 62) / 62), i = ((BANDAS - 1 - b) * MARCOS + t) * 4;
    im.data.set([r, g, a, 255], i);
  }
  const c = el("canvas", { width: MARCOS, height: BANDAS });
  c.getContext("2d").putImageData(im, 0, 0);
  const x = $("espectro").getContext("2d");
  x.imageSmoothingQuality = "high";
  x.drawImage(c, 0, 0, $("espectro").width, $("espectro").height);
}
function aguja(inicio) {
  const a = $("audio"), mia = turno;
  const paso = () => {
    if (mia !== turno) return;
    const f = (a.currentTime - inicio) / 5;
    $("aguja").hidden = a.paused || f < 0 || f > 1;
    $("aguja").style.left = f * 100 + "%";
    requestAnimationFrame(paso);
  };
  paso();
}

// ---------- respuesta
function carta(r) {
  const caja = $("respuesta"), { aves, umbral } = modelo.datos;
  const nombre = e => (e === "sin_ave" ? "sin ave" : aves[e].comun);
  const opciones = el("ol", { className: "opciones" }, ...r.lista.slice(0, 3).map(([e, p]) => {
    const barra = el("b"); barra.style.width = p * 100 + "%";
    return el("li", {}, el("span", { textContent: mayus(nombre(e)) }), el("span", { className: "num", textContent: entero(p) }), el("i", {}, barra));
  }));
  const texto = el("div");
  const c = el("div", { className: "carta entra" });
  if (r.estado === "ave") {
    const [e, p] = r.lista[0], a = aves[e];
    c.append(el("figure", {}, el("img", { src: a.foto, alt: `Foto de ${a.comun}` }),
      el("figcaption", {}, "Foto: ", enlace(a.credito, a.url))));
    texto.append(el("h2", { textContent: mayus(a.comun) }), el("p", { className: "cientifico", textContent: e }));
    if (["VU", "EN", "CR"].includes(a.uicn) && p >= 0.6) texto.append(el("div", { className: "alerta" },
      el("strong", { textContent: `Posible especie amenazada: ${{ VU: "vulnerable", EN: "en peligro", CR: "en peligro crítico" }[a.uicn]}` }),
      el("p", {}, "No reproduzcas su canto para atraerla ni publiques el lugar exacto. ", enlace("Ver su ficha en la UICN", a.fuente_uicn))));
    texto.append(opciones, el("ul", { className: "datos" }, ...a.datos.map(d => el("li", {}, d.texto + " ", enlace("Fuente", d.fuente)))));
  } else {
    c.style.gridTemplateColumns = "1fr";
    texto.append(el("h2", { textContent: r.estado === "sin_ave" ? "No oigo ningún ave" : "No la conozco" }),
      el("p", { className: "corta", textContent: r.estado === "sin_ave" ? "Suena más a ruido de fondo. Acércate un poco y graba otra vez."
        : `Ninguna de mis 23 aves llega al ${entero(umbral)} de confianza. Puede ser otra especie o un audio difícil.` }),
      el("p", { className: "nota", textContent: "Lo que más se le parece:" }), opciones);
  }
  c.append(texto);
  caja.replaceChildren(c);
  // El nombre también aparece sobre el espectrograma, para verlo en el celular sin bajar.
  const q = $("quien");
  q.replaceChildren(...(r.estado === "ave" ? [el("span", { textContent: mayus(nombre(r.lista[0][0])) }), el("span", { className: "num", textContent: entero(r.lista[0][1]) })]
    : [el("span", { textContent: r.estado === "sin_ave" ? "No oigo ningún ave" : "No la conozco" })]));
  q.classList.remove("entra"); q.hidden = false; void q.offsetWidth; q.classList.add("entra");
  // La entrada se ve una sola vez: sin esto se repite cada vez que se vuelve a la pestaña.
  setTimeout(() => { c.classList.remove("entra"); if (caja.firstChild === c) q.classList.remove("entra"); }, 2400);
}
$("quien").onclick = () => $("respuesta").scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion:reduce)").matches ? "auto" : "smooth", block: "start" });

async function oir(datos, tipo, alFinal) {
  const mio = ++turno;
  vacia("Escuchando…");
  $("aviso").textContent = "Escuchando…";
  try {
    if (url) URL.revokeObjectURL(url);
    url = URL.createObjectURL(new Blob([datos], { type: tipo }));
    const a = $("audio");
    a.src = url; a.hidden = false;
    a.play().catch(() => {});
    const r = await modelo.predecir(await leerAudio(datos.slice(0)));
    if (mio !== turno) return;
    if (r.vacio) { $("aviso").textContent = "El audio está en silencio o es muy corto. Prueba con otro."; vacia("No hay nada que reconocer en ese audio."); return; }
    $("aviso").textContent = "";
    dibujar(r.mel);
    if (r.inicio) a.currentTime = r.inicio;
    aguja(r.inicio);
    if (alFinal) await alFinal();
    if (mio !== turno) return;
    carta(r);
    return r;
  } catch (e) {
    console.error(e);
    if (mio === turno) { $("aviso").textContent = "No pude leer ese audio. Prueba con un MP3 o un WAV."; vacia("Sube otro audio o elige un canto."); }
  }
}
const vacia = t => ($("quien").hidden = true, $("respuesta").replaceChildren(el("div", { className: "vacia" }, el("p", { textContent: t }))));
const marcar = b => document.querySelectorAll("#cantos button").forEach(x => x.setAttribute("aria-pressed", x === b));

// ---------- foto
let urlFoto;
async function mirar(f) {
  $("notaFoto").textContent = "Mirando la foto. La primera vez tarda un poco más.";
  $("respuestaFoto").replaceChildren(el("div", { className: "vacia" }, el("p", { textContent: "Mirando…" })));
  try {
    const r = await modelo.predecirFoto(f), { aves, fotos } = modelo.datos, [e, p] = r.lista[0];
    if (urlFoto) URL.revokeObjectURL(urlFoto);
    urlFoto = URL.createObjectURL(f);
    $("respuestaFoto").replaceChildren(el("div", { className: "hechos entra" }, el("img", { src: urlFoto, alt: "Tu foto" }), el("div", {},
      el("h3", { textContent: r.estado === "ave" ? mayus(aves[e].comun) : "No la conozco" }),
      el("p", { className: "cientifico", textContent: r.estado === "ave" ? e : "Lo que más se le parece:" }),
      el("ol", { className: "opciones" }, ...r.lista.slice(0, 3).map(([n, q]) => {
        const b = el("b"); b.style.width = q * 100 + "%";
        return el("li", {}, el("span", { textContent: mayus(aves[n].comun) }), el("span", { className: "num", textContent: entero(q) }), el("i", {}, b));
      })))));
    const h = $("respuestaFoto").firstChild;
    setTimeout(() => h.classList.remove("entra"), 2400);
    $("notaFoto").textContent = `En su examen, este modelo acertó ${pct(fotos.examen.top1)} de ${fotos.examen.n} fotos. Puede equivocarse.`;
  } catch (x) { console.error(x); $("notaFoto").textContent = "No pude leer esa foto. Prueba con un JPG o un PNG."; $("respuestaFoto").replaceChildren(el("div", { className: "vacia" }, el("p", { textContent: "Prueba con otra foto." }))); }
}

// ---------- grabar
async function grabar() {
  const b = $("grabar");
  let flujo;
  try {
    flujo = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false } });
  } catch { $("aviso").textContent = "No tengo permiso para usar el micrófono. Puedes subir un audio."; return; }
  turno++; $("audio").pause(); marcar(); vacia("Grabando…");
  const g = new MediaRecorder(flujo), partes = [];
  g.ondataavailable = e => partes.push(e.data);
  g.onstop = async () => {
    flujo.getTracks().forEach(t => t.stop());
    b.disabled = false; b.classList.remove("graba"); b.textContent = "Grabar 8 segundos";
    const todo = new Blob(partes, { type: g.mimeType });
    oir(await todo.arrayBuffer(), g.mimeType);
  };
  g.start(); b.disabled = true; b.classList.add("graba");
  for (let s = 8; s > 0; s--) {
    b.textContent = `Grabando, ${s} s`; $("aviso").textContent = "Acerca el micrófono al ave y no hables.";
    await new Promise(r => setTimeout(r, 1000));
  }
  g.stop();
}

// ---------- secciones
function grafica({ con, sin, final }) {
  const s = document.querySelector(".hallazgo");
  if (!con || !sin) { s.hidden = true; return; }
  const W = 620, H = 380, I = 48, D = 118, A = 24, B = 62, x = i => I + i * (W - I - D) / (con.length - 1), y = v => A + (1 - v) * (H - A - B);
  const linea = (d, c) => `<polyline fill="none" stroke="${c}" stroke-width="4" stroke-linejoin="round" points="${d.map((p, i) => `${x(i)},${y(p[1])}`).join(" ")}"/>` + d.map((p, i) => `<circle cx="${x(i)}" cy="${y(p[1])}" r="5" fill="${c}"/>`).join("");
  const fin = (d, c, t) => `<text x="${x(d.length - 1) + 14}" y="${y(d.at(-1)[1]) - 2}" fill="${c}" font-weight="700" font-size="22">${entero(d.at(-1)[1])}</text><text x="${x(d.length - 1) + 14}" y="${y(d.at(-1)[1]) + 18}" fill="${c}">${t}</text>`;
  $("grafica").innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Con el ruido más fuerte, el modelo que entrenó con ruido acierta ${entero(con.at(-1)[1])} y el otro ${entero(sin.at(-1)[1])}">
  ${[0, .25, .5, .75, 1].map(v => `<line x1="${I}" x2="${W - D}" y1="${y(v)}" y2="${y(v)}" stroke="#D9CFBC"/><text x="${I - 8}" y="${y(v) + 5}" text-anchor="end" fill="#5B5547">${v * 100}</text>`).join("")}
  ${linea(sin, "#A8452F")}${linea(con, "#1F4D3A")}${fin(con, "#1F4D3A", "con ruido")}${fin(sin, "#A8452F", "sin ruido")}
  <text x="${I}" y="${H - 32}" fill="#5B5547">sin ruido</text><text x="${W - D}" y="${H - 32}" text-anchor="end" fill="#5B5547">ruido más fuerte que el canto</text>
  <text x="${I}" y="${H - 8}" fill="#5B5547">Porcentaje de aciertos a la primera</text></svg>`;
  $("duelo").replaceChildren(
    el("p", { className: "gana" }, el("strong", { className: "num", textContent: entero(con.at(-1)[1]) }), "entrenó con ruido"),
    el("p", { className: "pierde" }, el("strong", { className: "num", textContent: entero(sin.at(-1)[1]) }), "entrenó sin ruido"));
  $("pieDuelo").textContent = "Aciertos a la primera, con el ruido más fuerte que el canto.";
  $("notaRuido").textContent = "Medido con 244 grabaciones de validación, de personas que los modelos nunca oyeron. Los dos aprendieron con los mismos audios: solo cambia el ruido. En el examen, sin ruido añadido, también ganó el que oyó ruido: 75,7 % contra 67,4 %."
    + (final ? ` El modelo de esta página aprendió además con el doble de cantos y, con el ruido más fuerte, acierta ${entero(final.at(-1)[1])}.` : "");
}
function cifras(r, d) {
  const n = { valida: ["Validación", "Con ella escogimos el modelo"], examen: ["Examen", "Se miró una sola vez"], calle: ["La calle", "Celulares en Bogotá, iNaturalist"] };
  const filas = Object.keys(n).filter(k => r[k]);
  if (!filas.length) { $("cifras").hidden = true; return; }
  const g = el("div", { className: "pruebas" });
  for (const k of filas) g.append(el("div", { className: "prueba" }, el("h3", { textContent: n[k][0] }), el("p", { className: "valor", textContent: entero(r[k].top1) }), el("p", { textContent: `${n[k][1]}. ${r[k].n} grabaciones.` })));
  const t = el("table"), cab = el("tr");
  ["Prueba", "Grabaciones", "Acierta a la primera", "Está entre las 3 primeras"].forEach(x => cab.append(el("th", { textContent: x, scope: "col" })));
  t.append(cab);
  for (const k of filas) t.append(el("tr", {}, el("td", {}, n[k][0], el("small", { textContent: n[k][1] })), el("td", { textContent: r[k].n }),
    el("td", {}, pct(r[k].top1), el("small", { textContent: `entre ${pct(r[k].top1_min)} y ${pct(r[k].top1_max)}` })), el("td", { textContent: pct(r[k].top3) })));
  $("cifras").append(el("h2", { textContent: "Del laboratorio a la calle" }), g, t,
    el("p", { className: "nota", textContent: `Cifras solo de aves, una respuesta por grabación. El margen es del 95 %. Los datos: ${d.grabaciones.toLocaleString("es-CO")} cantos de Xeno-canto, grabados por ${d.personas} personas.` }));
}
function aves(d) {
  const orden = Object.entries(d.aves).sort((a, b) => a[1].comun.localeCompare(b[1].comun, "es"));
  $("aves").append(...orden.map(([e, a]) => el("li", {}, el("img", { src: a.foto, alt: "", loading: "lazy" }), el("strong", { textContent: mayus(a.comun) }),
    el("span", { textContent: e }), ...(["VU", "EN", "CR"].includes(a.uicn) ? [el("em", { textContent: { VU: "Vulnerable", EN: "En peligro", CR: "En peligro crítico" }[a.uicn] })] : []))));
  $("creditos").append(...d.cantos.map((c, i) => el("p", {}, `Canto ${i + 1}: ${c.autor}, `, enlace(c.id, c.url), `, ${licencia(c.licencia)}. Recortado a 20 segundos.`)),
    ...orden.map(([, a]) => el("p", {}, `${mayus(a.comun)}: `, enlace(a.credito, a.url))),
    el("p", {}, "Ruido de fondo: ESC-50, de K. J. Piczak, CC BY-NC."), el("p", {}, enlace("Lista completa de autores", "https://github.com/jmp2444/Pajaros/blob/main/CREDITOS.md")));
}

// ---------- pestañas
const pestanas = [...document.querySelectorAll("[role=tab]")];
function ver(id, mover) {
  const b = pestanas.find(x => x.dataset.ver === id) || pestanas[0];
  pestanas.forEach(x => { const si = x === b; x.setAttribute("aria-selected", si); x.tabIndex = si ? 0 : -1; $(x.dataset.ver).hidden = !si; });
  if (b.dataset.ver !== "sonido") $("audio").pause();
  if (mover) { history.replaceState(null, "", location.pathname + "#" + b.dataset.ver); if (scrollY > document.querySelector("nav").offsetTop) scrollTo(0, document.querySelector("nav").offsetTop); }
}
pestanas.forEach((b, i) => {
  b.onclick = () => ver(b.dataset.ver, true);
  b.onkeydown = e => { const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (d) { const n = pestanas.at((i + d) % pestanas.length); n.focus(); ver(n.dataset.ver, true); } };
});
addEventListener("hashchange", () => ver(location.hash.slice(1)));
ver(location.hash.slice(1));

// ---------- arranque
try {
  modelo = await Modelo.abrir(f => { $("aviso").textContent = `Preparando el modelo, ${Math.round(f * 100)} %`; });
  const d = modelo.datos;
  $("cantos").querySelector(".fila").append(...d.cantos.map((c, i) => {
    const b = el("button", { type: "button", textContent: `Canto ${i + 1}` });
    b.setAttribute("aria-pressed", "false");
    b.onclick = async () => { marcar(b); const r = await fetch(c.archivo); oir(await r.arrayBuffer(), "audio/mpeg", () => {
      vacia("¿Cuál crees que es?");                      // unos segundos para adivinar antes de la respuesta
      return new Promise(s => setTimeout(s, 4000));
    }); };
    return b;
  }));
  grafica(d.ruido); cifras(d.resultados, d); aves(d);
  $("historia").append(...d.historia.map(h => { const s = el("section"); s.append(el("h2", { textContent: h.titulo })); const c = el("div"); c.innerHTML = h.html; s.append(c); return s; }));
  $("cantos").disabled = $("archivo").disabled = false;
  $("foto").disabled = false;
  $("subirFoto").removeAttribute("aria-disabled");
  $("foto").onchange = e => { const f = e.target.files[0]; if (f) mirar(f); e.target.value = ""; };
  $("subir").removeAttribute("aria-disabled");
  $("grabar").disabled = !(navigator.mediaDevices && window.MediaRecorder);
  $("grabar").onclick = grabar;
  $("archivo").onchange = async e => { const f = e.target.files[0]; if (f) { marcar(); oir(await f.arrayBuffer(), f.type); } e.target.value = ""; };
  $("aviso").textContent = "Listo. Elige un canto, graba uno o sube el tuyo.";
  window.quienCanta = { modelo, leerAudio };
} catch (e) {
  console.error(e);
  $("aviso").textContent = "El modelo no cargó. Revisa tu conexión y recarga la página.";
}
