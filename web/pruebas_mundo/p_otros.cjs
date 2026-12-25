// La página en Firefox y en WebKit, el motor de Safari. No es un iPhone, pero sí el mismo JavaScript, WebAssembly y CSS.
// Hay que bajarlos una vez: npx playwright-core install firefox webkit
const { ok, OTROS, abrir, foto, respuesta, servir, falso } = require("./comun.cjs");

// El WebKit de Windows no trae nada de audio. Aquí va un lector de WAV de mentira para probar todo lo que sigue después
const LECTOR = () => {
  if ("OfflineAudioContext" in window) return;
  window.OfflineAudioContext = class {
    constructor(c, n, sr) { this.sr = sr; }
    async decodeAudioData(b) {
      const v = new DataView(b), canales = v.getUint16(22, true), sr = v.getUint32(24, true);
      let p = 12;
      while (v.getUint32(p, false) !== 0x64617461) p += 8 + v.getUint32(p + 4, true);          // busca "data"
      const n = Math.min(v.getUint32(p + 4, true), b.byteLength - p - 8) / 2 / canales | 0, m = Math.floor(n * this.sr / sr), y = new Float32Array(m);
      for (let i = 0; i < m; i++) y[i] = v.getInt16(p + 8 + Math.floor(i * sr / this.sr) * 2 * canales, true) / 32768;
      return { length: m, duration: n / sr, numberOfChannels: 1, sampleRate: this.sr, getChannelData: () => y };
    }
  };
};
module.exports = async () => {
  for (const nombre of ["webkit", "firefox"]) {
    const s = await servir(0, { ojo: true }), b = await OTROS[nombre].launch();
    const p = await abrir(b, s, { ancho: 390, contexto: { isMobile: nombre === "webkit" }, antes: p => p.addInitScript(LECTOR) });
    ok(true, `${nombre} ${b.version()}: la página abre`, await p.locator("#lema").innerText());
    const repetidos = s.pedidos.filter(x => x.ruta === "/mundo/especies.json" && x.metodo === "GET").length;
    ok(repetidos === 1, `${nombre}: baja la lista una sola vez`);
    const m = await p.evaluate(async () => { const m = await quienCanta.abrirModelo("oido"); return { motor: m.motor, ligero: m.ligero, hilos: m.hilos, sola: crossOriginIsolated, crear: m.tiempos.crear }; });
    ok(m.motor === "wasm" && m.ligero, `${nombre}: el modelo abre en modo ligero`, `${(m.crear / 1000).toFixed(1)} s`);
    ok(m.hilos === (m.sola ? 4 : 1), `${nombre}: ${m.sola ? "entiende las cabeceras y usa varios hilos" : "no entiende las cabeceras y sigue con un hilo"}`);
    await p.selectOption("#sitio", { label: "Bogotá y la Sabana" });
    for (const [archivo, dice] of [["esc_dog", /no parece un ave[^]*perro/i], ["microfono", /Zonotrichia capensis/]]) {
      await p.evaluate(() => document.querySelector("#respuesta").classList.remove("llena"));
      await p.setInputFiles("#archivo", falso(archivo + ".wav"));
      const t = await respuesta(p, "#respuesta", 60000).catch(async () => "sin respuesta: " + await p.locator("#aviso").innerText());
      ok(dice.test(t), `${nombre}: ${archivo}`, t.split("\n").filter(Boolean).slice(0, 5).join(" / "));
      await foto(p, `${nombre}_${archivo}`);
    }
    await p.click("#t-foto");
    await p.setInputFiles("#foto", falso("ave_real.jpg"));
    await p.waitForTimeout(1500);
    await foto(p, `${nombre}_encuadre`);
    await p.click("#reconocerFoto");
    ok(/\d\s%/.test(await respuesta(p, "#respuestaFoto", 60000)), `${nombre}: la foto responde`);
    await foto(p, `${nombre}_foto`);
    await p.click("#t-aves");
    await p.fill("#buscar", "copeton"); await p.waitForTimeout(500);
    ok(/Zonotrichia capensis/.test(await p.locator("#listaTodas li").first().innerText()), `${nombre}: el buscador encuentra`);
    await p.locator("#listaTodas button").first().click(); await p.waitForTimeout(1200);
    await foto(p, `${nombre}_ficha`, false);
    ok(!p.errores.length, `${nombre}: sin errores de la página`, p.errores.join(" | "));

    // lo que guardó sirve para abrirla otra vez sin red. El oído se había cerrado para abrirle campo a la foto
    await p.evaluate(async () => { await (await import("/mundo/descarga.js")).asegurar("oido"); await navigator.serviceWorker.ready; });
    const cx = p.context();
    await p.close(); s.control.caida = /./;
    const q = await abrir(b, s, { ancho: 390, cx, antes: q => q.addInitScript(LECTOR) });
    await q.setInputFiles("#archivo", falso("microfono.wav"));
    const t = await respuesta(q, "#respuesta", 60000), raros = q.errores.filter(e => !/load|NetworkError/i.test(e));      // el resumen del ave no bajó, y eso lo anotan
    ok(/Zonotrichia capensis/.test(t) && !raros.length, `${nombre}: abre y reconoce sin conexión`, raros.join(" | "));
    await b.close(); await s.cerrar();
  }
};
