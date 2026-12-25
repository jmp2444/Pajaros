// Los 6 cantos y una grabación larga en el navegador, contra el mismo ONNX en Python. Con y sin lugar, y tramo por tramo.
const { ok, MOTORES, python, lanzar, abrir, servir, falso, fs, path, SALIDAS, RAIZ } = require("./comun.cjs");
const BOGOTA = [4.71, -74.07], FECHA = "2026-12-24";

// Corre dentro de la página, con sus propios módulos. Lo que pesa queda en el disco: salidas/<nombre>.f32 (el audio) y
// salidas/<nombre>_<motor>.l32 (los logits de cada tramo)
async function oir([nombre, ruta, motor, punto, semana, volumen]) {
  const [{ leerAudio, bajar }, { pedir }, { responder, momento }, { calibracion }] = await Promise.all(["audio", "motor", "cuenta", "datos"].map(m => import(`/mundo/${m}.js`)));
  const c = calibracion.sonido, { x, de } = await leerAudio(await (await fetch(ruta)).blob()), y = bajar(x, de), muestras = y.length;
  const guardar = (archivo, datos) => fetch(`/salidas/${archivo}`, { method: "PUT", body: datos });
  if (motor === "wasm") await guardar(`${nombre}.f32`, y);
  const { tramos } = await pedir("escuchar", { x, de }), { info } = await pedir("abrir", { cual: "oido" });
  const fuertes = [...tramos].sort((a, b) => b.energia - a.energia).slice(0, c.ventanas).sort((a, b) => a.k - b.k);
  for (const t of fuertes) t.logits = await pedir("tramo", { k: t.k });
  const g = await pedir("lugar", { puntos: [[...punto, semana]], cuantas: 11131 }), l = fuertes.map(t => t.logits);
  const energia = fuertes.map(t => t.energia), cuenta = (g, c) => ({ ...responder(l, info, g, c, { energia }), tramos: fuertes.map(t => momento(t, info, g, c)) }), otra = { ...c, volumen };
  await guardar(`${nombre}_${motor}.l32`, new Blob(l));
  return { muestras, inicios: fuertes.map(t => t.ini), energia, sin: cuenta(null, c), con: cuenta(g, c), sin_volumen: cuenta(null, otra), con_volumen: cuenta(g, otra) };
}
const numeros = archivo => { const b = fs.readFileSync(path.join(SALIDAS, archivo)); return new Float32Array(b.buffer, b.byteOffset, b.length / 4); };

module.exports = async () => {
  const s = await servir(0, {}), b = await lanzar(), { semana } = await import("file:///" + path.join(RAIZ, "web/publico/mundo/cuenta.js").replaceAll("\\", "/"));
  const datos = JSON.parse(fs.readFileSync(path.join(RAIZ, "web/publico/datos.json"), "utf8")).cantos.map(c => c.especie);
  const audios = [1, 2, 3, 4, 5, 6].map(i => ({ nombre: `canto${i}`, real: datos[i - 1], ruta: `/cantos/canto${i}.mp3`, archivo: path.join(RAIZ, "web/publico/cantos", `canto${i}.mp3`) }))
    .concat({ nombre: "largo", ruta: "/falsos/largo.mp3", archivo: falso("largo.mp3") }, { nombre: "perro", ruta: "/falsos/esc_dog.wav", archivo: falso("esc_dog.wav") });
  // la cuenta se compara con el volumen de calibracion.json y con otro: 0.35 si ese es 0, y 0 si no
  const suyo = JSON.parse(fs.readFileSync(path.join(RAIZ, "web/publico/mundo/calibracion.json"), "utf8")).sonido.volumen || 0, volumen = suyo ? 0 : 0.35, CUENTAS = ["sin", "con", "sin_volumen", "con_volumen"], res = {};
  for (const motor of MOTORES) {
    const p = await abrir(b, s, { ruta: `?motor=${motor}` });
    const m = await p.evaluate(async motor => { const x = await quienCanta.pedir("abrir", { cual: "oido", motor }); return { motor: x.ligero ? "ligero" : x.motor, lejos: x.lejos }; }, motor);
    ok(m.motor === motor, `el modelo abre con ${motor}`, m.lejos === null ? "" : `control a ${m.lejos.toFixed(3)} logits`);
    res[motor] = [];
    for (const a of audios) res[motor].push(await p.evaluate(oir, [a.nombre, a.ruta, motor, BOGOTA, semana(FECHA), volumen]).catch(e => { throw new Error(`${a.nombre}: ${e.message}`); }));
    ok(!p.errores.length, "sin errores en la consola", p.errores.join(" | "));
    await p.context().close();
  }
  await b.close(); await s.cerrar();

  const pedido = { sitio: [...BOGOTA, FECHA], volumen, audios: audios.map(a => ({ crudo: a.nombre + ".f32", archivo: a.archivo })) };
  fs.writeFileSync(path.join(SALIDAS, "paridad.json"), JSON.stringify(pedido));
  python("web/pruebas_mundo/referencia.py", "paridad");
  const ref = JSON.parse(fs.readFileSync(path.join(SALIDAS, "referencia.json"), "utf8")), nombres = JSON.parse(fs.readFileSync(path.join(RAIZ, "web/publico/mundo/especies.json"), "utf8"));

  // cuánto se alejan dos respuestas: en logits, en p de las cinco mejores y en p de la mejor de cada tramo
  const deP = (a, b) => { const m = new Map(b.lista.map(x => [x.i, x.p])); return Math.max(...a.lista.map(x => (m.has(x.i) ? Math.abs(x.p - m.get(x.i)) : x.p < 1e-3 ? 0 : 1))); };
  // si no hay un ave, la primera de la lista es una entre muchas casi iguales: puede cambiar por otra con la misma p
  const casi = (a, b) => a.lista[0].i === b.lista[0].i || a.estado === "no_es_ave" && Math.abs(a.lista[0].p - b.lista.find(x => x.i === a.lista[0].i)?.p) < 0.01;
  const igual = (a, b) => a.estado === b.estado && a.otra === b.otra && casi(a, b);
  const comparar = (nombre, motor, X, R, contra) => {
    const suyos = numeros(`${nombre}_${motor}.l32`), otros = numeros(`${nombre}_${contra}.l32`);
    const logits = suyos.length === otros.length ? suyos.reduce((m, v, k) => Math.max(m, Math.abs(v - otros[k])), 0) : Infinity;
    // la línea de tiempo: el mismo ave en cada tramo, o ninguna en los dos
    const linea = ["sin", "con"].flatMap(c => X[c].tramos.map((m, t) => { const r = R[c].tramos[t], hay = r.estado === "ave" || r.estado === "quiza"; return !!m === hay && (!m || m.i === r.lista[0].i && m.duda === (r.estado === "quiza")) ? "" : `${c} lugar ${X.inicios[t]} s`; })).filter(Boolean);
    const tope = v => { const m = Math.max(...v); return v.map(e => Math.max(e / m, 1e-6)); }, a = tope(X.energia), b = tope(R.energia);
    return { logits, p: Math.max(...CUENTAS.map(c => deP(X[c], R[c]))), igual: CUENTAS.every(c => igual(X[c], R[c])), linea, energia: Math.max(...a.map((e, t) => Math.abs(e / b[t] - 1))) };
  };
  const tabla = [];
  for (const [k, a] of audios.entries()) {
    const R = ref[k].mismas, F = ref[k].ffmpeg, W = res.wasm[k], L = res.ligero[k], G = res.webgpu?.[k];
    const dice = r => (r.estado === "no_es_ave" ? `no es un ave (${r.otra})` : `${nombres.n[r.lista[0].i]} ${(r.lista[0].p * 100).toFixed(1)} % ${r.estado}`), t = d => `logits ${d.logits.toFixed(4)}, p ${d.p.toFixed(5)}${d.linea.length ? `, distinto en ${d.linea.join(", ")}` : ""}`;
    const w = comparar(a.nombre, "wasm", W, R, "mismas"), l = comparar(a.nombre, "ligero", L, R, "mismas"), u = G && comparar(a.nombre, "webgpu", G, R, "mismas"), f = comparar(a.nombre, "wasm", W, F, "ffmpeg");
    tabla.push({ audio: a.nombre, real: a.real || "", sin: dice(W.sin), con: dice(W.con), wasm: w, ligero: l, webgpu: u, ffmpeg: f });
    ok(W.inicios.join() === R.inicios.join() && W.muestras === R.muestras && w.energia < 0.001, `${a.nombre}: mismos tramos que Python, con la misma energía`, `${W.inicios.join(" ")}, a ${w.energia.toExponential(1)}`);
    ok(w.logits < 0.02 && w.p < 0.005 && w.igual && !w.linea.length, `${a.nombre}: WASM = Python`, t(w));
    ok(l.logits < 0.02 && l.p < 0.005 && l.igual && !l.linea.length, `${a.nombre}: WASM ligero = Python`, t(l));
    if (u) ok(u.logits < 1 && u.p < 0.05 && u.igual, `${a.nombre}: WebGPU = Python`, t(u));
    ok(f.p < 0.03 && f.igual, `${a.nombre}: igual si Python lee el archivo por su cuenta`, t(f));
    console.log(`        ${a.real ? `real: ${a.real}. ` : ""}Sin lugar: ${dice(W.sin)}. Con Bogotá: ${dice(W.con)}. Con volumen ${volumen}: ${dice(W.sin_volumen)} y ${dice(W.con_volumen)}`);
  }
  fs.writeFileSync(path.join(SALIDAS, "tabla_paridad.json"), JSON.stringify(tabla, null, 1));
};
