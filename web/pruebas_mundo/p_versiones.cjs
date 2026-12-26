// Publicar otra versión no puede dejar a nadie sin modelo, ni revolver archivos de dos versiones, ni gastarle datos sin permiso.
// Y si algo falla al arrancar, Reintentar tiene que servir.
const { ok, lanzar, abrir, foto, respuesta, servir, falso, fs, path, RAIZ } = require("./comun.cjs");
const MUNDO = path.join(RAIZ, "web/publico/mundo"), PARTES = JSON.parse(fs.readFileSync(path.join(MUNDO, "oido.json"), "utf8")).partes.length;
// los .js que carga la página. trabajador.js y onnx.js corren aparte
const MODULOS = fs.readFileSync(path.join(MUNDO, "servicio.js"), "utf8").match(/"\w+\.js"/g).length - 2;
const celular = { hasTouch: true, isMobile: true };
const texto = (p, donde) => p.locator(donde).innerText().then(t => t.replace(/\s+/g, " ").trim());

module.exports = async () => {
  const s = await servir(0, {}), b = await lanzar();
  let p, cx;
  const partes = () => s.pedidos.filter(x => /oido\.onnx\.\d+$/.test(x.ruta)).length;
  // Otro oído y otro juego de archivos de la página: cada .js nuevo deja una marca al correr
  const publicar = v => {
    s.control.version = v;
    s.control.cambia = (r, t) => (/servicio\.js$/.test(r) ? t.replace(/pagina-\w+/, `pagina-${v}`) : `${t}\n(globalThis.marcas ||= []).push("${v}");`);
  };
  const otraVez = async o => { await p.close(); s.pedidos.length = 0; p = await abrir(b, s, { cx, ...o }); };
  const primeraVez = async o => { s.control.version = s.control.cambia = null; p = await abrir(b, s, o); cx = p.context(); await usa(); await p.evaluate(() => navigator.serviceWorker.ready.then(() => 0)); };
  // qué oído quedó abierto y cuántos archivos de la página son de otra versión
  const usa = () => p.evaluate(async () => (await (await import("/mundo/descarga.js")).asegurar("oido")).info.version || "la de antes");
  const nuevos = () => p.evaluate(() => globalThis.marcas?.length || 0);
  // waitForFunction no sirve con algo asíncrono: da por buena la promesa sin esperarla
  const hasta = async (f, x) => { for (let k = 0; !await p.evaluate(f, x); k++) { if (k > 300) throw new Error(`no llegó: ${f}`); await p.waitForTimeout(200); } };
  const paginaLista = () => hasta(async () => !!(await navigator.serviceWorker.getRegistration())?.waiting);
  const guardado = v => hasta(async v => (await (await (await caches.open("quien-canta-mundo")).match("/mundo/oido/juego"))?.json())?.version === v, v);
  const falla = async () => { await p.waitForSelector("#bajada.falla", { timeout: 90000 }); return texto(p, "#bajadaTexto"); };
  const dice = async f => { await p.evaluate(() => document.querySelector("#respuesta").classList.remove("llena")); await p.setInputFiles("#archivo", falso(f)); return respuesta(p); };

  // ---------- publicar otro oído y otra página
  await primeraVez({});
  publicar("nueva");
  await otraVez();
  ok(await nuevos() === 0 && await usa() === "la de antes" && !partes(), "recién publicado abre completo el de antes, sin bajar el oído");
  await paginaLista();
  s.control.error = /oido\.onnx\.2$/;                        // el nuevo no alcanza a llegar completo
  await otraVez();
  ok(await nuevos() === MODULOS, "la siguiente vez la página ya es la nueva, toda", `${await nuevos()} de ${MODULOS} archivos`);
  ok(await usa() === "la de antes", "y sigue con el oído que tenía");
  for (let k = 0; k < 100 && partes() < 3; k++) await p.waitForTimeout(100);
  ok(partes() === 3 && await p.locator("#bajada").isHidden(), "el nuevo baja aparte, y si falla no molesta");
  s.control.error = null; s.control.caida = /./;
  await otraVez();
  ok(await usa() === "la de antes" && /Zonotrichia capensis/.test(await dice("microfono.wav")), "con el nuevo a medias y sin red, reconoce con el de antes y su calibración");
  s.control.caida = null;
  await otraVez();
  await guardado("nueva");
  ok(partes() === PARTES - 2 && await usa() === "la de antes", "con red baja solo lo que faltaba, sin cambiarlo a mitad de camino", `${partes()} de ${PARTES} partes`);
  await otraVez();
  ok(await usa() === "nueva" && !partes() && /no parece un ave/.test(await dice("microfono.wav")), "la siguiente vez usa el nuevo, con la calibración nueva, sin bajar nada más");
  const quedan = await p.evaluate(async () => (await (await caches.open("quien-canta-mundo")).keys()).filter(x => /mundo\/oido\//.test(x.url)).length);
  ok(quedan === PARTES + 1 && !p.errores.length, "y del viejo no queda nada", `${quedan - 1} partes. ${p.errores.join(" | ")}`);
  await cx.close();

  // ---------- en un celular con datos se pregunta antes
  await primeraVez({ ancho: 390, contexto: celular });
  publicar("otra");
  await otraVez({ ancho: 390 }); await usa(); await paginaLista(); await otraVez({ ancho: 390 });
  await p.waitForSelector("#primera:not([hidden])", { timeout: 30000 });
  ok(/^Hay un modelo nuevo, de unos \d+ MB\. El que tienes sigue sirviendo\. Bajarlo ahora$/.test(await texto(p, "#primera")) && !partes(), "en un celular el nuevo se ofrece y no gasta datos sin permiso", await texto(p, "#primera"));
  await foto(p, "modelo_nuevo_390", false);
  s.control.error = /oido\.onnx\.2$/;
  await p.click("#bajarYa");
  await p.waitForFunction(() => /No pude/.test(document.querySelector("#primeraTexto").textContent), null, { timeout: 60000 });
  ok(await p.locator("#bajarYa").isVisible(), "si no llega, lo dice y se puede volver a tocar", await texto(p, "#primera"));
  s.control.error = null; s.control.freno = 4e7;
  await p.click("#bajarYa");
  await p.waitForFunction(() => /modelo nuevo: \d/.test(document.querySelector("#bajadaTexto").textContent), null, { timeout: 30000 });
  const franja = await texto(p, "#bajadaTexto");
  s.control.freno = 0;
  await p.waitForFunction(() => /^Listo/.test(document.querySelector("#primeraTexto").textContent), null, { timeout: 90000 });
  ok(await p.locator("#bajarYa").isHidden() && await usa() === "la de antes", "al terminar dice cuándo empieza", `${franja} ${await texto(p, "#primera")}`);
  await otraVez({ ancho: 390 });
  ok(await usa() === "otra" && !partes() && await p.locator("#primera").isHidden(), "y la siguiente vez ya es ese");
  await cx.close();

  // ---------- un modelo hecho con otra lista de especies pondría nombres equivocados
  s.control.version = null; s.pedidos.length = 0;
  s.control.cambia = (r, t) => /trabajador\.js$/.test(r) && t.replace(/LISTA = "\w+"/, 'LISTA = "de otra lista"');
  p = await abrir(b, s, {});
  ok(/versión nueva de la página/.test(await falla()) && !partes(), "si el modelo es para otra lista de aves no lo baja", await texto(p, "#bajadaTexto"));
  s.control.cambia = null;
  await p.context().close();

  // ---------- algo falla al arrancar y después vuelve la señal
  for (const f of ["ort.wasm.min.mjs", "ort-wasm-simd-threaded.mjs", "trabajador.js"]) {
    s.control.caida = new RegExp(`/${f.replaceAll(".", "\\.")}$`);
    p = await abrir(b, s, { ruta: "?motor=ligero" });
    const dijo = await falla();
    s.control.caida = null;
    await p.click("#reintentar");
    ok(/^Sin conexión/.test(dijo) && await usa() === "la de antes", `si no baja ${f} lo dice, y Reintentar sirve`);
    await p.context().close();
  }
  s.control.caida = /mundo\/cuenta\.js$/;
  p = await abrir(b, s, { listo: false });
  ok(await p.waitForFunction(() => /no cargó completa/.test(document.querySelector("#aviso").textContent), null, { timeout: 15000 }).then(() => true, () => false), "si no baja uno de los archivos de la página, lo dice", await texto(p, "#aviso"));
  s.control.caida = null;
  await p.context().close();

  // ---------- el equipo no tiene dónde guardar el modelo
  s.control.cambia = (r, t) => /trabajador\.js$/.test(r) && t.replace("return await caches.open(CAJA);", 'const c = await caches.open(CAJA); c.put = async () => { throw new DOMException("lleno", "QuotaExceededError"); }; return c;');
  p = await abrir(b, s, { ancho: 390 });
  await p.click("#bajarYa");
  ok(/No pude guardar el modelo/.test(await falla()), "si no hay espacio lo dice", await texto(p, "#bajada"));
  await foto(p, "sin_espacio_390", false);
  await p.click("#reintentar");
  ok(await p.locator("#bajada").isHidden() && /Zonotrichia capensis/.test(await dice("microfono.wav")), "y sigue funcionando");
  await b.close(); await s.cerrar();
};
