// Lo que llega tarde no pisa lo que la persona escogió después, y una falla nuestra no le cuesta su grabación.
const { ok, lanzar, abrir, foto, respuesta, FINAL, subirFoto, servir, falso, EJEMPLO } = require("./comun.cjs");
const texto = (p, donde) => p.locator(donde).innerText().then(t => t.replace(/\s+/g, " ").trim());

// Demora lo que la página le pide al trabajador ({ tramo: 500 }) o lo tumba la próxima vez, como sin memoria ({ tramo: "cae" })
const ESTORBAR = () => {
  const manda = Worker.prototype.postMessage;
  window.estorbo = {};
  Worker.prototype.postMessage = function (m, x) {
    const e = estorbo[m.que];
    if (e === "cae") { delete estorbo[m.que]; setTimeout(() => this.dispatchEvent(new ErrorEvent("error", { message: "sin memoria", cancelable: true })), 50); }
    else if (e) setTimeout(() => manda.call(this, m, x), e); else manda.call(this, m, x);
  };
};

async function grabacion(b, s) {
  const p = await abrir(b, s, { ancho: 390, contexto: { permissions: ["microphone"] }, antes: p => p.addInitScript(ESTORBAR) });
  const grabar = async () => {
    await p.focus("#grabar"); await p.keyboard.press("Enter");
    await p.waitForFunction(() => document.querySelector("#grabar").textContent === "Parar y reconocer", null, { timeout: 15000 });
    await p.keyboard.press("Enter");
  };
  const estorba = e => p.evaluate(e => { Object.assign(estorbo, e); document.querySelector("#respuesta").classList.remove("llena"); }, e);
  const audio = () => p.evaluate(() => { const a = document.querySelector("#audio"); return !a.hidden && a.duration; });
  const fallo = () => p.waitForFunction(() => /Algo falló/.test(document.querySelector("#aviso").textContent), null, { timeout: 60000 });

  await p.evaluate(() => quienCanta.abrirModelo("oido"));
  await estorba({ tramo: "cae" });
  await grabar();
  ok(await p.evaluate(() => document.activeElement.id) === "grabar", "con el teclado, el foco sigue en Grabar al empezar y al parar");
  await fallo();
  ok(await audio() > 4, "si se cae mientras escucha, la grabación sigue ahí", await texto(p, "#aviso"));
  await foto(p, "fallo_con_grabacion_390", false);
  await p.click("#aviso button");
  ok(/Zonotrichia capensis/.test(await respuesta(p)), "y Probar otra vez la reconoce");

  // se cae abriendo el modelo, cuando ya tenía el audio: al tocar Reintentar el trabajador es otro y hay que dárselo de nuevo
  await p.evaluate(() => import("/mundo/motor.js").then(m => { estorbo.guardado = "cae"; return m.pedir("guardado", { cual: "oido" }).catch(() => 0); }));
  await estorba({ abrir: "cae" });
  await p.setInputFiles("#archivo", falso("microfono.wav"));
  await p.waitForSelector("#bajada.falla", { timeout: 60000 });
  await p.click("#reintentar");
  ok(/Zonotrichia capensis/.test(await respuesta(p)) && await audio() > 4, "si se cae abriendo el modelo, Reintentar sigue con el mismo audio");

  // ya respondió y solo faltaba la línea de tiempo: la respuesta se queda
  await p.setInputFiles("#archivo", falso("largo.mp3"));
  await p.waitForSelector("#respuesta" + FINAL, { timeout: 120000 });
  const antes = await texto(p, "#respuesta h2");
  await p.evaluate(() => { estorbo.tramo = "cae"; });
  await p.waitForFunction(() => /^Paré en/.test(document.querySelector("#notaDetectadas").textContent), null, { timeout: 20000 });
  ok(await texto(p, "#respuesta h2") === antes, "si se cae después de responder, la respuesta se queda", await texto(p, "#notaDetectadas"));
  await p.context().close();

  // empezar a grabar falla: el micrófono no queda abierto
  const q = await abrir(b, s, { ancho: 390, contexto: { permissions: ["microphone"] }, antes: p => p.addInitScript(() => {
    const pide = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
    navigator.mediaDevices.getUserMedia = async c => (window.flujo = await pide(c));
    window.MediaRecorder = class { constructor() { throw new DOMException("no", "NotSupportedError"); } };
  }) });
  await q.click("#grabar");
  await q.waitForFunction(() => /No pude empezar/.test(document.querySelector("#aviso").textContent), null, { timeout: 10000 });
  ok(await q.evaluate(() => flujo.getTracks().every(t => t.readyState === "ended")) && await q.locator("#grabar").isEnabled(), "si no puede empezar a grabar, lo dice y suelta el micrófono", await texto(q, "#aviso"));
  await q.context().close();
}

async function ejemplosYLugar(b, s) {
  const p = await abrir(b, s, { ancho: 390, contexto: { permissions: ["microphone"], serviceWorkers: "block" }, antes: p => p.addInitScript(() => {
    navigator.geolocation.getCurrentPosition = (si, no) => { window.gps = { si, no }; };
  }) });
  const frenos = {}, boton = k => `#cantos .fila button:nth-child(${k})`, llega = () => p.evaluate(() => gps.si({ coords: { latitude: 4.65, longitude: -74.06 } }));
  await p.route("**/cantos/*.mp3", async r => { const f = frenos[/(\w+)\.mp3/.exec(r.request().url())[1]]; if (f > 0) await new Promise(l => setTimeout(l, f)); await (f === "corta" ? r.abort() : r.continue()); });
  const archivos = await p.evaluate(async () => (await import("/mundo/datos.js")).cantos.map(c => /(\w+)\.mp3/.exec(c.archivo)[1]));

  // el GPS contesta cuando ya escogió otra cosa
  for (const [quien, hace, queda] of [["un lugar", () => p.selectOption("#sitio", { label: "Boyacá" }), /^Boyacá/], ["No sé", () => p.click("#nose"), /^Sin lugar/]]) {
    await p.click("#ubicacion"); await hace(); await llega();
    ok(queda.test(await texto(p, "#lugarTexto")), `si escoge ${quien} mientras busca la ubicación, eso queda`, await texto(p, "#lugarTexto"));
    await p.click("#cambiarLugar");
  }
  await p.click("#ubicacion"); await llega();
  ok(/^Cerca de Bogotá/.test(await texto(p, "#lugarTexto")), "y si no escoge nada, queda la ubicación");

  // dos cantos de ejemplo seguidos, llegue primero el que llegue
  const dice = await p.evaluate(async () => { const { cantos, ave, numeroDe } = await import("/mundo/datos.js"); return cantos.slice(0, 2).map(c => ave(numeroDe(c.especie)).nombre); });
  for (const [uno, dos] of [[1500, 0], [400, 1200]]) {
    frenos[archivos[0]] = uno; frenos[archivos[1]] = dos;
    await p.evaluate(() => document.querySelector("#respuesta").classList.remove("llena"));
    await p.click(boton(1)); await p.click(boton(2));
    await respuesta(p); await p.waitForTimeout(1500);
    ok((await texto(p, "#respuesta .dice strong")) === dice[1] && await p.getAttribute(boton(2), "aria-pressed") === "true" && await p.getAttribute(boton(1), "aria-pressed") === "false", `si toca dos cantos, suena y responde el último${dos ? ", aunque el otro llegue antes" : ""}`, dice[1]);
  }
  frenos[archivos[0]] = "corta";
  await p.click(boton(1));
  await p.waitForFunction(() => /No pude traer/.test(document.querySelector("#notaCantos").textContent), null, { timeout: 10000 });
  ok(await texto(p, "#respuesta .dice strong") === dice[1] && await p.getAttribute(boton(2), "aria-pressed") === "true", "si un canto no llega lo dice, y no borra la respuesta que había", await texto(p, "#notaCantos"));
  frenos[archivos[0]] = 1200;
  await p.click(boton(1)); await p.click("#grabar");
  await p.waitForSelector("#cuenta:not([hidden])"); await p.waitForTimeout(1800);
  ok(await p.locator("#cuenta").isVisible() && await p.evaluate(() => document.querySelector("#audio").paused), "si ya está grabando, el canto que llega no suena encima");
  await p.click("#cancelar");

  // lo que se analiza mientras mira otra pestaña se ve al volver
  await p.setInputFiles("#archivo", falso("microfono.wav")); await p.click("#t-foto");
  await p.waitForSelector("#respuesta" + FINAL, { state: "attached", timeout: 60000 });
  await p.click("#t-sonido"); await p.waitForTimeout(200);
  ok(await pintado(p, "#espectro"), "el dibujo del canto está aunque se haya hecho en otra pestaña");
  ok(!p.errores.length, "sin errores de la página", p.errores.join(" | "));
  await p.context().close();
}
// ¿El lienzo tiene algo, y no un solo color?
const pintado = (p, q) => p.evaluate(q => { const c = document.querySelector(q); return c.width > 0 && new Set(new Uint32Array(c.getContext("2d").getImageData(0, 0, c.width, c.height).data.buffer)).size > 10; }, q);

async function laFoto(b, s) {
  const p = await abrir(b, s, { ancho: 390, ruta: `${process.env.RUTA || ""}#foto-panel`, antes: async p => {
    await p.addInitScript(ESTORBAR);
    await p.addInitScript(() => { window.pidio = 0; StorageManager.prototype.persist = async () => { pidio++; return true; }; });
    await p.addInitScript(() => { const f = HTMLImageElement.prototype.decode; window.lento = 0; HTMLImageElement.prototype.decode = async function () { await new Promise(l => setTimeout(l, lento)); return f.call(this); }; });
  } });
  const nota = () => texto(p, "#notaFoto"), lento = ms => p.evaluate(ms => { lento = ms; }, ms), medida = () => p.evaluate(() => quienCanta.encuadreActual().im.width), listo = () => p.waitForSelector("#respuestaFoto" + FINAL, { timeout: 60000 });
  const abrio = () => p.waitForFunction(() => !/Abriendo/.test(document.querySelector("#notaFoto").textContent), null, { timeout: 10000 });

  // cambia la foto y toca Reconocer antes de que abra la nueva
  await p.click("#t-foto");
  await subirFoto(p, falso("llena.png"));
  const vieja = await medida();
  await lento(1200);
  await p.setInputFiles("#foto", falso("chiquita.png")); await p.click("#reconocerFoto");
  await abrio();
  ok(await medida() === 1600 && vieja !== 1600 && /toca Reconocer/.test(await texto(p, "#respuestaFoto")), "si toca Reconocer mientras abre otra foto, queda la nueva", await nota());
  // una que no se puede leer no daña la que había
  await lento(0); await p.click("#reconocerFoto"); await listo();
  await lento(600);
  await p.click("#reconocerFoto"); await p.setInputFiles("#foto", falso("rota.jpg"));
  await p.waitForFunction(() => /No pude leer/.test(document.querySelector("#notaFoto").textContent), null, { timeout: 10000 });
  await listo();
  ok(await medida() === 1600, "si la nueva no se puede leer, la anterior sigue y responde", await nota());
  p.errores = p.errores.filter(e => !/EncodingError|decode/i.test(e));

  // el lugar demora y mientras tanto dice No sé. Este pedido va detrás del de la página: cuando contesta, el otro ya llegó
  const pregunta = () => p.evaluate(() => quienCanta.pedir("lugar", { puntos: [[0, 0, 1]], cuantas: 11131 }).then(() => new Promise(l => setTimeout(l, 300)))), allí = () => p.locator("#respuestaFoto .opciones").innerText().then(t => / allí/.test(t));
  await pregunta();
  await p.evaluate(() => { estorbo.lugar = 1500; });
  await p.selectOption("#sitio", { label: "España" }); await p.waitForTimeout(200);
  await p.click("#cambiarLugar"); await p.click("#nose");
  await pregunta();
  const sinLugar = !await allí() && /Dime dónde fue/.test(await texto(p, "#respuestaFoto"));
  await p.click("#cambiarLugar"); await p.selectOption("#sitio", { label: "Portugal" }); await pregunta();
  ok(sinLugar && await allí(), "el lugar que ya descartó no vuelve a salir");
  await p.evaluate(() => { estorbo.lugar = 0; });

  // la foto abre mientras mira otra pestaña
  await lento(500);
  await p.setInputFiles("#foto", falso("ave_real.jpg")); await p.click("#t-sonido"); await abrio(); await p.click("#t-foto"); await p.waitForTimeout(200);
  ok(await pintado(p, "#cuadro"), "la foto se ve aunque haya abierto en otra pestaña");
  ok(await p.evaluate(() => Promise.race([navigator.serviceWorker.ready.then(() => true), new Promise(l => setTimeout(l, 15000, false))])), "quien solo usa la foto también queda con la página guardada");
  ok(await p.evaluate(() => pidio) === 1, "y al bajar el modelo se le pide al navegador, una sola vez, que no lo borre");
  ok(!p.errores.length, "foto: sin errores de la página", p.errores.join(" | "));
  await p.context().close();
}

async function laFotoConElCompleto(b, s) {
  s.control.completo = structuredClone(EJEMPLO); s.control.completo.espera = 1500;
  s.recibidos.length = 0;
  const p = await abrir(b, s, { ruta: `${process.env.RUTA || ""}#foto-panel` });
  await p.waitForSelector("#completo:not([hidden])", { timeout: 5000 });
  await subirFoto(p, falso("chiquita.png"));
  await p.click("#reconocerFoto"); await p.waitForTimeout(300);
  await p.selectOption("#sitio", { label: "Huila" });
  await p.waitForSelector("#respuestaFoto" + FINAL, { timeout: 20000 });
  ok(/lugar: Huila/.test(await texto(p, "#respuestaFoto")) && s.recibidos.at(-1).lat === "2.93", "con el motor completo, el lugar puesto mientras responde sí se manda", `${s.recibidos.length} pedidos, el último con lat ${s.recibidos.at(-1).lat}`);
  await p.evaluate(() => document.querySelector("#respuestaFoto").classList.remove("llena"));
  await p.click("#reconocerFoto"); await p.waitForTimeout(300);
  await p.click("#completo");
  await p.waitForSelector("#respuestaFoto" + FINAL, { timeout: 60000 }); await p.waitForTimeout(2000);
  await p.click("#cambiarLugar"); await p.click("#nose");
  await p.waitForFunction(() => /Dime dónde fue/.test(document.querySelector("#respuestaFoto").innerText), null, { timeout: 10000 }).catch(() => {});
  ok(/Dime dónde fue/.test(await texto(p, "#respuestaFoto")) && !p.errores.length, "si lo apaga mientras responde, sigue el del navegador y el lugar se puede cambiar", p.errores.join(" | "));
  s.control.completo = null;
  await p.context().close();
}

// En un celular no caben los dos modelos: al abrir uno se cierra el otro, y vuelve solo. En un computador quedan los dos
async function losDosModelos(b, s) {
  for (const gb of [8, 32]) {
    s.control.cambia = (r, t) => /trabajador\.js$/.test(r) && t.replace("navigator.deviceMemory", gb);
    const p = await abrir(b, s, { ancho: 390, ruta: gb === 32 ? "?motor=wasm" : "" });
    await p.evaluate(async () => { window.cerrados = []; (await import("/mundo/motor.js")).alAvanzar(a => { if (a.cerrado) cerrados.push(a.cual); }); });
    const dice = [];
    for (let k = 0; k < 2; k++) {
      await p.click("#t-sonido"); await p.evaluate(() => document.querySelector("#respuesta").classList.remove("llena"));
      await p.setInputFiles("#archivo", falso("microfono.wav")); dice.push(await respuesta(p));
      await p.click("#t-foto"); await subirFoto(p, falso("llena.png")); await p.click("#reconocerFoto");
      dice.push(await respuesta(p, "#respuestaFoto"));
    }
    const cerrados = await p.evaluate(() => cerrados.join());
    ok(dice.every((t, k) => k % 2 || /Zonotrichia capensis/.test(t)) && dice[1] === dice[3] && cerrados === (gb === 8 ? "oido,ojo,oido" : "") && !p.errores.length, `con ${gb} GB de memoria ${gb === 8 ? "un modelo se cierra al abrir el otro" : "quedan abiertos los dos"}, y responde igual`, `${cerrados} ${p.errores.join(" | ")}`);
    await p.context().close();
  }
  s.control.cambia = null;
}

module.exports = async () => {
  const s = await servir(0, { ojo: true }), b = await lanzar(["--use-fake-device-for-media-stream", `--use-file-for-fake-audio-capture=${falso("microfono.wav")}`]);
  for (const f of [grabacion, ejemplosYLugar, laFoto, laFotoConElCompleto, losDosModelos]) await f(b, s);
  await b.close(); await s.cerrar();
};
