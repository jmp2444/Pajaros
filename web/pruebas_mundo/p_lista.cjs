// El buscador sobre las 11.131 especies: que encuentre y que no se trabe.
const { ok, lanzar, abrir, foto, servir, mediana, fs, path, RAIZ } = require("./comun.cjs");
module.exports = async () => {
  const s = await servir(0, { ojo: true }), b = await lanzar();
  for (const ancho of [390, 1280]) {
    const p = await abrir(b, s, { ancho, ruta: "#las-aves" });
    // como un celular de gama media: la CPU 6 veces más lenta
    const cdp = await p.context().newCDPSession(p);
    if (ancho === 390) await cdp.send("Emulation.setCPUThrottlingRate", { rate: 6 });
    const filas = () => p.locator("#listaTodas li").count(), nombres = () => p.locator("#listaTodas em").evaluateAll(v => v.slice(0, 5).map(x => x.textContent));
    ok(await filas() <= 80, `${ancho}: no pinta las 11.131 filas`, `${await filas()} en la página`);
    ok(/11\.131 aves/.test(await p.locator("#cuantas").innerText()), `${ancho}: dice cuántas hay`);
    const numero = t => +t.replace(/\./g, ""), lema = numero((await p.locator("#lema").innerText()).match(/[\d.]+/)[0]);
    const [canto, porFoto] = (await p.locator("#resumenLista").innerText()).match(/Conozco ([\d.]+) por su canto y ([\d.]+) por foto/).slice(1).map(numero);
    ok(lema >= Math.max(canto, porFoto) && lema <= canto + porFoto, `${ancho}: la portada cuenta las que conoce por canto o por foto`, `${lema}: ${canto} y ${porFoto}`);
    const { examen } = JSON.parse(fs.readFileSync(path.join(RAIZ, "web/publico/mundo/calibracion.json"), "utf8")), dice = await p.locator("#resumenLista").innerText(), por = v => `${Math.round(100 * v)}`;
    if (examen) ok(new RegExp(`${por(examen.sonido)}\\s?% de los cantos y el ${por(examen.foto)}\\s?% de las fotos`).test(dice) && dice.includes(examen.especies.toLocaleString("es-CO")), `${ancho}: cuenta cómo le fue en el examen`, dice.split(". ").slice(-2).join(". "));
    const tiempos = [];
    const busca = async (t, espera) => {
      const ms = await p.evaluate(t => new Promise(l => { const i = document.querySelector("#buscar"); i.value = t; const o = new MutationObserver(() => { o.disconnect(); requestAnimationFrame(() => l(performance.now() - t0)); }); o.observe(document.querySelector("#listaTodas"), { childList: true }); const t0 = performance.now() + 120; i.dispatchEvent(new Event("input")); }), t);
      tiempos.push(ms);
      const n = await nombres();
      ok(espera ? n.slice(0, 3).includes(espera) : true, `${ancho}: "${t}"`, `${(await p.locator("#cuantas").innerText())}. ${n.slice(0, 3).join(", ")}`);
    };
    await busca("copeton", "Zonotrichia capensis");
    await busca("COLIBRÍ CHILLÓN", "Colibri coruscans");
    await busca("zonotrichia cap", "Zonotrichia capensis");
    await busca("rufous collared sparrow", "Zonotrichia capensis");
    await busca("condor", "Vultur gryphus");
    await busca("turpial dorsidorado", "Icterus chrysater");           // en Colombia es el toche
    // el mismo nombre puede ser de dos aves: la garza real de Colombia es blanca y la de España, gris
    await busca("garza real", "Ardea alba"); await busca("garza real ", "Ardea cinerea");
    ok(/^Garza real[^]*Ardea alba/.test(await p.locator("#listaTodas li").nth(0).innerText()) && /^Garza real[^]*Ardea cinerea/.test(await p.locator("#listaTodas li").nth(1).innerText()), `${ancho}: "garza real" muestra las dos, cada una con su nombre científico`);
    if (ancho === 390) await foto(p, "garza_real_390", false);
    await busca("a");
    await busca("xyzxyz");
    ok(/Ninguna ave se llama así/.test(await p.locator("#cuantas").innerText()), `${ancho}: si no hay, lo dice`);
    ok(mediana(tiempos) < (ancho === 390 ? 500 : 100), `${ancho}: buscar es rápido${ancho === 390 ? " con la CPU 6 veces más lenta" : ""}`, tiempos.map(v => v.toFixed(0)).join(", ") + " ms");
    await p.fill("#buscar", ""); await p.waitForTimeout(400);
    for (const [f, dice] of [["sonido", "Por su canto"], ["foto", "Por foto"], ["ninguna", /No la reconozco|Extinta/]]) {
      await p.click(`label:has([value=${f}])`); await p.waitForTimeout(300);
      const v = await p.locator("#listaTodas .insignias").first().innerText();
      ok(v.match(dice), `${ancho}: filtro ${f}`, `${await p.locator("#cuantas").innerText()}`);
    }
    await p.fill("#buscar", "raphus cucullatus"); await p.waitForTimeout(400);
    await p.click("label:has([value=todas])"); await p.waitForTimeout(300);
    ok(/Raphus cucullatus/.test(await p.locator("#listaTodas li").first().innerText()) && /Extinta/.test(await p.locator("#listaTodas li").first().innerText()), `${ancho}: una extinta lo dice`);
    await p.fill("#buscar", "");
    await p.waitForTimeout(700);
    const antes = await filas();
    await p.evaluate(() => scrollTo(0, document.body.scrollHeight)); await p.waitForTimeout(900);
    ok(antes >= 12 && await filas() > antes, `${ancho}: al bajar trae más`, `${antes} y luego ${await filas()} filas`);
    await p.evaluate(() => scrollTo(0, 0));
    await cdp.send("Emulation.setCPUThrottlingRate", { rate: 1 });
    await p.fill("#buscar", "tangara"); await p.waitForTimeout(1500);
    await foto(p, `lista_${ancho}`, false);
    await p.fill("#buscar", "crax alberti"); await p.waitForTimeout(400);
    await p.locator("#listaTodas button").first().click(); await p.waitForTimeout(1200);
    const f = await p.locator("#ficha").innerText();
    ok(/Crax alberti/.test(f) && /amenazada/.test(f) && !/Xeno-canto/.test(f), `${ancho}: la ficha de una amenazada avisa y no ofrece su canto`);
    await foto(p, `ficha_${ancho}`, false);
    await p.keyboard.press("Escape");
    ok(!await p.evaluate(() => document.querySelector("#ficha").open), `${ancho}: Escape cierra la ficha`);
    ok(!p.errores.length, `${ancho}: sin errores de la página`, p.errores.join(" | "));
    await p.context().close();
  }
  await b.close(); await s.cerrar();
};
