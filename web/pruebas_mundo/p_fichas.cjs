// El resumen y el canto de cada ave: de dónde salen, que no se pida nada antes de tiempo y qué pasa cuando algo falta.
// El audio de Xeno-canto siempre es simulado.
const { ok, lanzar, abrir, foto, respuesta, servir, fs, path, RAIZ } = require("./comun.cjs");
const MUNDO = path.join(RAIZ, "web/publico/mundo"), leer = f => JSON.parse(fs.readFileSync(path.join(MUNDO, f), "utf8"));
const MP3 = fs.readFileSync(path.join(RAIZ, "web/publico/cantos/canto6.mp3"));

module.exports = async () => {
  const E = leer("especies.json"), F = fs.readdirSync(path.join(MUNDO, "fichas")).map(f => parseInt(f)).sort((a, b) => a - b).flatMap(k => leer(`fichas/${k}.json`));
  ok(F.length === E.n.length, "hay una ficha por especie", `${F.length}`);
  const amenazada = i => /^(VU|EN|CR)/.test(E.categorias[E.u[i]]), cual = f => F.findIndex((x, i) => f(x, i) && !amenazada(i) && E.es[i]);
  const s = await servir(0, {}), b = await lanzar(), xeno = [];
  let caido = false;
  const nueva = async (ancho, mas = {}) => {
    const p = await abrir(b, s, { ancho, contexto: { serviceWorkers: "block" }, ...mas });
    await p.route("https://xeno-canto.org/**", r => { xeno.push(r.request().url()); return caido ? r.abort() : r.fulfill({ contentType: "audio/mpeg", body: MP3 }); });
    return p;
  };
  const trozos = () => s.pedidos.filter(x => /\/fichas\//.test(x.ruta)).map(x => x.ruta), suena = (p, q) => p.evaluate(q => { const a = document.querySelector(q); return a ? !a.paused : null; }, q);
  const abrirFicha = async (p, i) => {
    await p.click("#t-aves"); await p.fill("#buscar", E.n[i]); await p.waitForTimeout(250);
    await p.click("#listaTodas li:first-child button"); await p.waitForTimeout(300);
    return p.locator("#fichaCuerpo").innerText();
  };

  for (const ancho of [390, 1280]) {
    const p = await nueva(ancho), copeton = E.n.indexOf("Zonotrichia capensis"), f = F[copeton], antes = trozos().length;
    await p.selectOption("#sitio", { label: "Bogotá y la Sabana" });
    ok(trozos().length === antes, `${ancho}: sin una respuesta no se baja ningún trozo`);
    await p.click("#cantos .fila button:nth-child(6)");
    const t = await respuesta(p), van = trozos().slice(antes);
    ok(t.includes(f.texto) && /Texto recortado de Wikipedia, CC BY-SA 4\.0/.test(t), `${ancho}: la respuesta trae el resumen y su crédito`, f.texto);
    ok(await p.locator(`#respuesta .sobre a[href="${f.enlace}"]`).count() === 1 && await p.locator('#respuesta .sobre a[href="https://creativecommons.org/licenses/by-sa/4.0/deed.es"]').count() >= 1, `${ancho}: con enlace al artículo y a la licencia`);
    ok(van.length === new Set(van).size && van.length <= 2 && van.includes(`/mundo/fichas/${Math.floor(copeton / E.trozo)}.json`), `${ancho}: baja solo el trozo que necesita`, van.join(", "));
    ok(t.includes(`Grabación: ${f.canto.autor}, en Xeno-canto, ${f.canto.licencia}.`) && await p.locator(`#respuesta .canto a[href="${f.canto.pagina}"]`).count() === 1, `${ancho}: el canto dice de quién es, con qué licencia y dónde está`, `${f.canto.autor}, ${f.canto.licencia}`);
    ok(!xeno.length, `${ancho}: a Xeno-canto no se le ha pedido nada`);
    await foto(p, `con_ficha_${ancho}`);

    // oír el canto de referencia, sin que suene encima de la grabación
    await p.evaluate(() => document.querySelector("#audio").play()); await p.waitForTimeout(300);
    ok(await suena(p, "#audio"), `${ancho}: suena la grabación`);
    await p.focus("#respuesta .canto button"); await p.keyboard.press("Enter");
    await p.waitForFunction(() => document.querySelector("#respuesta .canto audio")?.currentTime > 0.2, null, { timeout: 15000 });
    ok(new Set(xeno).size === 1 && xeno[0] === f.canto.url && !await suena(p, "#audio"), `${ancho}: al tocar suena el canto y la grabación se calla`);
    ok(await p.evaluate(() => document.activeElement.tagName) === "AUDIO", `${ancho}: el teclado queda en el reproductor`);
    await foto(p, `oyendo_canto_${ancho}`);
    await p.evaluate(() => document.querySelector("#audio").play()); await p.waitForTimeout(300);
    ok(!await suena(p, "#respuesta .canto audio"), `${ancho}: si vuelve la grabación, se calla el canto`);
    // con otra fecha la respuesta se pinta de nuevo: lo que ya estaba se conserva
    await p.evaluate(() => { document.querySelector("#respuesta .canto audio").play(); document.querySelector("#respuesta .sobre").dataset.marca = "1"; });
    await p.click("#cambiarLugar"); await p.fill("#fecha", "2026-06-15"); await p.waitForTimeout(900);
    ok(await p.locator("#respuesta .sobre[data-marca]").count() === 1 && await suena(p, "#respuesta .canto audio"), `${ancho}: al cambiar la fecha el canto sigue sonando`);
    await p.click("#t-aves"); await p.waitForTimeout(200);
    ok(!await suena(p, "#respuesta .canto audio"), `${ancho}: al cambiar de pestaña se calla`);

    // la ficha de otra ave
    const otra = cual((x, i) => x.canto?.tipo === "llamado" && x.fuente === 0 && i > 5000), texto = await abrirFicha(p, otra);
    ok(texto.includes(F[otra].texto) && /▶ Oír su llamado/.test(texto), `${ancho}: la ficha también trae resumen y canto`, E.es[otra]);
    await p.locator("#ficha .canto button").scrollIntoViewIfNeeded(); await foto(p, `ficha_canto_${ancho}`, false);
    await p.click("#ficha .canto button"); await p.waitForFunction(() => document.querySelector("#ficha audio")?.currentTime > 0.1, null, { timeout: 15000 });
    await p.evaluate(() => { window.suyo = document.querySelector("#ficha audio"); });
    await p.keyboard.press("Escape"); await p.waitForTimeout(200);
    ok(await p.evaluate(() => suyo.paused && !document.querySelector("#fichaCuerpo").childElementCount), `${ancho}: al cerrar la ficha el canto se calla`);

    // el audio no carga
    caido = true;
    await abrirFicha(p, otra); await p.click("#ficha .canto button");
    await p.waitForFunction(() => /no cargó/.test(document.querySelector("#ficha .canto").innerText), null, { timeout: 15000 });
    ok(await p.evaluate(u => document.activeElement.href === u && /Óyelo en Xeno-canto/.test(document.activeElement.textContent), F[otra].canto.pagina), `${ancho}: si el canto no carga, queda el enlace a Xeno-canto`, (await p.locator("#ficha .canto").innerText()).replace(/\n/g, " "));
    await foto(p, `canto_no_carga_${ancho}`, false);
    caido = false;
    await p.keyboard.press("Escape");

    if (ancho === 1280) {
      for (const [k, dice] of [[1, /Traducción de BirdNET\+ Taxonomy v0\.5, de Wikipedia en inglés, CC BY-SA 4\.0/], [2, /Dato de Wikidata, CC0/]]) {
        const i = cual(x => x.fuente === k), t = await abrirFicha(p, i);
        ok(dice.test(t) && t.includes(F[i].texto), `el crédito cambia con la fuente: ${E.fuentes[k][1]}`, E.n[i]);
        await p.keyboard.press("Escape");
      }
      const sinCanto = cual(x => x.texto && !x.canto), t = await abrirFicha(p, sinCanto);
      ok(!/▶/.test(t) && t.includes(F[sinCanto].texto), "sin canto conocido no sale el botón", E.n[sinCanto]);
      await p.keyboard.press("Escape");
      const nada = cual(x => !x.texto && !x.canto);
      if (nada >= 0) { await abrirFicha(p, nada); ok(await p.locator("#ficha .sobre").isHidden(), "de la que no se sabe nada no sale nada raro", E.n[nada]); await p.keyboard.press("Escape"); }
    }
    // amenazada: ni botón ni enlace, y dice por qué
    const triste = E.n.indexOf("Cistothorus apolinari"), u = await abrirFicha(p, triste);
    ok(F[triste].canto && !/▶/.test(u) && !await p.locator('#ficha a[href*="xeno-canto"]').count() && /por eso aquí no lo pongo/.test(u) && u.includes(F[triste].texto), `${ancho}: de una amenazada no se pone el canto y se dice por qué`);
    await foto(p, `ficha_amenazada_${ancho}`, false);
    ok(!p.errores.length, `${ancho}: sin errores de la página`, p.errores.join(" | "));
    await p.context().close();
    xeno.length = 0;
  }

  // sin los trozos la respuesta sale igual, y cuando vuelve la red se piden otra vez
  s.control.caida = /\/fichas\//;
  const p = await nueva(390);
  await p.click("#cantos .fila button:nth-child(6)");
  const t = await respuesta(p);
  ok(/Zonotrichia capensis/.test(t) && await p.locator("#respuesta .opciones li").count() === 5 && await p.locator("#respuesta .sobre").isHidden(), "sin el trozo la respuesta sale igual, sin resumen ni canto");
  s.control.caida = null;
  const otra = await abrirFicha(p, E.n.indexOf("Zonotrichia capensis"));
  ok(/Texto recortado de Wikipedia/.test(otra), "al volver la red, la ficha sí lo trae");
  ok(!p.errores.length, "sin errores de la página", p.errores.join(" | "));
  await p.context().close();
  await b.close(); await s.cerrar();
};
