// Cuánto tarda en este equipo: abrir la página, cargar el modelo y responder. Con la caché vacía y llena.
const { ok, RAIZ, MOTORES, lanzar, abrir, servir, falso, fs, path, SALIDAS, mediana } = require("./comun.cjs");

// Cuánto pasa desde que llega un audio hasta lo primero que se dice y hasta la respuesta final. Un canto (0 a 5) o un archivo
async function medir(p, canto) {
  await p.evaluate(() => {
    const t = performance.now(), r = document.querySelector("#respuesta"), v = window.medida = {};
    r.classList.remove("llena");
    const o = new MutationObserver(() => {
      if (!r.classList.contains("llena")) return;
      v.primera ??= performance.now() - t;
      if (r.getAttribute("aria-busy") !== "true") { v.final = performance.now() - t; o.disconnect(); }
    });
    o.observe(r, { childList: true });
  });
  if (typeof canto === "number") await p.evaluate(k => document.querySelectorAll("#cantos button")[k].click(), canto); else await p.setInputFiles("#archivo", canto);
  await p.waitForFunction(() => medida.final, null, { timeout: 180000 });
  await p.waitForTimeout(1000);
  return p.evaluate(() => medida);
}
// Tres audios de 20 segundos. Los cantos de ejemplo no sirven para esto: unos duran 6 y otros 20
const VEINTE = [1, 3, 4].map(k => path.join(RAIZ, "web", "publico", "cantos", `canto${k}.mp3`));
// Lo que le toca a cada clase de equipo según trabajador.js: [memoria en GB, qué se le pide, si el navegador da hilos, con qué debe correr]
const EQUIPOS = {
  "menos de 16 GB": [8, "", true, "wasm"],
  "menos de 16 GB, sin hilos (Safari)": [undefined, "", false, "wasm"],
  "16 GB o más, con GPU": [16, "", true, "webgpu"],
  "16 GB o más, sin GPU": [16, "?motor=wasm", true, "wasm"],
};
module.exports = async () => {
  const sale = {};
  for (const [nombre, [gb, ruta, hilos, motor]] of Object.entries(EQUIPOS).filter(([, e]) => MOTORES.includes(e[3]))) {
    const s = await servir(0, { hilos, cambia: (r, t) => /trabajador\.js$/.test(r) && t.replace("navigator.deviceMemory", `${gb}`) }), b = await lanzar(), f = {};
    let p = await abrir(b, s, { ruta });
    const cx = p.context(), t = await p.evaluate(async () => { const m = await quienCanta.abrirModelo("oido"); return { ...m.tiempos, motor: m.motor, hilos: m.hilos, ligero: m.ligero }; });
    f.motor = t.motor; f.hilos = t.hilos; f.ligero = t.ligero; f.bajar_primera = t.bajar; f.crear = t.crear;
    f.respuesta_20s = mediana([(await medir(p, VEINTE[0])).final, (await medir(p, VEINTE[1])).final, (await medir(p, VEINTE[2])).final]);
    f.tramo = mediana(await p.evaluate(async () => { const v = []; for (let k = 0; k < 4; k++) { const t = performance.now(); await quienCanta.pedir("tramo", { k }); v.push(performance.now() - t); } return v; }));       // antes del largo: después de contestarlo la página sigue oyendo el resto
    ({ primera: f.largo_primera, final: f.largo_final } = await medir(p, falso("largo.mp3")));       // 60 tramos: deciden 12
    await p.close();
    const antes = s.pedidos.length;                                                 // segunda visita: el modelo ya está en el equipo
    p = await abrir(b, s, { ruta, cx });
    const d = await p.evaluate(async () => { const m = await quienCanta.abrirModelo("oido"); return { ...m.tiempos, pagina: performance.getEntriesByType("navigation")[0].domContentLoadedEventEnd }; });
    f.pagina = d.pagina; f.bajar_segunda = d.bajar; f.crear_segunda = d.crear;
    const otra = s.pedidos.slice(antes).filter(x => /onnx\.\d|\.wasm$/.test(x.ruta) && x.metodo === "GET").length;
    ok(otra === 0, `${nombre}: la segunda visita no vuelve a bajar el modelo`);
    ok(f.motor === motor && f.ligero === (gb !== 16) && f.hilos > 1 === hilos, `${nombre}: corre donde debe`, `${f.motor}${f.ligero ? " ligero" : ""}, ${f.hilos} hilos`);
    console.log("        " + Object.entries(f).filter(([, v]) => typeof v === "number" && v > 20).map(([k, v]) => `${k} ${(v / 1000).toFixed(2)} s`).join(", "));
    sale[nombre] = f;
    await b.close(); await s.cerrar();
  }
  fs.writeFileSync(path.join(SALIDAS, "tiempos.json"), JSON.stringify(sale, null, 1));
};
