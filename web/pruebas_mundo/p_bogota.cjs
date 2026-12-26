// La página de Bogotá, la de la hackatón, vive en /hackathon/ desde que la del mundo es la principal. Se publica en la misma carpeta que la del mundo, y Cloudflare deja de servir lo que falte ahí. Sus modelos no
// van en git: esta prueba abre la que se publicaría desde este computador y revisa que siga reconociendo por canto y por foto.
const { ok, lanzar, servir, foto } = require("./comun.cjs");

module.exports = async () => {
  const s = await servir(), b = await lanzar(), p = await (await b.newContext({ locale: "es-CO", viewport: { width: 1280, height: 900 } })).newPage(), malos = [];
  let mirando = true;                                  // la del mundo sí pregunta por cosas que pueden no estar, como el motor completo
  p.on("pageerror", e => malos.push(e.message));
  p.on("response", r => { if (mirando && r.status() >= 400 && r.url().startsWith(s.url) && !/favicon/.test(r.url())) malos.push(`${r.status()} ${r.url()}`); });
  await p.goto(`${s.url}/hackathon/`);
  const abre = await p.waitForFunction(() => window.quienCanta, null, { timeout: 60000 }).then(() => true, () => false);
  ok(abre, "la página de Bogotá abre y carga su modelo", malos.join(" | "));
  if (abre) {
    const cantos = await p.evaluate(async () => {
      const { modelo, leerAudio } = quienCanta, sale = [];
      for (const c of modelo.datos.cantos) {
        const r = await modelo.predecir(await leerAudio(await (await fetch(c.archivo)).arrayBuffer()));
        sale.push({ debe: c.especie, dice: r.lista[0][0], p: r.lista[0][1] });
      }
      return sale;
    });
    const bien = cantos.filter(c => c.debe === c.dice).length;
    ok(bien >= cantos.length - 1, "reconoce sus cantos de ejemplo", `${bien} de ${cantos.length}`);
    const foto = await p.evaluate(async () => (await quienCanta.modelo.predecirFoto(await (await fetch("fotos/Zonotrichia_capensis.jpg")).blob())).lista[0]);
    ok(foto[0] === "Zonotrichia capensis", "reconoce una foto", `${foto[0]}, ${(100 * foto[1]).toFixed(0)} %`);
    mirando = false;
    await p.goto(`${s.url}/mundo/`);
    await p.waitForFunction(() => window.quienCanta?.listo, null, { timeout: 30000 });
    await p.waitForTimeout(1000);
    mirando = true;
    await p.goto(`${s.url}/hackathon/`);
    ok(await p.waitForFunction(() => window.quienCanta?.modelo, null, { timeout: 60000 }).then(() => true, () => false), "sigue abriendo después de entrar a la del mundo");
  }
  // la principal es la del mundo, y desde ella se llega a la de la hackatón y se vuelve
  mirando = false;
  const donde = () => p.evaluate(() => location.pathname + location.hash), abierta = () => p.locator("[role=tab][aria-selected=true]").innerText();
  const mundo = () => p.waitForFunction(() => window.quienCanta?.listo, null, { timeout: 30000 });
  for (const ancho of [1280, 390, 320]) {
    await p.setViewportSize({ width: ancho, height: 844 });
    await p.goto(`${s.url}/`); await mundo();
    ok(await donde() === "/mundo/", `${ancho}: la dirección principal abre la del mundo`, await donde());
    const cabe = await p.evaluate(() => { const e = [...document.querySelectorAll("nav [role=tab], nav .aparte")].map(x => x.getBoundingClientRect()); return { ancho: document.documentElement.scrollWidth <= innerWidth, dentro: e.every(x => x.left >= 0 && x.right <= innerWidth && x.height >= 44), sueltas: e.every((x, i) => !i || x.left >= e[i - 1].right - 1), lista: document.querySelector("[role=tablist]").scrollWidth <= document.querySelector("[role=tablist]").clientWidth }; });
    ok(Object.values(cabe).every(Boolean), `${ancho}: caben las tres pestañas y el enlace a la hackatón`, JSON.stringify(cabe));
    await foto(p, `principal_${ancho}`, false);
    await p.click("nav .aparte");
    await p.waitForFunction(() => /El equipo/.test(document.querySelector("#historia")?.innerText), null, { timeout: 60000 });
    ok(await donde() === "/hackathon/#hackaton" && await abierta() === "Hackatón", `${ancho}: el enlace lleva a lo de ese día`, await donde());
    ok(await p.evaluate(async () => { const f = [...document.querySelectorAll("#historia img")]; for (const i of f) { i.loading = "eager"; await i.decode(); } return f.length === 2 && document.documentElement.scrollWidth <= innerWidth; }), `${ancho}: con sus dos imágenes y sin desbordarse`);
    ok(await p.evaluate(() => { const c = document.querySelector(".volver a").getBoundingClientRect(); return c.top >= 0 && c.height >= 44; }), `${ancho}: abre desde arriba, con el enlace para volver a la vista`);
    await foto(p, `hackaton_${ancho}`, false);
    await p.click("#t-resultados");
    ok(await donde() === "/hackathon/#resultados", `${ancho}: cambiar de pestaña no la saca de su página`, await donde());
    await p.click(".volver a"); await mundo();
    ok(await donde() === "/mundo/", `${ancho}: y se puede volver`);
  }
  await p.goto(`${s.url}/#resultados`);
  await p.waitForURL("**/hackathon/#resultados", { timeout: 15000 }).catch(() => {});
  ok(await donde() === "/hackathon/#resultados", "un enlace viejo a los resultados sigue llegando a ellos", await donde());
  ok(!malos.length, "no le falta ningún archivo", malos.slice(0, 5).join(" | "));
  await b.close(); await s.cerrar();
};
