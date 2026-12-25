// La red falla de muchas maneras: sin conexión, a mitad de camino, archivo dañado, versión nueva y equipos sin memoria para guardar.
const { ok, lanzar, abrir, foto, respuesta, servir, falso, fs, path, RAIZ } = require("./comun.cjs");
const abre = p => p.evaluate(async () => { const m = await quienCanta.abrirModelo("oido"); return m.motor; });
// como lo hace una persona: esto además deja la página lista para usarla sin conexión
const abreYGuarda = p => p.evaluate(async () => {
  await (await import("/mundo/descarga.js")).asegurar("oido");
  await quienCanta.pedir("abrir", { cual: "lugar" });
  return Promise.race([navigator.serviceWorker.ready.then(() => true), new Promise(l => setTimeout(l, 30000, false))]);
});
const partes = v => v.filter(x => /oido\.onnx\.\d$/.test(x.ruta) && x.metodo === "GET");
const falla = async p => { await p.waitForSelector("#bajada.falla", { timeout: 60000 }); return p.locator("#bajadaTexto").innerText(); };
const PARTES = JSON.parse(fs.readFileSync(path.join(RAIZ, "web/publico/mundo/oido.json"), "utf8")).partes;
const celular = { hasTouch: true, isMobile: true };           // así no se baja solo al abrir

module.exports = async () => {
  const s = await servir(0, {}), b = await lanzar();
  for (const ancho of [390, 1280]) {
    const p = await abrir(b, s, { ancho, contexto: celular });
    await p.waitForSelector("#primera:not([hidden])", { timeout: 5000 });
    ok(!partes(s.pedidos).length, `${ancho}: en un celular no gasta datos sin permiso`, await p.locator("#primera").innerText());
    await p.context().setOffline(true);
    await p.setInputFiles("#archivo", falso("esc_dog.wav"));
    await p.waitForSelector("#bajada.falla", { timeout: 20000 });
    ok(/Sin conexión/.test(await p.locator("#bajadaTexto").innerText()) && await p.locator("#reintentar").isVisible(), `${ancho}: sin conexión lo dice y ofrece reintentar`, await p.locator("#bajadaTexto").innerText());
    await foto(p, `sin_conexion_${ancho}`, false);
    await p.context().setOffline(false);
    await respuesta(p);
    ok(/perro/.test(await p.locator("#respuesta").innerText()), `${ancho}: al volver la red sigue sola y responde`);
    await p.context().close(); s.pedidos.length = 0;
  }

  // con una red lenta la lista demora: mientras llega, los botones se ven quietos
  s.control.freno = 2e5;
  let p = await abrir(b, s, { listo: false, ancho: 390, contexto: celular });
  const quietos = [await p.locator("#grabar").isDisabled(), await p.locator("#archivo").isDisabled(), await p.locator("#aviso").innerText()];
  await p.waitForFunction(() => window.quienCanta?.listo, null, { timeout: 60000 });
  ok(quietos.join() === "true,true,Cargando…" && await p.locator("#grabar").isEnabled() && await p.locator("#archivo").isEnabled(), "mientras llega la lista los botones esperan", quietos[2]);
  s.control.freno = 0;
  await p.context().close(); s.pedidos.length = 0;

  s.control.corta = /oido\.onnx\.1$/;
  p = await abrir(b, s, {});
  await abre(p);
  const r = partes(s.pedidos).filter(x => x.ruta.endsWith(".1"));
  ok(r.length === 2 && /^bytes=\d{7,}-$/.test(r[1].rango), "si se corta a la mitad, sigue desde ahí", r.map(x => x.rango || "desde cero").join(" y luego "));
  s.control.corta = null;

  // la señal se va sin cerrar la conexión: no llega nada más
  const otro = await lanzar();
  s.control.atasca = /oido\.onnx\.1$/; s.pedidos.length = 0;
  s.control.cambia = (r, t) => /trabajador\.js$/.test(r) && t.replace("QUIETO = 20000", "QUIETO = 2000");
  let q = await abrir(otro, s, {});
  await abre(q);
  const t = partes(s.pedidos).filter(x => x.ruta.endsWith(".1"));
  ok(t.length === 2 && /^bytes=\d{7,}-$/.test(t[1].rango), "si la descarga se queda quieta, la vuelve a pedir desde ahí", t.map(x => x.rango || "desde cero").join(" y luego "));
  s.control.atasca = s.control.cambia = null;
  await q.context().close();

  // el modelo de lugar no llega nunca: se sigue oyendo, y quien no quiera esperar toca "No sé"
  s.control.cuelga = /lugar\.onnx/;
  q = await abrir(otro, s, { ancho: 390, contexto: celular });
  await q.selectOption("#sitio", { label: "Bogotá y la Sabana" });
  await q.setInputFiles("#archivo", falso("microfono.wav"));
  await q.waitForFunction(() => quienCanta.estadoSonido()?.tramos.every(t => t.logits), null, { timeout: 60000 });
  ok(await q.locator("#bajada").isVisible() && await q.locator("#parar").isVisible() && !await q.locator("#respuesta.llena").count(), "mientras espera el modelo de lugar ya oyó todo, y lo dice", await q.locator("#bajadaTexto").innerText());
  await foto(q, "esperando_lugar_390", false);
  await q.click("#cambiarLugar"); await q.click("#nose");
  ok(/Zonotrichia capensis/.test(await respuesta(q, "#respuesta", 5000)) && !/Tuve en cuenta/.test(await q.locator("#respuesta").innerText()), "con No sé responde de una vez, sin el lugar");
  s.control.cuelga = null;
  await q.context().close();

  // falla el oído mientras el lugar sigue bajando: el botón de Reintentar no se puede ir
  s.control.error = /oido\.onnx\.2$/;
  q = await abrir(otro, s, { ancho: 390, contexto: celular, antes: p => p.context().route("**/lugar.onnx*", async x => { await new Promise(l => setTimeout(l, 4000)); await x.continue(); }) });
  await q.selectOption("#sitio", { label: "Bogotá y la Sabana" });
  await q.setInputFiles("#archivo", falso("microfono.wav"));
  await falla(q);
  await q.waitForTimeout(12000);
  ok(await q.locator("#reintentar").isVisible() && /no está disponible/.test(await falla(q)), "la falla sigue a la vista aunque llegue el modelo de lugar");
  s.control.error = null;
  await q.click("#reintentar");
  ok(/Zonotrichia capensis[^]*Tuve en cuenta el lugar: Bogotá/.test(await respuesta(q)) && await q.locator("#bajada").isHidden(), "y al reintentar responde");
  await otro.close();

  // con el modelo guardado y la página abierta, funciona sin red
  await p.context().setOffline(true);
  await p.setInputFiles("#archivo", falso("esc_dog.wav"));
  ok(/perro/.test(await respuesta(p)), "con el modelo abierto reconoce sin conexión");
  await p.context().setOffline(false);
  const cx = p.context();
  s.pedidos.length = 0; s.control.version = "nueva";
  await p.close(); p = await abrir(b, s, { cx }); await abre(p);
  ok(partes(s.pedidos).length === PARTES.length, "si el modelo cambió en el servidor, baja el nuevo");

  // una actualización a medias deja partes de dos modelos: sin red no se mezclan
  s.control.version = "otra"; s.control.error = /oido\.onnx\.2$/;
  await p.close(); p = await abrir(b, s, { cx }); await falla(p);
  s.control.error = null; s.control.caida = /oido\.onnx/;
  await p.close(); p = await abrir(b, s, { cx });
  ok(/Sin conexión/.test(await falla(p)), "con una actualización a medias y sin red, no revuelve los dos modelos");
  s.control.caida = null; s.pedidos.length = 0;
  await p.click("#reintentar");
  await p.waitForFunction(() => document.querySelector("#bajada").hidden, null, { timeout: 60000 });
  ok(partes(s.pedidos).length === PARTES.length - 2, "y con red termina de bajar lo que faltaba", `${partes(s.pedidos).length} de ${PARTES.length} partes`);
  s.control.version = "";
  await cx.close();

  s.control.error = /oido\.onnx\.2$/;
  p = await abrir(b, s, {});
  await p.waitForSelector("#bajada.falla", { timeout: 60000 });
  ok(/no está disponible/.test(await p.locator("#bajadaTexto").innerText()), "si el servidor falla, lo dice", await p.locator("#bajadaTexto").innerText());
  s.control.error = null; s.pedidos.length = 0;
  await p.click("#reintentar");
  await p.waitForFunction(() => document.querySelector("#bajada").hidden, null, { timeout: 60000 });
  ok(await abre(p) && partes(s.pedidos).length === PARTES.length - 2, "Reintentar baja solo lo que faltaba", `${partes(s.pedidos).length} de ${PARTES.length} partes`);
  await p.context().close();

  // una parte llega dañada: la primera vez se arregla sola
  let malas = 1;
  const danar = p => p.context().route("**/oido.onnx.0", q => (q.request().method() === "GET" && malas-- > 0 ? q.fulfill({ status: 200, body: Buffer.alloc(fs.statSync(path.join(RAIZ, "web/publico/mundo", PARTES[0])).size, 7) }) : q.continue()));
  p = await abrir(b, s, { ruta: "?motor=wasm", antes: danar });
  ok(await abre(p) === "wasm", "un archivo dañado se vuelve a bajar solo", `quedaron ${malas < 0 ? "2 pedidos" : "1 pedido"}`);
  await p.context().close();
  malas = 99;
  p = await abrir(b, s, { ruta: "?motor=wasm", antes: danar });
  await p.waitForSelector("#bajada.falla", { timeout: 60000 });
  ok(/dañado/.test(await p.locator("#bajadaTexto").innerText()), "si sigue dañado, lo dice", await p.locator("#bajadaTexto").innerText());
  await p.context().close();

  // un celular viejo: sin instrucciones SIMD el modelo no corre
  s.pedidos.length = 0; s.control.cambia = (r, t) => /trabajador\.js$/.test(r) && t.replace("WebAssembly.validate(", "(() => false)(");
  p = await abrir(b, s, {});
  await p.waitForSelector("#bajada.falla", { timeout: 20000 });
  ok(/no arrancó en este navegador/.test(await p.locator("#bajadaTexto").innerText()) && !partes(s.pedidos).length, "un navegador viejo: lo dice antes de bajar nada", await p.locator("#bajadaTexto").innerText());
  s.control.cambia = null;
  await p.context().close();

  // abrir la página desde cero sin conexión, después de haberla usado una vez
  const lista = fs.readFileSync(path.join(RAIZ, "web/publico/mundo/servicio.js"), "utf8"), hay = fs.readdirSync(path.join(RAIZ, "web/publico/mundo"), { recursive: true }).map(x => x.replaceAll("\\", "/"));
  // otras_completo.json solo lo usa el motor completo, que necesita red. Las fichas se guardan a medida que se ven
  const aparte = /^(index\.html|servicio\.js|LEEME\.md|otras_completo\.json|fichas\/.*)$/;
  const faltan = hay.filter(x => /\.(js|mjs|css|json|html|txt|md)$/.test(x) && !aparte.test(x) && !lista.includes(`"${x}"`));
  ok(!faltan.length, "lo que se guarda para usar sin conexión está completo", faltan.join(", "));
  for (const ancho of [390, 1280]) {
    p = await abrir(b, s, { ancho });
    ok(await abreYGuarda(p), `${ancho}: la página queda guardada en el equipo`);
    await p.selectOption("#sitio", { label: "Bogotá y la Sabana" });
    if (ancho === 1280) { await p.setInputFiles("#archivo", falso("microfono.wav")); await respuesta(p); }      // aquí ya la vio con red
    const c = p.context();
    await p.close();
    s.control.caida = /./;                                                  // el servidor corta todo: es como no tener red
    p = await abrir(b, s, { cx: c, ancho });
    await p.setInputFiles("#archivo", falso("microfono.wav"));
    const t = await respuesta(p);
    ok(/Zonotrichia capensis/.test(t) && /Tuve en cuenta el lugar: Bogotá/.test(t), `${ancho}: abre, usa el lugar y reconoce sin conexión`);
    ok(/Texto recortado de Wikipedia/.test(t) === (ancho === 1280) && !p.errores.length, `${ancho}: ${ancho === 390 ? "sin el resumen, que nunca bajó" : "con el resumen que había visto con red"}`, p.errores.join(" | "));
    await foto(p, `todo_sin_conexion_${ancho}`);
    s.control.caida = null;
    if (ancho === 390) {
      await p.close();
      s.control.cuelga = /./;                                               // hay señal, pero nada contesta
      const inicio = Date.now();
      p = await abrir(b, s, { cx: c, ancho });
      const abrio = Date.now() - inicio;
      await p.setInputFiles("#archivo", falso("microfono.wav"));
      ok(/Zonotrichia capensis/.test(await respuesta(p)) && abrio < 15000, `${ancho}: con señal que no contesta también abre y reconoce`, `abre en ${(abrio / 1000).toFixed(1)} s y responde a los ${((Date.now() - inicio) / 1000).toFixed(1)}`);
      s.control.cuelga = null;
    }
    await c.close();
  }
  await b.close();

  // por http en la red de la casa (sin https): no hay micrófono ni memoria para guardar, pero subir un audio funciona
  const c = await lanzar(["--host-resolver-rules=MAP aves.prueba 127.0.0.1"]);
  p = await abrir(c, { ...s, url: s.url.replace("localhost", "aves.prueba") }, { ancho: 390 });
  await p.click("#grabar"); await p.waitForTimeout(300);
  ok(/https/.test(await p.locator("#aviso").innerText()), "sin https dice por qué no graba", (await p.locator("#aviso").innerText()).replace(/\n/g, " "));
  await p.setInputFiles("#archivo", falso("esc_dog.wav"));
  ok(/perro/.test(await respuesta(p)), "sin https, subir un audio funciona");
  await c.close(); await s.cerrar();
};
