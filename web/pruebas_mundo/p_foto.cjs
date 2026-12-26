// La foto con el modelo falso (falsos.py): el recorte automático, el encuadre con dedo, pellizco, rueda, botones y teclado,
// cuántas veces se mira cada foto y las mismas respuestas que Python.
const { ok, python, lanzar, abrir, foto, respuesta, FINAL, subirFoto, contraPython, servir, falso, fs, path, RAIZ, SALIDAS } = require("./comun.cjs");
const K = JSON.parse(fs.readFileSync(falso("clave.json"), "utf8")), nombres = JSON.parse(fs.readFileSync(path.join(RAIZ, "web/publico/mundo/especies.json"), "utf8")).n;
const AVE = [1270, 330];                                                     // el centro del ave de chiquita.png, que mide 1600 x 1200

// Cuenta las veces que la página le pide al modelo mirar una foto, y las puede demorar
const CONTAR = () => {
  const manda = Worker.prototype.postMessage;
  window.pasadas = window.demora = 0;
  Worker.prototype.postMessage = function (m, x) {
    if (m.que !== "foto") return manda.call(this, m, x);
    pasadas++;
    if (demora) setTimeout(() => manda.call(this, m, x), demora); else manda.call(this, m, x);
  };
};

module.exports = async () => {
  const s = await servir(0, {}), b = await lanzar();
  for (const ancho of [390, 1280]) {
    // sin ojo.json: avisa y no falla
    s.control.ojo = false;
    let p = await abrir(b, s, { ancho });
    await p.click("#t-foto");
    ok(/La foto llega pronto/.test(await p.locator("#foto-panel").innerText()) && !p.errores.length, `${ancho}: sin modelo de foto dice que llega pronto`);
    await foto(p, `foto_pronto_${ancho}`, false);
    await p.click("#irASonido");
    ok(await p.locator("#sonido").isVisible(), `${ancho}: y lleva a Sonido`);
    await p.context().close();

    s.control.ojo = true;
    p = await abrir(b, s, { ancho, ruta: "#foto-panel", antes: p => p.addInitScript(CONTAR) });
    const avisa = await p.waitForFunction(() => /unos\s\d+\sMB/.test(document.querySelector("#notaFoto").textContent), null, { timeout: 8000 }).then(() => true, () => false);
    ok(avisa, `${ancho}: antes de escoger la foto dice cuánto va a bajar`, await p.locator("#notaFoto").innerText());
    await foto(p, `foto_inicio_${ancho}`, false);
    ok(/¿Dónde la viste\?/.test(await p.locator("#foto-panel").innerText()), `${ancho}: el lugar acompaña a la foto`);
    const subir = f => subirFoto(p, falso(f)), pasadas = () => p.evaluate(() => pasadas), nota = () => p.locator("#notaFoto").innerText();
    const cuadro = () => p.evaluate(() => { const { im, ...c } = quienCanta.encuadreActual(); return { ...c, w: im.width, h: im.height }; });
    const alAve = c => Math.hypot(c.x + c.ancho / 2 - AVE[0], c.y + c.ancho / 2 - AVE[1]);
    const ubicada = () => p.waitForFunction(() => /Acerqué la foto al ave/.test(document.querySelector("#notaFoto").textContent), null, { timeout: 60000 });
    const reconocer = async () => {
      await p.evaluate(() => document.querySelector("#respuestaFoto").classList.remove("llena"));
      await p.click("#reconocerFoto");
      await p.waitForSelector("#respuestaFoto" + FINAL, { timeout: 60000 });
      return p.evaluate(() => document.querySelector("#respuestaFoto .opciones em").textContent);
    };

    await subir("llena.png");
    let c = await cuadro();
    ok(c.ancho === 900 && c.x === 0, `${ancho}: por defecto, el recorte del centro`);
    ok(!/MB/.test(await nota()), `${ancho}: con la foto puesta ya no lo repite`);
    ok(await reconocer() === nombres[K.llena] && await pasadas() === 1, `${ancho}: si el ave llena la foto, la mira una vez`, nombres[K.llena]);
    ok((await cuadro()).ancho === 900, `${ancho}: y no recorta`);

    // un ave chiquita: el cuadro se acerca solo. Una vista del centro y una del recorte
    await p.waitForTimeout(1500);                                            // que termine de bajar a la respuesta: nadie escoge otra foto antes
    await subir("chiquita.png");
    await ubicada();
    c = await cuadro();
    ok(alAve(c) < 60 && c.ancho > 300 && c.ancho < 560, `${ancho}: el cuadro se acerca solo al ave`, `de 1200 a ${c.ancho.toFixed(0)} px, a ${alAve(c).toFixed(0)} px del centro del ave`);
    const caben = await p.waitForFunction(() => { const c = document.querySelector("#cuadro").getBoundingClientRect(), n = document.querySelector("nav").getBoundingClientRect(); return c.top >= n.bottom && c.bottom <= innerHeight; }, null, { timeout: 5000 }).then(() => true, () => false);
    ok(caben, `${ancho}: al cambiar la foto después de una respuesta, la nueva queda a la vista`);
    await foto(p, `acerca_solo_${ancho}`, false);
    ok(await reconocer() === nombres[K.chiquita] && await pasadas() === 3, `${ancho}: acierta, y miró esa foto dos veces`, `${nombres[K.chiquita]}, ${await pasadas() - 1} vistas`);
    await p.waitForTimeout(2600);
    await foto(p, `recorte_respuesta_${ancho}`);
    await p.click("#centrar");
    ok((await cuadro()).ancho === 1200, `${ancho}: Centrar vuelve al principio`);
    ok(await reconocer() !== nombres[K.chiquita] && await pasadas() === 3, `${ancho}: con el cuadro en el centro no la reconoce, y no la mira otra vez`);

    // ahora a mano
    await p.locator("#cuadro").scrollIntoViewIfNeeded();
    const caja = () => p.locator("#cuadro").boundingBox();
    if (ancho === 390) {                                                     // con los dedos: arrastrar y pellizcar
      const t = await p.context().newCDPSession(p), toca = (type, ...v) => t.send("Input.dispatchTouchEvent", { type, touchPoints: v.map(([x, y], id) => ({ x, y, id })) });
      const arriba = await p.evaluate(() => scrollY), k = await caja(), [x, y] = [k.x + k.width * 0.89, k.y + k.height * 0.275];
      await toca("touchStart", [x - 12, y], [x + 12, y]);
      for (let i = 1; i <= 12; i++) await toca("touchMove", [x - 12 - i * 2.4, y], [x + 12 + i * 2.4, y]);
      await toca("touchEnd");
      c = await cuadro();
      ok(c.ancho > 300 && c.ancho < 420, "390: pellizcar acerca", `cuadro de ${c.ancho.toFixed(0)} px`);
      const quiere = [(AVE[0] - c.x) / c.ancho, (AVE[1] - c.y) / c.ancho], x0 = c.x;
      await toca("touchStart", [k.x + quiere[0] * k.width, k.y + quiere[1] * k.height]);
      for (let i = 1; i <= 8; i++) await toca("touchMove", [k.x + (quiere[0] + (0.5 - quiere[0]) * i / 8) * k.width, k.y + (quiere[1] + (0.5 - quiere[1]) * i / 8) * k.height]);
      await toca("touchEnd");
      c = await cuadro();
      ok(alAve(c) < 17, "390: arrastrar lleva el ave al centro", `corrió ${(c.x - x0).toFixed(0)} px`);
      ok(await p.evaluate(() => scrollY) === arriba, "390: mover la foto no mueve la página");
    } else {                                                                 // con rueda, ratón, botones y teclado
      const k = await caja();
      await p.mouse.move(k.x + k.width * 0.89, k.y + k.height * 0.275);
      for (let i = 0; i < 5; i++) { await p.mouse.wheel(0, -120); await p.waitForTimeout(40); }
      c = await cuadro();
      ok(c.ancho < 500 && c.ancho > 200, "1280: la rueda acerca donde está el cursor", `cuadro de ${c.ancho.toFixed(0)} px`);
      const quiere = [(AVE[0] - c.x) / c.ancho, (AVE[1] - c.y) / c.ancho];
      await p.mouse.move(k.x + quiere[0] * k.width, k.y + quiere[1] * k.height); await p.mouse.down();
      await p.mouse.move(k.x + k.width / 2, k.y + k.height / 2, { steps: 5 }); await p.mouse.up();
      ok(alAve(await cuadro()) < 17, "1280: arrastrar con el ratón");
      await p.focus("#cuadro");
      const antes = await cuadro();
      await p.keyboard.press("ArrowRight"); await p.keyboard.press("ArrowDown"); await p.keyboard.press("+");
      const luego = await cuadro();
      ok(luego.x > antes.x && luego.y > antes.y && luego.ancho < antes.ancho, "1280: flechas y + con el teclado");
      await p.keyboard.press("-"); await p.keyboard.press("ArrowLeft"); await p.keyboard.press("ArrowUp");
      await p.click("#mas"); ok((await cuadro()).ancho < antes.ancho, "1280: botón +"); await p.click("#menos");
      ok(Math.abs((await cuadro()).ancho - antes.ancho) < 2, "1280: botón − deshace");
    }
    const van = await pasadas();
    ok(await reconocer() === nombres[K.chiquita] && await pasadas() === van + 1, `${ancho}: al acercarla a mano acierta, con una vista más`);
    await p.click("#centrar");
    await p.fill("#acercar", "50");
    ok(Math.abs((await cuadro()).ancho - 1200 / 4) < 3, `${ancho}: el deslizador acerca`, `${(await cuadro()).ancho.toFixed(0)} px a la mitad`);

    await subir("girada.jpg");
    c = await cuadro();
    ok(c.w === 1200 && c.h === 900, `${ancho}: lee la rotación de la foto (EXIF)`, `${c.w} x ${c.h}`);
    ok(await reconocer() === nombres[K.girada], `${ancho}: y la reconoce derecha`, nombres[K.girada]);
    await p.waitForFunction(() => /Texto recortado de Wikipedia/.test(document.querySelector("#respuestaFoto .sobre")?.innerText), null, { timeout: 10000 });
    ok(true, `${ancho}: por foto la respuesta también trae el resumen`);
    const t0 = Date.now();
    await subir("enorme.jpg");
    c = await cuadro();
    ok(Math.max(c.w, c.h) === 4096, `${ancho}: una foto de 29 megapíxeles se achica`, `${Date.now() - t0} ms`);
    ok(await reconocer() === nombres[K.enorme], `${ancho}: y la reconoce`, nombres[K.enorme]);
    await p.setInputFiles("#foto", falso("rota.jpg"));
    await p.waitForFunction(() => /No pude leer/.test(document.querySelector("#notaFoto").textContent), null, { timeout: 10000 });
    ok(true, `${ancho}: foto ilegible`, await nota());
    p.errores = p.errores.filter(e => !/EncodingError|decode/i.test(e));

    await subir("gris.png");
    await reconocer(); await p.waitForTimeout(2600);
    const nada = await p.locator("#respuestaFoto").innerText();
    ok(/^[\s\S]*Eso no parece un ave[\s\S]*Si hay una, acércala/.test(nada) && !/undefined|Se parece más a/.test(nada), `${ancho}: una foto sin ave lo dice y da el siguiente paso`, nada.split("\n").filter(Boolean).slice(1, 3).join(" "));
    await foto(p, `foto_no_es_ave_${ancho}`);

    await subir("ave_real.jpg");
    await p.click("#mas");
    await foto(p, `encuadre_${ancho}`);
    await reconocer();
    const antes = await pasadas();
    await p.selectOption("#sitio", { label: "Bogotá y la Sabana" });
    await p.waitForFunction(() => /Tuve en cuenta el lugar/.test(document.querySelector("#respuestaFoto").innerText), null, { timeout: 60000 });
    ok(await pasadas() === antes, `${ancho}: el lugar también entra en la foto, sin mirarla otra vez`);
    await p.waitForTimeout(2600);
    await foto(p, `foto_respuesta_${ancho}`);

    // con el modelo demorado: si toca Reconocer antes, espera a ubicar el ave
    await p.evaluate(() => { demora = 1200; });
    await subir("chiquita.png");
    await p.click("#reconocerFoto");
    await respuesta(p, "#respuestaFoto");
    ok(alAve(await cuadro()) < 60, `${ancho}: si toca Reconocer antes, espera a ubicar el ave`);
    // y si la persona ya movió el cuadro, queda donde lo dejó
    await subir("chiquita.png");
    await p.click("#mas");
    const suyo = JSON.stringify(await cuadro());
    await p.waitForTimeout(2200);
    ok(JSON.stringify(await cuadro()) === suyo, `${ancho}: si la persona ya lo movió, no se lo quita`);
    await p.evaluate(() => { demora = 0; });
    ok(!p.errores.length, `${ancho}: sin errores de la página`, p.errores.join(" | "));

    if (ancho === 1280) {
      for (const r of await contraPython(p, falso(""), ["llena.png", "chiquita.png", "girada.jpg", "enorme.jpg", "gris.png", "ave_real.jpg"].map(falso)))
        ok(r.igual && r.cuadro < 0.02 && r.p < 0.05, `${r.foto}: la página responde lo mismo que Python`, `${r.pagina.estado} ${nombres[r.pagina.lista[0].i]}, p a ${r.p.toFixed(4)}, ${r.pagina.caja ? `cuadro a ${(r.cuadro * 100).toFixed(1)} %` : "sin recorte"}`);
      // la entrada del modelo, píxel a píxel, contra PIL
      const r = await p.evaluate(async () => {
        const { entrada } = await import("/mundo/ojo.js"), im = new Image(), lado = 252;
        im.src = URL.createObjectURL(await (await fetch("/falsos/ave_real.jpg")).blob()); await im.decode();
        const c = document.createElement("canvas"); c.width = im.naturalWidth; c.height = im.naturalHeight; c.getContext("2d").drawImage(im, 0, 0);
        const m = Math.min(c.width, c.height), corte = { x: Math.round(m * 0.1), y: Math.round(m * 0.15), ancho: Math.round(m * 0.8) };
        return { corte, x: [...entrada(c, corte, { lado, media: [.5, .5, .5], desv: [.5, .5, .5] })] };
      });
      fs.writeFileSync(path.join(SALIDAS, "foto.json"), JSON.stringify(r));
      const d = +python("-c", `
import json, sys, numpy as np
sys.path.insert(0, "mundo")
from ojo import a_entrada, abrir, encuadrar
r = json.load(open(r"${path.join(SALIDAS, "foto.json")}")); c = r["corte"]
a = a_entrada([encuadrar(abrir(r"${falso("ave_real.jpg")}"), (c["x"], c["y"], c["ancho"]))])
print(np.abs(np.array(r["x"], np.float32).reshape(a.shape) - a).mean())`);
      ok(d < 0.002, "la entrada del modelo es la de Python", `diferencia media ${d.toFixed(5)} de un rango de 2`);
    }
    await p.context().close();
  }
  await b.close(); await s.cerrar();
};
