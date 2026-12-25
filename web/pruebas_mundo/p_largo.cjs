// Grabaciones de 5 y de 7 minutos con las seis aves. La respuesta sale de a poco y se puede cancelar.
const { ok, FINAL, lanzar, abrir, foto, servir, falso } = require("./comun.cjs");

module.exports = async () => {
  const s = await servir(0, {}), b = await lanzar();
  for (const ancho of [390, 1280]) {
    // en el celular, como en uno justo de memoria: por la CPU. En el computador, lo que escoja la página
    const p = await abrir(b, s, { ancho, ruta: ancho === 390 ? "?motor=ligero" : undefined }), seg = t => `${((Date.now() - t) / 1000).toFixed(1)} s`;
    await p.selectOption("#sitio", { label: "Bogotá y la Sabana" });
    await p.evaluate(() => quienCanta.abrirModelo("oido"));
    // Anota cada cambio de la respuesta mientras va a medias, y si las fotos que siguen son las mismas o se volvieron a pintar
    await p.evaluate(() => {
      const r = document.querySelector("#respuesta"), v = window.avances = [];
      new MutationObserver(() => {
        const f = r.querySelector("figure"), clave = f?.dataset.pieza;
        if (r.classList.contains("llena")) v.push({ a: r.getAttribute("aria-busy") === "true", texto: r.querySelector(".texto").innerText.replace(/\s*\n\s*/g, " / "), clave, f, entra: !!r.querySelector(".entra") });
      }).observe(r, { childList: true });
    });
    const t0 = Date.now();
    await p.setInputFiles("#archivo", falso("largo.mp3"));
    await p.waitForSelector("#respuesta.llena[aria-busy=true]", { timeout: 120000 });
    const primera = seg(t0);
    await p.waitForTimeout(300);
    await foto(p, `a_medias_${ancho}`);
    await p.waitForSelector("#respuesta" + FINAL, { timeout: 120000 });
    const final = seg(t0), nota = await p.locator("#notaDetectadas").innerText(), v = await p.evaluate(() => avances.map((x, k) => ({ ...x, f: undefined, misma: k > 0 && x.clave === avances[k - 1].clave && x.f === avances[k - 1].f })));
    ok(v.length > 1 && v.slice(0, -1).every(x => x.a && /Voy en \d+ de 12 tramos/.test(x.texto)) && !v.at(-1).a && !/Voy en/.test(v.at(-1).texto), `${ancho}: la respuesta sale de a poco`, `lo primero a los ${primera}, la final a los ${final}, ${v.length - 1} avances`);
    console.log("        " + v.map(x => x.texto.slice(0, 110)).join("\n        "));
    ok(v.every((x, k) => !k || !x.clave || x.clave !== v[k - 1].clave || x.misma), `${ancho}: si el ave sigue siendo la misma, su foto no se vuelve a pintar`);
    ok(/Voy en \d+ de \d+ tramos/.test(nota), `${ancho}: responde primero y sigue oyendo`, nota);
    await p.waitForFunction(() => !/Voy en/.test(document.querySelector("#notaDetectadas").textContent), null, { timeout: 240000 });
    const total = seg(t0), n = await p.locator("#tramos button").count();
    ok(n >= 40, `${ancho}: ${n} tramos`, `todo en ${total}`);
    console.log("        " + (await p.locator("#listaAves li").allInnerTexts()).map(x => x.replace(/\s*\n+\s*/g, " · ")).join("\n        "));
    const cual = await p.locator("#listaAves li").evaluateAll(v => v.map(x => x.querySelector(".quienes").firstChild.textContent));
    ok(["Copetón", "Cucarachero de pantano"].every(a => cual.includes(a)), `${ancho}: la lista trae las aves que suenan`);
    ok(await p.evaluate(() => { const v = document.querySelector("#pista"); return v.scrollWidth > v.clientWidth; }) === (n * 44 > (ancho === 390 ? 362 : 1192)), `${ancho}: la línea de tiempo se corre de lado si no cabe`);
    const chico = await p.locator("#tramos button").evaluateAll(v => Math.min(...v.map(x => x.getBoundingClientRect().width)));
    ok(chico >= 24, `${ancho}: el tramo más angosto se puede tocar`, `${chico.toFixed(0)} px`);

    // tocar un tramo, un momento de la lista y el dibujo
    const k = 12, ini = await p.evaluate(k => quienCanta.estadoSonido().tramos[k].ini, k);
    await p.locator("#tramos button").nth(k).click();
    await p.waitForTimeout(500);
    let en = await p.evaluate(() => [document.querySelector("#audio").currentTime, document.querySelector("#audio").paused]);
    ok(en[0] >= ini && en[0] < ini + 1.5 && !en[1], `${ancho}: tocar un tramo lo oye desde ahí`, `${ini} s, va en ${en[0].toFixed(1)}`);
    await p.locator("#listaAves .oir").first().click();
    await p.waitForTimeout(500);
    const mejor = await p.evaluate(() => { const [m, s] = document.querySelector("#listaAves .oir").textContent.match(/\d+/g).map(Number); return m * 60 + s; });
    en = await p.evaluate(() => document.querySelector("#audio").currentTime);
    ok(en >= mejor && en < mejor + 1.7, `${ancho}: el mejor momento de la lista suena desde ahí`, `${mejor} s`);
    const visible = await p.evaluate(() => { const g = document.querySelector("#aguja").getBoundingClientRect(), v = document.querySelector("#pista").getBoundingClientRect(); return g.left >= v.left - 1 && g.left <= v.right + 1; });
    ok(visible, `${ancho}: la línea de tiempo sigue a la aguja`);
    await p.evaluate(() => document.querySelector("#audio").pause());
    await foto(p, `largo_${ancho}`);

    // teclado
    await p.locator("#tramos button[tabindex='0']").focus();
    await p.keyboard.press("ArrowRight"); await p.keyboard.press("ArrowRight");
    ok(await p.evaluate(() => [...document.querySelector("#tramos").children].indexOf(document.activeElement)) === k + 2, `${ancho}: con las flechas se camina por los tramos`);
    ok(!p.errores.length, `${ancho}: sin errores de la página`, p.errores.join(" | "));

    // una de 7 minutos, cancelada mientras escucha
    await p.setInputFiles("#archivo", falso("siete_minutos.mp3"));
    ok(await p.locator("#parar").isHidden() || await p.evaluate(() => getComputedStyle(document.querySelector("#parar")).visibility === "hidden"), `${ancho}: el botón de cancelar no se asoma de una vez`);
    await p.waitForFunction(() => /Escuchando \d+ de 12/.test(document.querySelector("#quien").textContent) && getComputedStyle(document.querySelector("#parar")).visibility === "visible", null, { timeout: 60000 });
    const encima = [];
    for (const w of ancho === 390 ? [390, 360, 320] : [1280]) {
      await p.setViewportSize({ width: w, height: 844 });
      encima.push(await p.evaluate(() => { const [a, b] = ["quien", "parar"].map(x => document.querySelector("#" + x).getBoundingClientRect()); return a.right > b.left && a.bottom > b.top; }));
      if (w !== 360) await foto(p, `cancelar_${w}`, false);
    }
    await p.setViewportSize({ width: ancho, height: ancho === 390 ? 844 : 900 });
    ok(!encima.some(Boolean), `${ancho}: el avance y el botón de cancelar no se montan`);
    await p.click("#parar");
    const vacia = () => p.evaluate(() => { const $ = x => document.querySelector(x); return /Graba un canto/.test($("#aviso").textContent) && !$("#respuesta.llena") && ["#parar", "#quien", "#audio", "#detectadas"].every(x => $(x).hidden) && !$("#tramos").childElementCount; });
    ok(await vacia() && await p.evaluate(() => document.activeElement.id) === "grabar", `${ancho}: cancelar deja todo como al principio`);
    await p.waitForTimeout(4000);
    ok(await vacia(), `${ancho}: y después no se pinta nada más`);

    // la misma, hasta la respuesta. El resto se puede dejar sin oír
    await p.setInputFiles("#archivo", falso("siete_minutos.mp3"));
    await p.waitForSelector("#respuesta" + FINAL, { timeout: 120000 });
    ok(/Oí solo los primeros 5 minutos/.test(await p.locator("#respuesta").innerText()) && await p.locator("#tramos button").count() === 60, `${ancho}: de 7 minutos oye los primeros 5 y lo dice`);
    ok(await p.locator("#parar").isHidden(), `${ancho}: con la respuesta lista ya no hay qué cancelar`);
    await p.click("#pararResto");
    await p.waitForTimeout(4000);
    const paro = await p.locator("#notaDetectadas").innerText();
    await p.waitForTimeout(3000);
    ok(/^Paré en \d+ de 60 tramos/.test(paro) && paro === await p.locator("#notaDetectadas").innerText() && await p.locator("#pararResto").isHidden(), `${ancho}: se puede dejar el resto sin oír`, paro);
    await foto(p, `parado_${ancho}`);
    await p.click("#cambiarLugar"); await p.selectOption("#sitio", { label: "España" });
    await p.waitForFunction(() => /España/.test(document.querySelector("#respuesta .abajo").textContent), null, { timeout: 20000 });
    ok(paro === await p.locator("#notaDetectadas").innerText(), `${ancho}: y si cambia el lugar, la respuesta se vuelve a sacar con lo que ya oyó`, (await p.locator("#respuesta h2").innerText()));
    ok(!p.errores.length, `${ancho}: sin errores de la página`, p.errores.join(" | "));
    await p.context().close();

    // dice el lugar cuando ya va en el resto. El modelo de lugar apenas se empieza a bajar, y la respuesta no espera a que lo oiga todo
    if (ancho === 390) {
      const l = await abrir(b, s, { ancho, ruta: "?motor=ligero" });
      await l.setInputFiles("#archivo", falso("largo.mp3"));
      await l.waitForSelector("#respuesta" + FINAL, { timeout: 120000 });
      const t1 = Date.now();
      await l.selectOption("#sitio", { label: "Bogotá y la Sabana" });
      await l.waitForFunction(() => /Bogotá/.test(document.querySelector("#respuesta .abajo").textContent), null, { timeout: 120000 });
      const cuanto = seg(t1), iba = await l.locator("#notaDetectadas").innerText();
      await l.waitForTimeout(6000);
      const sigue = await l.locator("#notaDetectadas").innerText();
      ok(/Voy en/.test(iba) && iba !== sigue && !l.errores.length, `${ancho}: si dice el lugar después, responde de una vez y luego sigue oyendo`, `en ${cuanto}. ${iba} ${sigue}`);
      await l.context().close();
    }

    // 9,5 s: el último tramo se monta sobre el anterior, y la línea de tiempo queda pareja
    const q = await abrir(b, s, { ancho, calib: { filo: 2 } });
    await q.click("#cantos .fila button:nth-child(6)");
    await q.waitForSelector("#respuesta" + FINAL, { timeout: 120000 });
    const cajas = await q.evaluate(() => { const { tramos, dura } = quienCanta.estadoSonido(), a = document.querySelector("#tramos").clientWidth; return { dura, v: [...document.querySelectorAll("#tramos button")].map((x, k) => ({ ini: tramos[k].ini, desde: x.offsetLeft / a * dura, hasta: (x.offsetLeft + x.offsetWidth) / a * dura })) }; });
    ok(cajas.v.length === 2 && cajas.v[1].ini < 5 && cajas.v.every((c, k) => Math.abs(c.desde - (k ? cajas.v[k - 1].hasta : 0)) < 0.1) && Math.abs(cajas.v[1].hasta - cajas.dura) < 0.1 && !q.errores.length, `${ancho}: si el último tramo se monta sobre el anterior, la línea de tiempo queda pareja`, cajas.v.map(c => `empieza en ${c.ini.toFixed(2)}, dibujado hasta ${c.hasta.toFixed(2)}`).join("; "));
    await q.context().close();
  }
  await b.close(); await s.cerrar();
};
