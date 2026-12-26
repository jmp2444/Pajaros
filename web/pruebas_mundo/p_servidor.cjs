// La página servida por mundo/servidor.py, el servidor de verdad, con las mismas redes en los dos lados (servidor_falso.py).
// El motor completo y el del navegador tienen que responder lo mismo: misma cuenta, mismos tramos y mismo recorte.
// Con MOTOR=real cada lado usa sus propias redes, como cuando lo abre una persona con abrir_mundo.cmd.
const { spawn } = require("node:child_process"), net = require("node:net");
const { ok, lanzar, abrir, respuesta, FINAL, subirFoto, sellar, falso, fs, path, RAIZ } = require("./comun.cjs");
const REAL = process.env.MOTOR === "real", FOTOS = REAL && !require("./comun.cjs").OJO ? [] : [["chiquita.png", null, "recorta sola"], ["chiquita.png", 1, "con el cuadro de la persona"], ["girada.jpg", null, "girada (EXIF)"], ["enorme.jpg", null, "29 megapíxeles"], ["gris.png", null, "sin ave"], ["ave_real.jpg", null, "una foto de verdad"]];
const libre = () => new Promise(l => { const s = net.createServer().listen(0, "127.0.0.1", () => { const { port } = s.address(); s.close(() => l(port)); }); });

module.exports = async () => {
  const puerto = await libre(), url = `http://127.0.0.1:${puerto}`;
  const py = spawn(path.join(RAIZ, REAL ? ".venv-gpu" : ".venv", "Scripts", "python.exe"), ["-u", "-W", "ignore", path.join(__dirname, "servidor_falso.py"), puerto, ...(REAL ? ["real"] : [])], { cwd: RAIZ, env: { ...process.env, PYTHONUTF8: "1" }, stdio: ["pipe", "ignore", "pipe"] });
  let queja = "";
  py.stderr.on("data", t => { queja += t; });
  let vivo = false;
  for (let k = 0; k < 120 && !vivo && py.exitCode === null; k++) { await new Promise(l => setTimeout(l, 500)); vivo = await fetch(url + "/api/estado").then(r => r.ok, () => false); }
  if (!ok(vivo, "mundo/servidor.py arranca", queja.slice(-600))) return py.stdin.end();
  const hay = await (await fetch(url + "/api/estado")).json();
  const b = await lanzar(), falta = [];
  try {
    // el modelo de fotos de la página se cambia por el falso, el mismo que tiene el servidor. Lo que pasa por el service worker no se deja cambiar
    const { volumen = 0.35 } = JSON.parse(fs.readFileSync(path.join(RAIZ, "web/publico/mundo/calibracion.json"), "utf8")).sonido;      // si falta, el mismo que pone servidor_falso.py
    const p = await abrir(b, { url }, { ruta: "?motor=wasm", calib: REAL ? undefined : { volumen }, contexto: { serviceWorkers: "block" }, antes: p => {
      p.on("response", r => { if (r.status() >= 400) falta.push(`${r.status()} ${new URL(r.url()).pathname}`); });
      return REAL ? null : p.route(/\/mundo\/ojo\.(json|onnx)/, r => { const f = falso(path.basename(new URL(r.request().url()).pathname)); return r.fulfill(/json$/.test(f) ? { body: sellar(f), contentType: "application/json" } : { path: f }); });
    } });
    await p.waitForSelector("#completo:not([hidden])", { timeout: 10000 });
    ok(true, "la página abre desde ese servidor y ofrece el motor completo");
    const estar = async sitio => { if (await p.locator("#cambiarLugar").isVisible()) await p.click("#cambiarLugar"); await p.selectOption("#sitio", { label: sitio }); };
    await estar("Bogotá y la Sabana");
    const corte = await p.evaluate(async () => (await import("/mundo/datos.js")).calibracion.sonido.con_lugar.umbral_quiza);
    const motor = async si => { if (await p.isChecked("#usarCompleto") !== si) await p.click("#completo"); };
    const deTexto = r => r.lista.slice(0, 5).map(x => `${x.i}`).join(" "), p5 = (a, b) => Math.max(...a.lista.slice(0, 5).map((x, k) => Math.abs(x.p - b.lista[k].p)));

    // canto: el archivo va tal cual y el servidor lo lee con ffmpeg. Un país son varios puntos
    for (const [f, sitio] of [["microfono.wav"], ["canto3.m4a"], ["esc_frog.wav"], ["largo.mp3"], ["microfono.wav", "Estados Unidos"]]) {
      const v = [], que = f + (sitio ? ` en ${sitio}` : "");
      if (sitio) await estar(sitio);
      for (const completo of [false, true]) {
        await motor(completo);
        await p.evaluate(() => document.querySelector("#respuesta").classList.remove("llena"));
        await p.setInputFiles("#archivo", falso(f));
        await p.waitForSelector("#respuesta" + FINAL, { timeout: 240000 });
        await p.waitForFunction(() => !/Voy en/.test(document.querySelector("#notaDetectadas").textContent), null, { timeout: 240000 });
        v.push(await p.evaluate(() => { const { r, momentos, completo } = quienCanta.estadoSonido(); return { ...r, momentos, completo }; }));
      }
      const [n, c] = v, dif = p5(n, c), esta = (m, v) => v.some(x => Math.abs(x.ini - m.ini) < 0.02 && x.i === m.i);
      // los dos leen el archivo cada uno por su cuenta: un tramo que está justo en el corte puede caer a un lado o al otro, y en un casi empate puede
      // ganar la otra. Es un solo tramo distinto aunque cada uno ponga un ave
      const solos = [...n.momentos.filter(m => !esta(m, c.momentos)), ...c.momentos.filter(m => !esta(m, n.momentos))], total = Math.max(n.momentos.length, c.momentos.length);
      ok(!n.completo && c.completo && n.estado === c.estado && n.otra === c.otra && n.lista[0].i === c.lista[0].i && dif < 0.1 && Math.abs(n.lista[0].lugar - c.lista[0].lugar) < 0.002, `${que}: los dos motores responden lo mismo`, `${c.estado}, p a ${dif.toFixed(4)}, ${deTexto(n) === deTexto(c) ? "mismas cinco" : "cambian las últimas"}, la primera es ${c.lista[0].i} y allí se espera ${c.lista[0].lugar}`);
      ok(new Set(solos.map(m => m.ini)).size <= total / 40 && solos.every(m => Math.abs(m.p - corte) < 0.05 || solos.some(x => x !== m && Math.abs(x.ini - m.ini) < 0.02 && Math.abs(x.p - m.p) < 0.05)), `${que}: la misma línea de tiempo`, `${total - solos.length} de ${total} momentos iguales${solos.map(m => `; en ${m.ini} s solo uno la pone, con ${(m.p * 100).toFixed(1)} %`).join("")}`);
    }

    await estar("Bogotá y la Sabana");

    // foto: el servidor recorta solo, o donde diga la persona
    if (!hay.foto) console.log("        el servidor todavía no trae el ojo: la foto no se prueba");
    await p.click("#t-foto");
    const cuadro = () => p.evaluate(() => { const { im, ...c } = quienCanta.encuadreActual(); return [c.x, c.y, c.ancho, Math.min(im.width, im.height)]; });
    const contestar = async (f, mover) => {
      const v = [];
      for (const completo of [false, true]) {
        await motor(completo);
        await subirFoto(p, falso(f));
        if (mover) await mover();
        await p.evaluate(() => document.querySelector("#respuestaFoto").classList.remove("llena"));
        await p.click("#reconocerFoto");
        await respuesta(p, "#respuestaFoto");
        // si el servidor falla la página sigue con su propio modelo, y comparar no probaría nada
        v.push({ cayo: /no respondió/.test(await p.locator("#notaCompleto").innerText()), titulo: await p.locator("#respuestaFoto h2").innerText(), cuadro: await cuadro(),
          lista: await p.locator("#respuestaFoto .opciones li").evaluateAll(l => l.map(x => [x.querySelector("em").textContent, parseInt(x.querySelector(".num").textContent.replace(/\D/g, ""), 10)])) });
      }
      return v;
    };
    const acercar = async () => { await p.click("#centrar"); await p.click("#mas"); await p.click("#mas"); };
    for (const [f, mover, que] of hay.foto ? FOTOS : []) {
      const [n, c] = await contestar(f, mover && acercar), corre = Math.max(...n.cuadro.map((x, k) => Math.abs(x - c.cuadro[k])));
      // si las dos primeras empatan, cualquiera puede ir de primera
      // y contra las redes de verdad, la página lleva los pesos en 8 bits y el servidor no: se mueven unos puntos, y el cuadro, un pedazo del mapa de 18.
      // Si los dos dicen que ahí no hay un ave, a cuál se parece no quiere decir nada
      const [suya, p1] = n.lista[0], pocos = REAL ? 5 : 2, lejos = REAL ? n.cuadro[3] / 12 : 12, nada = REAL && /no parece un ave/.test(n.titulo), misma = nada || c.lista.some(([e, v]) => e === suya && Math.abs(v - p1) <= pocos && c.lista[0][1] - v <= (REAL ? 3 : 1));
      ok(!c.cayo && n.titulo === c.titulo && misma && Math.abs(p1 - c.lista[0][1]) <= pocos && corre < lejos, `${f}, ${que}: los dos motores responden lo mismo`, `${n.titulo === c.titulo ? c.titulo : `${n.titulo} / ${c.titulo}`}, ${n.lista[0].join(" ")} y ${c.lista[0].join(" ")} %, cuadro a ${corre.toFixed(1)} px`);
    }
    ok(!falta.filter(x => !/ojo|cantos\.json/.test(x)).length, "el servidor tiene todo lo que pide la página", falta.join(", "));
    ok(!p.errores.length, "sin errores de la página", p.errores.join(" | "));
  } finally { await b.close(); py.stdin.end(); }
};
