// Con las cabeceras COOP y COEP de web/publico/_headers el modelo usa varios hilos. Aquí se ve que con ellas siguen saliendo
// las fotos de iNaturalist y los cantos de Xeno-canto, y que sin ellas, como en Safari, todo funciona igual con uno.
//   XENO=1 node correr.cjs hilos      le pide de verdad un canto a Xeno-canto: una vez con cabeceras y otra sin ellas.
//                                     Va con ventana, fuera de la pantalla: a un navegador sin ventana Xeno-canto no le da el audio
const { ok, lanzar, abrir, respuesta, servir, falso } = require("./comun.cjs");
const REAL = !!process.env.XENO;

module.exports = async () => {
  const textos = [];
  for (const hilos of [true, false]) {
    const quien = hilos ? "con cabeceras" : "sin cabeceras", s = await servir(0, { hilos }), b = await lanzar(REAL ? ["--host-resolver-rules=", "--window-position=-32000,-32000"] : [], REAL);
    let p = await abrir(b, s, { ancho: 390, ruta: "?motor=ligero" });
    const m = await p.evaluate(async () => { await (await import("/mundo/descarga.js")).asegurar("oido"); const { motor, ligero, hilos } = await quienCanta.abrirModelo("oido"); return { motor, ligero, hilos, sola: crossOriginIsolated }; });
    ok(m.motor === "wasm" && m.ligero && m.sola === hilos && (hilos ? m.hilos > 1 : m.hilos === 1), `${quien}: ${hilos ? "varios hilos" : "un hilo"}`, JSON.stringify(m));
    await p.selectOption("#sitio", { label: "Bogotá y la Sabana" });
    await p.click("#cantos .fila button:nth-child(6)");
    const t = await respuesta(p);
    textos.push(t.match(/Zonotrichia capensis[^]*?\d+\s%/)?.[0] || t);
    const ancha = await p.waitForFunction(() => document.querySelector("#respuesta figure img")?.naturalWidth, null, { timeout: 20000 }).then(x => x.jsonValue(), () => 0);
    ok(ancha > 0, `${quien}: la foto de iNaturalist sale`, `${ancha} px de ancho`);
    if (REAL) {
      await p.click("#respuesta .canto button");
      const c = await p.waitForFunction(() => { const a = document.querySelector("#respuesta .canto audio"); return a?.currentTime > 0.3 ? { dura: a.duration, de: new URL(a.currentSrc).host } : /no cargó/.test(document.querySelector("#respuesta .canto").innerText) && {}; }, null, { timeout: 40000 }).then(x => x.jsonValue(), () => ({}));
      ok(c.dura > 0, `${quien}: el canto de Xeno-canto suena`, JSON.stringify(c));
    }
    ok(!p.errores.length, `${quien}: sin errores de la página`, p.errores.join(" | "));

    // guardada en el equipo, sin red, sigue igual: las cabeceras también quedan guardadas
    await p.evaluate(() => navigator.serviceWorker.ready); await p.waitForTimeout(500);
    const cx = p.context();
    await p.close(); s.control.caida = /./;
    p = await abrir(b, s, { ancho: 390, ruta: "?motor=ligero", cx });
    const n = await p.evaluate(async () => ({ hilos: (await quienCanta.abrirModelo("oido")).hilos, sola: crossOriginIsolated }));
    await p.setInputFiles("#archivo", falso("microfono.wav"));
    ok(n.sola === hilos && n.hilos === m.hilos && /Zonotrichia capensis/.test(await respuesta(p)), `${quien}: sin conexión también`, JSON.stringify(n));
    await b.close(); await s.cerrar();
  }
  ok(textos[0] === textos[1] && /%/.test(textos[0]), "con varios hilos y con uno responde lo mismo", textos.map(x => x.replace(/\s+/g, " ")).join(" y "));
};
