// El motor completo, con un servidor de mentira: se ofrece, se usa, y si falla sigue el del navegador.
const { ok, lanzar, abrir, foto, respuesta, FINAL, subirFoto, servir, falso, fs, EJEMPLO, RAIZ, path } = require("./comun.cjs");
// Ancho y alto de un JPEG, sin abrirlo
const medidas = b => { for (let i = 2; ; i += 2 + b.readUInt16BE(i + 2)) if (b[i + 1] >= 0xC0 && b[i + 1] <= 0xC2) return [b.readUInt16BE(i + 7), b.readUInt16BE(i + 5)]; };
const datos = JSON.parse(fs.readFileSync(path.join(RAIZ, "web/publico/mundo/especies.json"), "utf8"));

module.exports = async () => {
  const s = await servir(0, { completo: structuredClone(EJEMPLO) }), b = await lanzar(), C = s.control.completo;
  C.sonido.lista[0].i = C.sonido.momentos[0].i = datos.n.indexOf("Semnornis ramphastinus");
  C.foto.lista[0].i = datos.n.indexOf("Colibri coruscans");
  for (const ancho of [390, 1280]) {
    s.recibidos.length = 0;
    const p = await abrir(b, s, { ancho });
    await p.waitForSelector("#completo:not([hidden])", { timeout: 5000 });
    ok(await p.isChecked("#usarCompleto"), `${ancho}: abierta desde este computador, el motor completo arranca prendido`);
    ok(/red más grande/.test(await p.locator("#notaCompleto").innerText()), `${ancho}: dice que usa la red grande de fotos`, await p.locator("#notaCompleto").innerText());
    await foto(p, `completo_oferta_${ancho}`, false);
    await p.click("#completo");
    await p.setInputFiles("#archivo", falso("esc_dog.wav"));
    await respuesta(p);
    ok(s.recibidos.length === 0, `${ancho}: sin prenderlo no se le manda nada`);
    await p.click("#completo");
    await p.waitForFunction(() => /Semnornis/.test(document.querySelector("#respuesta .cientifico")?.textContent), null, { timeout: 10000 });
    ok(s.recibidos[0]?.que === "sonido" && s.recibidos[0].nombre === "esc_dog.wav" && s.recibidos[0].contenido.equals(fs.readFileSync(falso("esc_dog.wav"))), `${ancho}: al prenderlo vuelve a preguntar, con el archivo tal cual`);
    ok(!s.recibidos[0].lat && /^\d{4}-\d\d-\d\d$/.test(s.recibidos[0].fecha), `${ancho}: sin lugar no manda lat ni lon`, `fecha ${s.recibidos[0].fecha}`);
    ok(/motor completo/.test(await p.locator("#privado").innerText()), `${ancho}: dice a dónde va el audio`, await p.locator("#privado").innerText());
    await p.selectOption("#sitio", { label: "Huila" });
    await p.waitForFunction(() => /lugar: Huila/.test(document.querySelector("#respuesta").innerText), null, { timeout: 10000 });
    const u = s.recibidos.at(-1);
    ok(u.lat === "2.93" && u.lon === "-75.28" && JSON.parse(u.puntos).length === 2, `${ancho}: con lugar manda lat, lon y los demás puntos`, `${u.lat}, ${u.lon}`);
    await p.waitForTimeout(2500);
    await foto(p, `completo_respuesta_${ancho}`);
    ok(await p.locator("#tramos .c1").count() === 1, `${ancho}: los momentos del motor completo van a la línea de tiempo`);

    await p.click("#t-foto");
    ok(await p.locator("#fotoLista").isVisible(), `${ancho}: con el motor completo hay foto aunque la página no traiga modelo`);
    const cuadro = () => p.evaluate(() => { const { im, ...c } = quienCanta.encuadreActual(); return { ...c, w: im.width, h: im.height }; });
    const reconocer = async () => {
      await p.evaluate(() => document.querySelector("#respuestaFoto").classList.remove("llena"));
      await p.click("#reconocerFoto");
      return [await respuesta(p, "#respuestaFoto"), s.recibidos.at(-1)];
    };
    // la foto va entera, sin caja, y el motor dice dónde recortó
    await subirFoto(p, falso("chiquita.png"));
    let [t, f] = await reconocer(), c = await cuadro();
    ok(f.que === "foto" && medidas(f.contenido).join() === "1600,1200" && !("caja" in f) && f.lat === "2.93", `${ancho}: manda la foto entera en JPEG, sin caja`, `${medidas(f.contenido).join(" x ")}, ${(f.bytes / 1e3).toFixed(0)} kB`);
    ok(/Colibri coruscans/.test(t) && /Quizá/.test(t), `${ancho}: muestra lo que respondió`);
    ok(/mismas redes de la página/.test(await p.locator("#notaCompleto").innerText()), `${ancho}: si respondió sin la red grande, lo dice`, await p.locator("#notaCompleto").innerText());
    ok(Math.abs(c.x - 960) < 1 && Math.abs(c.y - 120) < 1 && Math.abs(c.ancho - 480) < 1, `${ancho}: el cuadro se va a donde miró el motor`, `${c.x.toFixed(0)}, ${c.y.toFixed(0)}, ${c.ancho.toFixed(0)}`);
    await foto(p, `completo_foto_${ancho}`);
    // si la persona mueve el cuadro, va en fracciones: x sobre el ancho, y sobre el alto y lado sobre el lado menor
    await p.click("#centrar"); await p.click("#mas"); await p.click("#mas");
    c = await cuadro();
    [t, f] = await reconocer();
    const [x, y, lado] = f.caja.split(",").map(Number);
    ok(Math.abs(x - c.x / 1600) < 1e-4 && Math.abs(y - c.y / 1200) < 1e-4 && Math.abs(lado - c.ancho / 1200) < 1e-4, `${ancho}: si la persona movió el cuadro, lo manda`, f.caja);
    ok(JSON.stringify(await cuadro()) === JSON.stringify(c), `${ancho}: y no se lo quita`);
    // las muy grandes van a 2.048 px. Si el motor no recortó, el cuadro queda en el centro
    C.foto.recorte = null;
    await subirFoto(p, falso("enorme.jpg"));
    [t, f] = await reconocer(); c = await cuadro();
    ok(medidas(f.contenido).join() === "2048,2048" && !("caja" in f) && c.ancho === c.w, `${ancho}: una de 29 megapíxeles va a 2.048 de lado`, `${(f.bytes / 1e3).toFixed(0)} kB`);
    C.foto.recorte = EJEMPLO.foto.recorte;

    // si se cae, sigue el del navegador y lo cuenta
    C.falla = true;
    await p.click("#t-sonido");
    await p.setInputFiles("#archivo", falso("esc_dog.wav"));
    await p.waitForFunction(c => /no parece un ave/.test(document.querySelector(`#respuesta${c} h2`)?.textContent), FINAL, { timeout: 60000 });
    ok(/no respondió/.test(await p.locator("#notaCompleto").innerText()), `${ancho}: si se cae, sigue el del navegador y lo dice`, await p.locator("#notaCompleto").innerText());
    C.falla = false;
    await p.reload(); await p.waitForFunction(() => window.quienCanta?.listo); await p.waitForSelector("#completo:not([hidden])");
    ok(await p.isChecked("#usarCompleto"), `${ancho}: recuerda la elección`);
    await p.context().close();
  }
  // los cinco estados con la misma forma
  const p = await abrir(b, s, {});
  await p.waitForSelector("#completo:not([hidden])");
  for (const [r, espera] of [[{ estado: "no_es_ave", lista: C.sonido.lista, otra: "una rana arborícola" }, /Eso no parece un ave[\s\S]*Suena más a una rana arborícola/], [{ estado: "no_la_conozco", lista: C.sonido.lista }, /No la conozco/], [{ estado: "vacio" }, /No se oye nada/], [{ estado: "no_es_ave", lista: C.sonido.lista, otra: "Canis familiaris" }, /un perro/],
    // etiquetas que solo tiene el motor completo, y una respuesta sin nombre
    [{ estado: "no_es_ave", lista: C.sonido.lista, otra: "Fixed-wing_aircraft_and_airplane" }, /Suena más a un avión\./], [{ estado: "no_es_ave", lista: C.sonido.lista, otra: "Allobates olfersioides" }, /Suena más a una rana o un sapo\./],
    [{ estado: "no_es_ave", lista: C.sonido.lista, otra: "" }, /Eso no parece un ave\s+Si hay una, acércate/]]) {
    C.sonido = r;
    await p.evaluate(() => document.querySelector("#respuesta").classList.remove("llena"));
    await p.setInputFiles("#archivo", falso("esc_dog.wav"));
    const t = await respuesta(p);
    ok(espera.test(t), `estado ${r.estado} del motor completo`, t.split("\n").filter(Boolean).slice(0, 2).join(" "));
  }
  await p.context().close();
  // sin servidor no aparece nada
  s.control.completo = null;
  const q = await abrir(b, s, {}); await q.waitForTimeout(800);
  ok(await q.locator("#completo").isHidden(), "sin motor completo no se ofrece");
  await b.close(); await s.cerrar();
};
