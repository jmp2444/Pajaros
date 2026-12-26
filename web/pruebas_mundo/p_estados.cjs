// Cada estado de la respuesta, a 390 y a 1280 píxeles, con su captura.
const { canto, ok, lanzar, abrir, foto, respuesta, FINAL, servir, falso } = require("./comun.cjs");
const subir = async (p, f) => { await p.setInputFiles("#archivo", falso(f)); };

module.exports = async () => {
  const s = await servir(0, {}), b = await lanzar();
  for (const ancho of [390, 1280]) {
    const nueva = async o => { const p = await abrir(b, s, { ancho, ...o }); await p.selectOption("#sitio", { label: "Bogotá y la Sabana" }); return p; };
    const cerrar = async p => { ok(!p.errores.length, `${ancho}: sin errores de la página`, p.errores.join(" | ")); await p.context().close(); };

    // descarga con la red lenta: avance real en MB
    s.control.freno = 4e6;
    let p = await abrir(b, s, { ancho });
    await foto(p, `inicio_${ancho}`, false);
    await foto(p, `inicio_completo_${ancho}`);
    await canto(p);
    await p.waitForFunction(() => /[1-9]\d,\d de/.test(document.querySelector("#bajadaTexto").textContent), null, { timeout: 60000 });
    const texto = await p.locator("#bajadaTexto").innerText(), barra = await p.evaluate(() => document.querySelector("#bajadaBarra").value);
    const [van, total] = texto.match(/[\d,]+/g).map(v => +v.replace(",", "."));
    ok(Math.abs(van / total - barra) < 0.02 && total > 70, `${ancho}: bajando el modelo, con avance real`, `${texto} barra ${barra.toFixed(2)}`);
    await foto(p, `bajando_${ancho}`, false);
    s.control.freno = 0;
    await respuesta(p);
    ok(await p.locator("#bajada").isHidden() && await p.locator("#primera").isHidden(), `${ancho}: el aviso de descarga se quita al terminar`);
    await cerrar(p);

    p = await nueva({});
    await canto(p);
    let t = await respuesta(p);
    ok(/Copetón/.test(t) && /Zonotrichia capensis/.test(t) && /\d+\s%/.test(t) && /Tuve en cuenta el lugar: Bogotá/.test(t), `${ancho}: ave`, t.split("\n").filter(Boolean)[1]);
    const letrero = await p.evaluate(() => { const q = document.querySelector("#quien").getBoundingClientRect(); return [q.top - document.querySelector("nav").getBoundingClientRect().bottom, innerHeight - q.bottom].map(Math.round); });
    ok(letrero.every(x => x >= 0), `${ancho}: al llegar la respuesta se ve el letrero con el nombre, sin taparlo las pestañas`, `a ${letrero[0]} px de ellas`);
    await foto(p, `llega_${ancho}`, false);
    ok(await p.locator("#respuesta .opciones li").count() === 5 && await p.locator("#respuesta figcaption a").count() >= 1, `${ancho}: 5 parecidas y foto con crédito`);
    await foto(p, `ave_${ancho}`);
    await canto(p, "amenazada");
    await p.waitForFunction(() => /Cistothorus/.test(document.querySelector("#respuesta .cientifico")?.textContent), null, { timeout: 60000 });
    t = await respuesta(p);
    ok(/amenazada: en peligro/.test(t) && /No reproduzcas su canto/.test(t) && /lugar exacto/.test(t), `${ancho}: aviso de especie amenazada`);
    const donde = await p.locator("#respuesta .opciones small").allInnerTexts();
    ok(donde[0] === "Cistothorus apolinari" && donde.slice(1).some(x => /, .* allí$/.test(x)), `${ancho}: de una amenazada no dice si es común allí, de las otras sí`, donde.join(" | "));
    await foto(p, `amenazada_${ancho}`);
    await subir(p, "silencio.wav");
    t = await respuesta(p);
    ok(/No se oye nada/.test(t), `${ancho}: silencio`);
    await foto(p, `silencio_${ancho}`);
    await subir(p, "corto.wav");
    await p.waitForTimeout(600);
    ok(/No se oye nada/.test(await respuesta(p)), `${ancho}: menos de medio segundo`);
    await subir(p, "no_es_audio.mp3");
    await p.waitForFunction(() => /No pude leer/.test(document.querySelector("#aviso").textContent), null, { timeout: 10000 });
    ok(await p.locator("#respuesta.llena").count() === 0, `${ancho}: archivo ilegible`, (await p.locator("#aviso").innerText()).replace(/\n/g, " "));
    await foto(p, `ilegible_${ancho}`, false);
    p.errores = p.errores.filter(e => !/decode|EncodingError/i.test(e));
    await subir(p, "veinticinco_minutos.mp3");
    await p.waitForFunction(() => /25 minutos/.test(document.querySelector("#aviso").textContent), null, { timeout: 10000 });
    ok(true, `${ancho}: archivo de 25 minutos, sin abrirlo`, (await p.locator("#aviso").innerText()).replace(/\n/g, " "));

    // lo que no es un ave
    for (const f of ancho === 390 ? ["esc_dog"] : ["esc_dog", "esc_frog", "esc_crickets", "esc_insects", "esc_cat", "esc_cow", "esc_engine", "esc_chainsaw", "esc_siren", "esc_laughing", "esc_rain", "esc_wind", "esc_footsteps"]) {
      await p.evaluate(() => { document.querySelector("#respuesta").classList.remove("llena"); });
      await subir(p, f + ".wav");
      await p.waitForSelector(`#respuesta${FINAL} h2`, { timeout: 60000 });
      const h = await p.locator("#respuesta h2").first().innerText(), c = await p.locator("#respuesta .corta").first().innerText().catch(() => "");
      if (f === "esc_dog") { ok(h === "Eso no parece un ave" && /perro/.test(c), `${ancho}: no es un ave`, c); await p.waitForTimeout(2400); await foto(p, `no_es_ave_${ancho}`); }
      else console.log(`        ${f}: ${h}. ${c}`);
    }
    for (const f of ["video.mp4", "canto3.m4a"]) {
      await p.evaluate(() => { document.querySelector("#respuesta").classList.remove("llena"); });
      await subir(p, f);
      await p.waitForSelector(`#respuesta${FINAL} .cientifico`, { timeout: 60000 });
      const n = await p.locator("#respuesta .cientifico").innerText();
      ok(n === (f === "video.mp4" ? "Cistothorus apolinari" : "Turdus fuscater"), `${ancho}: ${f} se lee y responde`, n);
    }
    await cerrar(p);

    p = await nueva({ calib: { umbral_ave: 2 } });
    await canto(p);
    t = await respuesta(p);
    ok(/Quizá · /.test(t) && /No estoy seguro/.test(t), `${ancho}: quizá`);
    const suenan = await p.locator("#listaAves small").allInnerTexts(), tramos = await p.locator("#tramos button.duda").evaluateAll(v => v.map(x => x.title));
    ok(suenan.length && suenan.every(x => /^Quizá suena en \d de 2 tramos, .*\d\s%$/.test(x)) && tramos.length && tramos.every(x => /: quizá /.test(x)), `${ancho}: y la lista de la grabación tampoco lo da por seguro`, [...suenan, ...tramos].join(" | "));
    await foto(p, `quiza_${ancho}`);
    await cerrar(p);
    p = await nueva({ calib: { umbral_ave: 2, umbral_quiza: 2 } });
    await canto(p);
    t = await respuesta(p);
    ok(/No la conozco/.test(t) && /Las 5 más parecidas/.test(t), `${ancho}: no la conozco`);
    await foto(p, `no_la_conozco_${ancho}`);
    await cerrar(p);
  }
  await b.close(); await s.cerrar();
};
