// Lo que no se ve en una captura: teclado, foco, nombres, contraste, tamaño de los botones y nada cortado.
const { ok, lanzar, abrir, respuesta, FINAL, servir, falso, fs, foto, path, RAIZ } = require("./comun.cjs");
const AXE = fs.readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");

const axe = async (p, donde) => {
  await p.evaluate(AXE);
  const v = await p.evaluate(async () => (await axe.run(document, { runOnly: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] })).violations.map(x => `${x.id}: ${x.nodes.slice(0, 3).map(n => `${n.target} ${n.any[0]?.message || ""}`).join(" ; ")}`));
  ok(!v.length, `axe sin problemas en ${donde}`, v.join(" || "));
};
// Botones y enlaces sueltos de menos de 44 px, y textos que se salen
const chicos = p => p.evaluate(() => [...document.querySelectorAll("button, select, summary, input:not([type=file]):not([type=radio]):not([type=checkbox]), .boton, .filtros span, [role=tab]")]
  .filter(x => x.checkVisibility({ visibilityProperty: true }) && !x.closest("#tramos") && !x.classList.contains("de-texto"))
  .map(x => [x.id || x.className || x.textContent.slice(0, 20), x.getBoundingClientRect()]).filter(([, r]) => r.width && (r.height < 43.5 || r.width < 43.5)).map(([n, r]) => `${n} ${r.width.toFixed(0)}x${r.height.toFixed(0)}`));
const salidos = p => p.evaluate(() => {
  const v = [];
  if (document.documentElement.scrollWidth > innerWidth) v.push(`la página mide ${document.documentElement.scrollWidth} de ${innerWidth}`);
  for (const x of document.querySelectorAll("main *, .titulo *, footer *, dialog[open] *")) {
    if (!x.checkVisibility() || x.closest("#pista, .solo-lector, select, svg, .mini") || !x.textContent.trim()) continue;
    const r = x.getBoundingClientRect();
    if (r.width > 2 && (r.right > innerWidth + 1 || r.left < -1)) v.push(`${x.tagName}.${x.className} ${r.left.toFixed(0)}..${r.right.toFixed(0)}`);
  }
  return v.slice(0, 5);
});

module.exports = async () => {
  const s = await servir(0, { ojo: true }), b = await lanzar();
  for (const ancho of [320, 390, 768, 1280]) {
    const p = await abrir(b, s, { ancho, contexto: { serviceWorkers: "block" }, antes: p => p.route("https://xeno-canto.org/**", r => r.fulfill({ contentType: "audio/mpeg", path: path.join(RAIZ, "web/publico/cantos/canto5.mp3") })) });
    await axe(p, `${ancho} inicio`);
    ok(!(await salidos(p)).length, `${ancho}: nada se sale de la pantalla`, (await salidos(p)).join(" | "));
    if (ancho === 390) ok(await p.evaluate(() => document.querySelector("#grabar").getBoundingClientRect().bottom) < 664, "390: el botón de grabar se ve sin bajar, aun con la barra del navegador", `${await p.evaluate(() => document.querySelector("#grabar").getBoundingClientRect().bottom.toFixed(0))} px`);
    await p.selectOption("#sitio", { label: "Colombia, en otra parte" });
    await p.click("#cantos .fila button:nth-child(4)");
    await respuesta(p);
    await axe(p, `${ancho} respuesta`);
    ok(!(await salidos(p)).length, `${ancho}: la respuesta cabe`, (await salidos(p)).join(" | "));
    if (ancho < 700) { const v = await chicos(p); ok(!v.length, `${ancho}: botones cómodos con el dedo (44 px)`, v.join(", ")); }
    await p.click("#respuesta .opciones li:nth-child(2) button"); await p.waitForTimeout(500);
    await axe(p, `${ancho} ficha`);
    ok(!(await salidos(p)).length, `${ancho}: la ficha cabe`, (await salidos(p)).join(" | "));
    if (ancho < 700) { const v = await chicos(p); ok(!v.length, `${ancho}: botones de la ficha`, v.join(", ")); }
    await p.click("#ficha .canto button"); await p.waitForFunction(() => document.querySelector("#ficha audio")?.currentTime > 0, null, { timeout: 15000 });
    await axe(p, `${ancho} ficha con el canto sonando`);
    await p.keyboard.press("Escape");
    await p.click("#t-foto"); await p.setInputFiles("#foto", falso("ave_real.jpg")); await p.waitForSelector("#encuadre:not([hidden])"); await p.waitForTimeout(200);
    await axe(p, `${ancho} foto`);
    ok(!(await salidos(p)).length, `${ancho}: el encuadre cabe`, (await salidos(p)).join(" | "));
    if (ancho < 700) { const v = await chicos(p); ok(!v.length, `${ancho}: botones del encuadre`, v.join(", ")); }
    await p.click("#t-aves"); await p.waitForTimeout(400);
    await axe(p, `${ancho} las aves`);
    ok(!(await salidos(p)).length, `${ancho}: la lista cabe`, (await salidos(p)).join(" | "));
    if (ancho < 700) { const v = await chicos(p); ok(!v.length, `${ancho}: botones de la lista`, v.join(", ")); }
    await p.context().close();
  }

  // solo con el teclado
  const p = await abrir(b, s, {});
  await p.focus("#t-sonido");
  await p.keyboard.press("ArrowRight");
  ok(await p.locator("#foto-panel").isVisible() && await p.evaluate(() => document.activeElement.id) === "t-foto", "las pestañas se mueven con las flechas");
  await p.keyboard.press("Home");
  const vistos = [], sinFoco = [];
  for (let i = 0; i < 22; i++) {
    await p.keyboard.press("Tab");
    const x = await p.evaluate(() => { const e = document.activeElement, c = e.matches("input[type=file], .filtros input") ? e.parentElement : e, s = getComputedStyle(c); return { nada: e === document.body, n: e.id || e.textContent.trim().slice(0, 20), foco: s.outlineStyle !== "none" && parseFloat(s.outlineWidth) >= 2 }; });
    if (x.nada) continue;                                      // entre el final y el principio el foco pasa por la barra del navegador
    vistos.push(x.n);
    // el botón del calendario, dentro de la fecha, lo marca el propio navegador
    if (!x.foco && !(x.n === "fecha" && vistos.at(-2) === "fecha")) sinFoco.push(x.n);
    if (x.n === "sitio") await foto(p, "foco_1280", false);
    if (x.n === "fecha") await foto(p, `foco_fecha_${vistos.filter(n => n === "fecha").length}`, false);
  }
  ok(["grabar", "archivo", "ubicacion", "sitio", "nose", "fecha"].every(x => vistos.includes(x)), "con Tab se llega a todo", vistos.join(" "));
  ok(!sinFoco.length, "el foco siempre se ve", sinFoco.join(", "));
  await p.context().close();

  // quien pide menos movimiento
  const q = await abrir(b, s, { contexto: { reducedMotion: "reduce" } });
  await q.click("#cantos .fila button:nth-child(6)"); await q.waitForSelector("#respuesta" + FINAL, { timeout: 60000 });
  ok(await q.evaluate(() => document.getAnimations().filter(a => a.playState === "running").length) === 0, "con movimiento reducido no hay animaciones");
  await b.close(); await s.cerrar();
};
