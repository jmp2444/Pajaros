// La página de Bogotá se publica en la misma carpeta que la del mundo, y Cloudflare deja de servir lo que falte ahí. Sus modelos no
// van en git: esta prueba abre la que se publicaría desde este computador y revisa que siga reconociendo por canto y por foto.
const { ok, lanzar, servir } = require("./comun.cjs");

module.exports = async () => {
  const s = await servir(), b = await lanzar(), p = await (await b.newContext({ locale: "es-CO", viewport: { width: 1280, height: 900 } })).newPage(), malos = [];
  let mirando = true;                                  // la del mundo sí pregunta por cosas que pueden no estar, como el motor completo
  p.on("pageerror", e => malos.push(e.message));
  p.on("response", r => { if (mirando && r.status() >= 400 && r.url().startsWith(s.url) && !/favicon/.test(r.url())) malos.push(`${r.status()} ${r.url()}`); });
  await p.goto(`${s.url}/`);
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
    await p.goto(`${s.url}/`);
    ok(await p.waitForFunction(() => window.quienCanta?.modelo, null, { timeout: 60000 }).then(() => true, () => false), "sigue abriendo después de entrar a la del mundo");
  }
  ok(!malos.length, "no le falta ningún archivo", malos.slice(0, 5).join(" | "));
  await b.close(); await s.cerrar();
};
