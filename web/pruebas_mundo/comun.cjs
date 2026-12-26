// Lo que comparten las pruebas: abrir la página, revisar y guardar capturas.
const path = require("node:path"), fs = require("node:fs"), { execFileSync } = require("node:child_process");
const { chromium, firefox, webkit } = require("playwright-core");
const { servir, sellar, EJEMPLO } = require("./servidor.cjs");

const AQUI = __dirname, RAIZ = path.join(AQUI, "..", ".."), CAPTURAS = path.join(AQUI, "capturas"), SALIDAS = path.join(AQUI, "salidas");
const falso = n => path.join(AQUI, "falsos", n);
for (const d of [CAPTURAS, SALIDAS]) fs.mkdirSync(d, { recursive: true });
// La red de fotos de verdad: la de la página si ya está o, mientras tanto, la que deja `falsos.py real`
const OJO = [["pagina", path.join(RAIZ, "web", "publico", "mundo")], ["real", falso("real")]].map(([control, carpeta]) => ({ control, carpeta })).find(x => fs.existsSync(path.join(x.carpeta, "ojo.json")));

// Los modos de correr un modelo. Con SIN_GPU=1 no se toca la tarjeta gráfica: sirve si está ocupada, por ejemplo entrenando
const MOTORES = ["wasm", "ligero", ...(process.env.SIN_GPU ? [] : ["webgpu"])];

let mal = 0, bien = 0;
function ok(si, que, dato = "") {
  si ? bien++ : mal++;
  console.log(`  ${si ? "ok   " : "FALLA"} ${que}${dato === "" ? "" : `  (${dato})`}`);
  return si;
}
const cuentas = () => ({ bien, mal });

const python = (...a) => execFileSync(path.join(RAIZ, ".venv", "Scripts", "python.exe"), a, { cwd: RAIZ, encoding: "utf8", env: { ...process.env, PYTHONUTF8: "1" }, maxBuffer: 1e8 });

// Un navegador por tanda. extra: banderas de Chrome. Firefox y WebKit, el motor de Safari, son los que trae Playwright.
// Xeno-canto queda fuera de alcance: las pruebas no le piden nada, ni por descuido
const OTROS = { firefox, webkit }, abiertos = new Set();
async function lanzar(extra = [], ventana = false) {
  const n = await chromium.launch({ channel: process.env.NAVEGADOR || "chrome", headless: !ventana, args: ["--autoplay-policy=no-user-gesture-required", "--host-resolver-rules=MAP xeno-canto.org 127.0.0.1:9", ...extra] });
  abiertos.add(n);
  n.on("disconnected", () => abiertos.delete(n));
  return n;
}
// Una prueba que se cae no alcanza a cerrar el suyo, y cada uno ocupa casi un giga
const cerrarTodo = () => Promise.all([...abiertos].map(n => n.close()));

// Abre la página en un contexto nuevo (sin nada guardado) y espera a que arranque.
//   ancho: 390 es un celular. calib: cambia números de la calibración, con lugar y sin lugar. contexto: opciones de playwright.
//   ruta: lo que va después de /mundo/. Si la prueba no dice, vale la variable RUTA: con ?motor=ligero todo corre como en un celular y pide menos memoria
async function abrir(navegador, servidor, { ancho = 1280, alto, ruta = process.env.RUTA || "", calib, contexto, listo = true, cx, antes } = {}) {
  const movil = ancho < 700;
  cx ||= await navegador.newContext({ viewport: { width: ancho, height: alto || (movil ? 844 : 900) }, deviceScaleFactor: movil ? 2 : 1, hasTouch: movil, isMobile: movil, locale: "es-CO", timezoneId: "America/Bogota", ...contexto });
  const p = await cx.newPage();
  p.errores = [];
  p.on("pageerror", e => p.errores.push(e.message));
  p.on("console", m => { if (m.type() === "error" && !/Failed to load resource|ERR_/.test(m.text())) p.errores.push(m.text().slice(0, 300)); });
  // cada modelo trae la suya en `cuenta`
  if (calib) await p.route(/\/mundo\/(calibracion|oido|ojo)\.json$/, async r => {
    const hay = await r.fetch();
    if (!hay.ok()) return r.fulfill({ response: hay });
    const d = await hay.json();
    for (const c of [d.sonido, d.foto, d.cuenta].filter(Boolean)) for (const [n, v] of Object.entries(calib)) for (const x of n in c.sin_lugar ? [c.sin_lugar, c.con_lugar] : [c]) x[n] = v;
    await r.fulfill({ json: d });
  });
  await antes?.(p);
  await p.goto(`${servidor.url}/mundo/${ruta}`);
  if (listo) await p.waitForFunction(() => window.quienCanta?.listo, null, { timeout: 30000 });
  return p;
}
const foto = async (p, nombre, todo = true) => {
  if (todo) { await p.evaluate(() => scrollTo(0, 0)); await p.waitForTimeout(150); }
  await p.screenshot({ path: path.join(CAPTURAS, nombre + ".png"), fullPage: todo });
};
// Espera la respuesta final, no la que va a medias, y a que terminen las animaciones
const FINAL = ".llena:not([aria-busy=true])";
const respuesta = async (p, caja = "#respuesta", ms = 120000) => {
  await p.waitForSelector(caja + FINAL, { timeout: ms });
  await p.waitForTimeout(2600);
  return p.locator(caja).innerText();
};
// Los cantos de ejemplo de Bogotá, en el orden de los botones. El de un ave amenazada no está en la página: se sube como archivo
const canto = (p, cual = "copeton") => (cual === "amenazada" ? p.setInputFiles("#archivo", path.join(RAIZ, "web/publico/cantos/canto4.mp3"))
  : p.click(`#cantos .fila button:nth-child(${["turpial", "mirla", "alcaravan", "copeton"].indexOf(cual) + 1})`));
// Sube una foto y espera a que se vea
async function subirFoto(p, ruta) {
  await p.setInputFiles("#foto", ruta);
  await p.waitForFunction(() => !/Abriendo/.test(document.querySelector("#notaFoto").textContent), null, { timeout: 30000 });
}
// Las mismas fotos en la página y en Python (referencia.py fotos): dónde recorta y qué responde, sin lugar.
//   red: la carpeta de falsos/ con el modelo que está usando la página
async function contraPython(p, red, rutas) {
  const pagina = [];
  for (const r of rutas) {
    await subirFoto(p, r);
    pagina.push(await p.evaluate(async () => {
      const [{ ubicar, mirar, delCentro }, { responder }, { calibracion }] = await Promise.all(["ojo", "cuenta", "datos"].map(m => import(`/mundo/${m}.js`)));
      const { im } = quienCanta.encuadreActual(), caja = await ubicar(im), { logits, modelo } = await mirar(im, caja || delCentro(im));
      return { m: Math.min(im.width, im.height), caja: caja && [caja.x, caja.y, caja.ancho], ...responder([logits], modelo, null, calibracion.foto) };
    }));
  }
  fs.writeFileSync(path.join(SALIDAS, "fotos.json"), JSON.stringify({ ojo: red, fotos: rutas }));
  python("web/pruebas_mundo/referencia.py", "fotos");
  return JSON.parse(fs.readFileSync(path.join(SALIDAS, "fotos_ref.json"), "utf8")).map((s, k) => {
    // cuánto se corre el cuadro, en partes del lado menor: la página achica las fotos muy grandes
    const a = pagina[k], m = Math.min(...s.tamano), cuadro = a.caja && s.caja ? Math.max(...a.caja.map((v, j) => Math.abs(v / a.m - s.caja[j] / m))) : a.caja || s.caja ? 1 : 0;
    const de = new Map(s.lista.map(x => [x.i, x.p]));
    return { foto: path.basename(rutas[k]), pagina: a, python: s, cuadro, igual: a.estado === s.estado && a.lista[0].i === s.lista[0].i, p: Math.max(...a.lista.map(x => Math.abs(x.p - (de.get(x.i) ?? 0)))) };
  });
}
const mediana = v => [...v].sort((a, b) => a - b)[v.length >> 1];
module.exports = { OTROS, OJO, MOTORES, AQUI, RAIZ, SALIDAS, falso, ok, cuentas, python, lanzar, cerrarTodo, abrir, foto, respuesta, FINAL, canto, subirFoto, contraPython, servir, sellar, EJEMPLO, mediana, fs, path };
