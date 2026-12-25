// Trabaja aparte para que la página no se congele: baja los modelos, los deja guardados en el equipo y los corre.
// En un equipo con memoria de sobra usa la GPU (WebGPU), si el navegador la presta y da lo que debe dar; si no, la CPU (WASM).
// En los demás, que son casi todos los celulares, va derecho a la CPU en modo ligero.
import { SR, N, bajar as a32, cortar, tramo, energia, analizar } from "./audio.js";
import { sinPesos } from "./onnx.js";

const AQUI = new URL("./", import.meta.url), CAJA = "quien-canta-mundo";
// Con señal muy mala un pedido no falla: se queda esperando. Pasados estos milisegundos sin que llegue nada se da por perdido.
// Si hay copia guardada se espera menos
const QUIETO = 20000, CON_COPIA = 6000;
const abiertos = new Map();                  // modelo -> promesa de { sesion, info, motor, mapa }
let ort, conGpu = false, turno = Promise.resolve(), audio;

class Falla extends Error { constructor(clase, texto) { super(texto); this.clase = clase; } }
const espera = ms => new Promise(r => setTimeout(r, ms));
const conTope = (p, ms) => Promise.race([p, espera(ms).then(() => { throw new TypeError("no contesta"); })]);
const enlace = ruta => new URL(ruta, AQUI).href;
// ONNX Runtime corre una cosa a la vez
const enTurno = f => { const p = turno.then(f); turno = p.catch(() => {}); return p; };

// ---------- bajar
async function pedirJson(ruta, falta) {
  const pide = cache => conTope(fetch(enlace(ruta), { cache }), QUIETO);
  let r;
  try { r = await pide("no-cache").catch(() => pide("force-cache")); }
  catch { throw new Falla("sin_red", ruta); }
  if (r.ok) try { return await r.json(); } catch { /* un 404 disfrazado de página */ }
  if (falta !== undefined) return falta;
  throw new Falla("servidor", `${ruta} ${r.status}`);
}

const caja = async () => { try { return await caches.open(CAJA); } catch { return null; } };
const limpia = v => (v || "").replace(/^W\/|"/g, "");
// Qué versión del archivo tiene el servidor. Sin red devuelve null
async function version(url, copia) {
  try {
    const r = await conTope(fetch(url, { method: "HEAD", cache: "no-store" }), copia ? CON_COPIA : QUIETO);
    return r.ok ? limpia(r.headers.get("etag")) || r.headers.get("last-modified") || "?" : "?";
  } catch { return null; }
}

// Baja un archivo y lo va poniendo en su sitio. Si la red se corta o se queda quieta, sigue desde donde iba. Se rinde a las cinco
// fallas seguidas sin avanzar.
async function bajarParte(url, bytes, desde, sumar) {
  for (let van = 0, lejos = 0, fallas = 0; ;) {
    const corte = new AbortController();
    let t;
    const llego = () => { clearTimeout(t); t = setTimeout(() => corte.abort(), QUIETO); };
    try {
      llego();
      const r = await fetch(url, { cache: "no-store", signal: corte.signal, headers: van ? { Range: `bytes=${van}-` } : {} });
      if (!r.ok) throw new Falla("servidor", `${url} ${r.status}`);
      if (van && r.status !== 206) { sumar(-van); van = 0; }
      const largo = van + +(r.headers.get("content-length") || 0), lector = r.body.getReader();
      for (;;) {
        const { done, value } = await lector.read();
        llego();
        if (done) break;
        if (desde + van + value.length > bytes.length) throw new Falla("danado", "llegó más grande de lo esperado");
        bytes.set(value, desde + van);
        van += value.length; sumar(value.length);
        if (van > lejos) { lejos = van; fallas = 0; }
      }
      if (van < largo) throw new TypeError("se cortó");
      return van;
    } catch (e) {
      if (e instanceof Falla) throw e;
      if (++fallas > 4 || navigator.onLine === false) throw new Falla("sin_red", e.message);
      await espera(800 * fallas);
    } finally { clearTimeout(t); }
  }
}

// Junta las partes de un modelo. Las que ya están en el equipo y no han cambiado no se vuelven a bajar.
async function bajar(cual, partes, total) {
  const bytes = new Uint8Array(total), c = await caja(), juego = enlace(`${cual}-completo`);
  let van = 0, deRed = false, dicho = 0, desde = 0;
  const sumar = n => {
    van += n;
    if (van === total || Math.abs(van - dicho) > 2e5) { dicho = van; postMessage({ avance: { cual, van, total, deRed } }); }
  };
  try {
    const urls = partes.map(enlace), copias = await Promise.all(urls.map(u => c?.match(u)));
    const versiones = await Promise.all(urls.map((u, k) => version(u, copias[k]))), sinRed = versiones.includes(null);
    // Sin red sirve lo guardado, pero solo el juego completo: una actualización a medias deja partes de dos modelos distintos
    if (sinRed && await (await c?.match(juego))?.text() !== copias.map(r => r?.headers.get("x-version")).join()) throw new Falla("sin_red", cual);
    for (const [k, url] of urls.entries()) {
      const v = versiones[k], r = copias[k];
      let largo;
      if (sinRed || r && v !== "?" && r.headers.get("x-version") === v) {
        const b = new Uint8Array(await r.arrayBuffer());
        largo = b.length;
        if (desde + largo > total) throw new Falla("danado", url);
        bytes.set(b, desde); sumar(largo);
      } else {
        deRed = true;
        largo = await bajarParte(url, bytes, desde, sumar);
        // guardar puede fallar (modo privado, disco lleno): se usa igual y la próxima vez se baja otra vez
        await c?.put(url, new Response(bytes.subarray(desde, desde + largo), { headers: { "x-version": v } })).catch(() => {});
      }
      desde += largo;
    }
    if (desde !== total) throw new Falla("danado", `llegaron ${desde} de ${total} bytes`);
    if (!sinRed) await c?.put(juego, new Response(versiones.join())).catch(() => {});
  } catch (e) {
    if (e.clase === "danado") await olvidar(partes);
    throw e;
  }
  return bytes;
}
const olvidar = async partes => { const c = await caja(); for (const p of partes) await c?.delete(enlace(p)); };

// ---------- arrancar ONNX Runtime
let arranque;
async function arrancar(quiere) {
  if ((!quiere || quiere === "webgpu") && "Suspending" in WebAssembly && navigator.gpu) {
    const a = await navigator.gpu.requestAdapter().catch(() => null);
    conGpu = !!a && !a.isFallbackAdapter && !a.info?.isFallbackAdapter;
  }
  const nombre = conGpu ? "jspi" : "wasm", { archivos } = await pedirJson("ort/version.json");
  const wasm = conGpu ? "ort-wasm-simd-threaded.jspi.wasm" : "ort-wasm-simd-threaded.wasm";
  const [modulo, binario] = await Promise.all([
    import(`./ort/ort.${nombre}.min.mjs`).catch(e => { throw new Falla("sin_red", e.message); }),
    bajar("ort", [`ort/${wasm}`], archivos[wasm])]);
  ort = modulo;
  ort.env.wasm.wasmPaths = enlace("ort/");
  ort.env.wasm.wasmBinary = binario.buffer;
  // varios hilos solo si el servidor manda las cabeceras COOP y COEP. Sin ellas funciona igual, con uno
  ort.env.wasm.numThreads = self.crossOriginIsolated ? Math.min(4, Math.max(1, (navigator.hardwareConcurrency || 2) >> 1)) : 1;
  ort.env.logLevel = "error";
}

// ---------- control: ¿la GPU de este equipo da lo mismo que la CPU?
function crc(bytes, salto) {
  let c = -1;
  for (let i = 0; i < bytes.length; i += salto) {
    c ^= bytes[i];
    for (let b = 0; b < 8; b++) c = c >>> 1 ^ (c & 1 && 0xEDB88320);
  }
  return ~c >>> 0;
}
// La misma entrada fija que arma web/construir_mundo.py
const FIJAS = {
  oido() {
    const x = new Float32Array(N);
    for (let i = 0, s = 12345; i < N; i++) {
      const t = i / SR;
      s = Math.imul(s, 1103515245) + 12345 | 0;
      x[i] = 0.45 * Math.sin(2 * Math.PI * (2000 * t + 300 * t * t)) * (0.5 - 0.5 * Math.cos(6 * Math.PI * t)) + 0.02 * ((s >>> 16) / 32768 - 1);
    }
    return [x, [1, N]];
  },
  ojo({ lado }) {
    const L = lado * lado, x = new Float32Array(3 * L);
    [[3, 1], [1, 4], [5, 2]].forEach(([a, b], c) => {
      for (let i = 0; i < L; i++) x[c * L + i] = Math.sin(2 * Math.PI * (a * (i % lado) + b * (i / lado | 0)) / lado);
    });
    return [x, [1, 3, lado, lado]];
  },
};
// Cuánto se aleja la GPU de lo esperado, en logits. Infinito si no sirve.
async function desvio(cual, sesion, info, control) {
  try {
    const [sal] = await pasar(sesion, info, ...FIJAS[cual](info));
    if (!sal.every(Number.isFinite)) return Infinity;
    return control ? Math.max(...control.salidas.map((k, j) => Math.abs(sal[k] - control.logits[j]))) : 0;
  } catch { return Infinity; }
}
// Una marca mientras se prueba la GPU: si el navegador se cae en ese momento, la próxima vez se usa la CPU.
async function marca(cambio) {
  const c = await caja(), url = enlace("probando-gpu");
  if (cambio === "poner") return c?.put(url, new Response("1")).catch(() => {});
  if (cambio === "quitar") return c?.delete(url);
  return !!(await c?.match(url));
}

// ---------- modelos
// Cuánta memoria tiene el equipo, en GB. Un celular dice máximo 8. Safari y Firefox no dicen: se tratan como uno justo.
// Si se pasa, el celular cierra la pestaña. En modo ligero ONNX Runtime no prepara los pesos de antemano: pide mucha menos
// memoria y responde un poco más despacio. Con menos de 16 va así y por la CPU: la GPU pide el doble y tarda más en arrancar.
const memoria = navigator.deviceMemory || 4;
// Un WASM de una línea con instrucciones SIMD. ONNX Runtime las necesita: Safari las trae desde la 16.4 y Chrome desde la 91
const SIMD = [0, 97, 115, 109, 1, 0, 0, 0, 1, 5, 1, 96, 0, 1, 123, 3, 2, 1, 0, 10, 10, 1, 8, 0, 65, 0, 253, 15, 253, 98, 11];
const desinflar = b => new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer();
async function pasar(sesion, info, x, forma, salidas = ["logits"]) {
  const r = await sesion.run({ [info.entrada]: new ort.Tensor("float32", x, forma) }, salidas);
  return salidas.map(s => Float32Array.from(r[s].data));
}

async function abrir(cual, quiere = memoria < 16 ? "ligero" : undefined) {
  // se mira antes de bajar nada: son más de 100 MB que no servirían
  if (!WebAssembly.validate(Uint8Array.from(SIMD))) throw new Falla("otra", "este navegador no tiene WebAssembly SIMD");
  const inicio = performance.now(), info = await pedirJson(`${cual}.json`, cual === "ojo" ? null : undefined);
  if (!info?.partes) throw new Falla("no_esta", cual);
  if (!arranque) {
    if (await marca()) { quiere = "ligero"; await marca("quitar"); }
    arranque = arrancar(quiere);
    arranque.catch(() => { arranque = null; });
  }
  const [todo] = await Promise.all([bajar(cual, info.partes, info.bytes), arranque]), bajado = performance.now();
  const bytes = todo.subarray(0, info.red), mapa = info.red && await desinflar(todo.subarray(info.red));      // el de lugar trae detrás nuestro mapa
  postMessage({ avance: { cual, van: info.bytes, total: info.bytes, preparando: true } });
  return enTurno(async () => {
    const ligero = quiere === "ligero";
    let sesion, red, motor = "wasm", lejos = null;
    const crear = async donde => ort.InferenceSession.create(red ||= await sinPesos(bytes, cual), {
      executionProviders: [donde], externalData: [{ path: cual, data: bytes }], graphOptimizationLevel: ligero ? "disabled" : "all", logSeverityLevel: 3 });
    if (conGpu && FIJAS[cual] && (!quiere || quiere === "webgpu")) {
      const c = await pedirJson(`${cual}_control.json`, null).catch(() => null);
      await marca("poner");
      sesion = await crear("webgpu").catch(() => null);
      // el control solo vale si salió de este mismo archivo
      lejos = sesion ? await desvio(cual, sesion, info, c?.firma === crc(bytes, 4096) ? c : null) : Infinity;
      if (lejos < 0.5) motor = "webgpu";
      else { await sesion?.release().catch(() => {}); sesion = null; }
      await marca("quitar");
    }
    try { sesion ||= await crear("wasm"); }
    catch (e) {
      if (/memory|alloc|abort/i.test(e.message)) throw new Falla("memoria", e.message);
      if (/no available backend/.test(e.message)) throw new Falla("otra", e.message);      // no arrancó ONNX Runtime: el modelo está bien
      await olvidar(info.partes);
      throw new Falla("danado", e.message);
    }
    return { sesion, mapa, info, motor, ligero, lejos, hilos: ort.env.wasm.numThreads, tiempos: { bajar: bajado - inicio, crear: performance.now() - bajado } };
  });
}

function modelo(cual, quiere) {
  if (!abiertos.has(cual)) {
    // si llegó dañado, se baja una vez más antes de rendirse
    const p = abrir(cual, quiere).catch(e => { if (e.clase !== "danado") throw e; return abrir(cual, quiere); });
    abiertos.set(cual, p);
    p.catch(() => abiertos.delete(cual));
  }
  return abiertos.get(cual);
}

async function correr(cual, x, forma, salidas) {
  const m = await modelo(cual);
  try { return await enTurno(() => pasar(m.sesion, m.info, x, forma, salidas)); }
  catch (e) {
    if (m.motor !== "webgpu") throw e;
    abiertos.delete(cual);                   // la GPU se cayó a mitad de camino: se sigue en la CPU
    const n = await modelo(cual, "ligero");
    return enTurno(() => pasar(n.sesion, n.info, x, forma, salidas));
  }
}

// Nuestro mapa: qué tan probable es ver cada ave en el cuadro de 1 grado donde cae el punto. Lo arma y lo explica mapa_propio(),
// en web/construir_mundo.py
function enElMapa(mapa, lat, lon) {
  const entre = (v, tope) => Math.max(0, Math.min(tope, Math.floor(v))), cuadro = entre(lat + 90, 179) * 360 + entre(lon + 180, 359);
  const cuantas = new Uint16Array(mapa, 0, 180 * 360), b = new Uint8Array(mapa, cuantas.byteLength), n = b.length / 3, sale = [];
  let k = 0, i = 0;
  for (let c = 0; c < cuadro; c++) k += cuantas[c];
  for (const hasta = k + cuantas[cuadro]; k < hasta; k++) sale.push([i += b[k] | b[n + k] << 8, b[2 * n + k] / 255]);
  return sale;
}

// ---------- lo que pide la página
const OFICIOS = {
  // ¿El modelo ya está en este equipo? No baja nada
  async guardado({ cual }) {
    const c = await caja(), info = await pedirJson(`${cual}.json`, null).catch(() => null);
    if (!info || !c) return false;
    for (const p of info.partes) if (!await c.match(enlace(p))) return false;
    return true;
  },
  async abrir({ cual, motor }) {
    const { sesion, mapa, ...m } = await modelo(cual, motor);
    return m;
  },
  // Deja listo un audio: sus tramos, el dibujo y si se oye algo
  async escuchar({ x, de }) {
    const y = a32(x, de);
    let pico = 0;
    for (const v of y) if (Math.abs(v) > pico) pico = Math.abs(v);
    if (y.length < SR / 2 || pico < 1e-4) return { vacio: true };
    const inicios = cortar(y.length), fuerza = energia(y, inicios);
    audio = { y, inicios };
    return { pico, segundos: y.length / SR, dibujo: analizar(y),
      tramos: inicios.map((ini, k) => ({ k, ini: ini / SR, fin: Math.min(ini + N, y.length) / SR, energia: fuerza[k] })) };
  },
  async tramo({ k }) {
    const { y, inicios } = audio, [logits] = await correr("oido", tramo(y, inicios[k]), [1, N]);
    return logits;
  },
  // Una vista de la foto. mapa: qué tan probable es que haya un ave en cada pedazo
  async foto({ x, lado }) {
    const [logits, mapa] = await correr("ojo", x, [1, 3, lado, lado], ["logits", "mapa"]);
    return { logits, mapa };
  },
  // Qué tan probable es ver cada ave ahí, como en mundo/lugar.py: lo que dice el modelo o la mitad de lo que dice nuestro mapa,
  // lo que sea mayor. Donde el modelo no opina vale el mapa completo. puntos: [[lat, lon, semana], ...]. De varios queda el mayor
  async lugar({ puntos, cuantas }) {
    const { info, mapa } = await modelo("lugar"), [p] = await correr("lugar", Float32Array.from(puntos.flat()), [puntos.length, 3], [info.salida]);
    const g = new Float32Array(cuantas), n = info.clases.length, conoce = new Set(info.clases);
    const poner = (i, v) => { if (v > g[i]) g[i] = v; };
    for (let j = 0; j < p.length; j++) if (info.clases[j % n] >= 0) poner(info.clases[j % n], p[j]);
    for (const [lat, lon] of puntos) for (const [i, v] of enElMapa(mapa, lat, lon)) poner(i, conoce.has(i) ? v / 2 : v);
    return g;
  },
};

onmessage = async ({ data: { id, que, ...datos } }) => {
  try { postMessage({ id, valor: await OFICIOS[que](datos) }); }
  catch (e) { postMessage({ id, error: { clase: e.clase || "otra", texto: String(e?.message || e) } }); }
};
