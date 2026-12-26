// Cuánta memoria pide cada modelo en un celular: en Chrome, con varios hilos, y en Safari, con uno.
// Un celular corto de memoria cierra la pestaña si se pasa. Van en modo ligero: con el completo, el ojo pasa de 1.400 MB.
// Y uno detrás del otro en la misma visita: el que ya no se usa se cierra
const { canto, ok, OJO, FINAL, lanzar, abrir, servir, fs, path, SALIDAS } = require("./comun.cjs");
const { execFileSync } = require("node:child_process");

module.exports = async () => {
  const s = await servir(0, { ojo: OJO?.control || true }), sale = {};
  s.control.cambia = (r, t) => /trabajador\.js$/.test(r) && t.replace("navigator.deviceMemory", 8);
  for (const hilos of [true, false]) for (const cual of ["oido", "ojo", "los dos"]) {
    s.control.hilos = hilos;
    const b = await lanzar(), p = await abrir(b, s, { ancho: 390 }), cdp = await b.newBrowserCDPSession(), quien = `${cual}, ${hilos ? "varios hilos" : "un hilo"}`;
    // [ahora, lo más alto] en MB. La pestaña es el proceso "renderer" que más memoria tiene. Aparte va el proceso de la GPU
    const mide = async () => {
      const ids = (await cdp.send("SystemInfo.getProcessInfo")).processInfo;
      const [pestana, gpu] = ["renderer", "GPU"].map(tipo => {
        const t = execFileSync("powershell", ["-NoProfile", "-Command", `Get-Process -Id ${ids.filter(x => x.type === tipo).map(x => x.id).join(",")} | ForEach-Object { "$($_.PrivateMemorySize64) $($_.PeakPagedMemorySize64)" }`], { encoding: "utf8" });
        return t.trim().split(/\r?\n/).map(l => l.split(" ").map(v => v / 1e6)).sort((a, b) => b[0] - a[0])[0];
      });
      return { pestana, gpu };
    };
    const antes = await mide(), m = await p.evaluate(c => quienCanta.abrirModelo(c), cual === "ojo" ? "ojo" : "oido");
    ok(m.ligero && m.motor === "wasm" && m.hilos > 1 === hilos, `${quien}: la página escoge sola el modo ligero`, `abrir ${(m.tiempos.crear / 1000).toFixed(1)} s`);
    const abierto = await mide(), t = Date.now();
    const oir = async () => {
      await p.evaluate(() => document.querySelector("#respuesta").classList.remove("llena"));
      await canto(p, "turpial");
      await p.waitForSelector("#respuesta" + FINAL, { timeout: 120000 });
    };
    if (cual !== "ojo") await oir();
    if (cual !== "oido") for (let k = 0; k < 2; k++) await p.evaluate(() => quienCanta.pedir("foto", { x: new Float32Array(3 * 252 * 252), lado: 252 }));
    if (cual === "los dos") await oir();
    const demora = (Date.now() - t) / 1000, luego = await mide();
    sale[quien] = { sola: antes.pestana[0], abierto: abierto.pestana[0], usado: luego.pestana[0], tope: luego.pestana[1], gpu: luego.gpu[1], demora };
    ok(luego.pestana[1] < 1100, `${quien}: cabe en la memoria de un celular`, `página sola ${antes.pestana[0].toFixed(0)} MB, con el modelo abierto ${abierto.pestana[0].toFixed(0)}, al usarlo ${luego.pestana[0].toFixed(0)}, lo más alto ${luego.pestana[1].toFixed(0)}. GPU ${luego.gpu[1].toFixed(0)}. Respuesta en ${demora.toFixed(1)} s`);
    ok(!p.errores.length, `${quien}: sin errores de la página`, p.errores.join(" | "));
    await b.close();
  }
  fs.writeFileSync(path.join(SALIDAS, "memoria.json"), JSON.stringify(sale, null, 1));
  await s.cerrar();
};
