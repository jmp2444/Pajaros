// Trabaja aparte para que la página no se congele: baja los modelos, los deja guardados en el equipo y los corre.
// En un equipo con memoria de sobra usa la GPU (WebGPU), si el navegador la presta y da lo que debe dar; si no, la CPU (WASM).
// En los demás, que son casi todos los celulares, va derecho a la CPU en modo ligero.
import { SR, N, bajar as a32, cortar, tramo, energia, analizar } from "./audio.js";
import { sinPesos } from "./onnx.js";

const AQUI = new URL("./", import.meta.url), CAJA = "quien-canta-mundo";
// La huella de la lista de aves de esta página: con un modelo armado con otra lista saldrían los nombres cambiados. La pone
// web/construir_mundo.py
const LISTA = "e05cfaf72d0f";
// Con señal muy mala un pedido no falla: se queda esperando. Pasados estos milisegundos sin que llegue nada se da por perdido
const QUIETO = 20000;
const abiertos = new Map();                  // modelo -> promesa de { sesion, info, motor, mapa }
const vivos = new Map(), fijos = new Map();  // modelo -> lo que hay en la memoria, y el .json con el que se abrió la primera vez
let ort, conGpu = false, turno = Promise.resolve(), audio;

class Falla extends Error { constructor(clase, texto) { super(texto); this.clase = clase; } }
const espera = ms => new Promise(r => setTimeout(r, ms));
const conTope = (p, ms) => Promise.race([p, espera(ms).then(() => { throw new TypeError("no contesta"); })]);
const enlace = ruta => new URL(ruta, AQUI).href;
// ONNX Runtime corre una cosa a la vez
const enTurno = f => { const p = turno.then(f); turno = p.catch(() => {}); return p; };

// ---------- bajar
async function pedirJson(ruta, falta, cache = "no-cache") {
  const pide = cache => conTope(fetch(enlace(ruta), { cache }), QUIETO);
  let r;
  // sin red puede servir lo que recuerde el navegador, menos si lo que se quiere es lo que hay ahora en el servidor
  try { r = await pide(cache).catch(e => { if (cache === "no-store") throw e; return pide("force-cache"); }); }
  catch { throw new Falla("sin_red", ruta); }
  if (r.ok) try { return await r.json(); } catch { /* un 404 disfrazado de página */ }
  if (falta !== undefined && (r.ok || r.status === 404)) return falta;
  throw new Falla("servidor", `${ruta} ${r.status}`);
}

// Cada modelo se guarda como un juego: sus partes, cada una con su huella por nombre, y de último su .json, que trae su propia
// calibración. Si el .json está, el juego está entero. Mientras baja uno nuevo sirve el anterior, y nunca se revuelven.
const caja = async () => { try { return await caches.open(CAJA); } catch { return null; } };
const llave = (cual, cosa) => enlace(`${cual}/${cosa}`);
async function juego(cual) {
  const r = await (await caja())?.match(llave(cual, "juego")), info = r && await r.json();
  return info?.lista === LISTA ? info : null;
}
const delServidor = cual => pedirJson(`${cual}.json`, cual === "ojo" ? null : undefined, "no-store");
// La misma huella que pone web/construir_mundo.py. Sin https el navegador no la sabe sacar
async function huella(b) {
  return crypto.subtle ? Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", b), 0, 6), v => v.toString(16).padStart(2, "0")).join("") : "";
}
// Borra las partes de un modelo que no sean estas
async function limpiar(cual, huellas) {
  const c = await caja(), sirven = new Set(["juego", ...huellas].map(h => llave(cual, h)));
  for (const { url } of await c?.keys() || []) if (url.startsWith(llave(cual, "")) && !sirven.has(url)) await c.delete(url);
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

// Junta las partes de un modelo. Las que ya están en el equipo no se vuelven a bajar. nuevo: al terminar queda como el juego guardado.
async function bajar(cual, info, nuevo) {
  const { partes, huellas, bytes: total } = info, bytes = new Uint8Array(total), c = await caja();
  let van = 0, deRed = false, dicho = 0, desde = 0, guardado = !!c;
  const sumar = n => {
    van += n;
    if (van === total || Math.abs(van - dicho) > 2e5) { dicho = van; postMessage({ avance: { cual, van, total, deRed } }); }
  };
  // guardar puede fallar (modo privado, disco lleno): se usa igual, la página lo dice y la próxima vez se baja otra vez
  const guardar = (cosa, cuerpo) => c?.put(llave(cual, cosa), new Response(cuerpo)).catch(() => { guardado = false; });
  for (const [k, parte] of partes.entries()) {
    const r = await c?.match(llave(cual, huellas[k])), b = await r?.arrayBuffer().catch(() => null);
    if (b && await huella(b) === huellas[k]) { bytes.set(new Uint8Array(b), desde); desde += b.byteLength; sumar(b.byteLength); continue; }
    deRed = true;
    const largo = await bajarParte(enlace(parte), bytes, desde, sumar), nueva = bytes.subarray(desde, desde + largo), suya = await huella(nueva);
    // no cuadra si llegó mal o si, mientras bajaba, publicaron otro modelo
    if (suya && suya !== huellas[k]) throw new Falla("danado", parte);
    await guardar(huellas[k], nueva);
    desde += largo;
  }
  if (desde !== total) throw new Falla("danado", `llegaron ${desde} de ${total} bytes`);
  if (nuevo && guardado) await guardar("juego", JSON.stringify(info));
  return { bytes, guardado };
}

// ---------- arrancar ONNX Runtime
let arranque;
async function arrancar(quiere) {
  const cayo = await marca();
  if (cayo) await marca("quitar");
  else if ((!quiere || quiere === "webgpu") && "Suspending" in WebAssembly && navigator.gpu) {
    const a = await navigator.gpu.requestAdapter().catch(() => null);
    conGpu = !!a && !a.isFallbackAdapter && !a.info?.isFallbackAdapter;
  }
  const { archivos, huellas } = await pedirJson("ort/version.json"), base = `ort-wasm-simd-threaded${conGpu ? ".jspi" : ""}`, wasm = `${base}.wasm`;
  // de estos no se sabe cuánto ha llegado: se esperan más
  const traer = ruta => conTope(import(enlace(ruta)), 3 * QUIETO).catch(e => { throw new Falla("sin_red", e.message); });
  const [modulo, { bytes }] = await Promise.all([
    traer(`ort/ort.${conGpu ? "jspi" : "wasm"}.min.mjs`),
    bajar("ort", { partes: [`ort/${wasm}`], huellas: [huellas[wasm]], bytes: archivos[wasm] }),
    traer(`ort/${base}.mjs`)]);                // este lo pide ONNX Runtime después, por su cuenta. Se trae ya: si no llega, se sabe aquí
  limpiar("ort", Object.values(huellas)).catch(() => {});
  ort = modulo;
  ort.env.wasm.wasmPaths = { mjs: enlace(`ort/${base}.mjs`) };
  ort.env.wasm.wasmBinary = bytes.buffer;
  // varios hilos solo si el servidor manda las cabeceras COOP y COEP. Sin ellas funciona igual, con uno
  ort.env.wasm.numThreads = self.crossOriginIsolated ? Math.min(4, Math.max(1, (navigator.hardwareConcurrency || 2) >> 1)) : 1;
  ort.env.logLevel = "error";
}

// ---------- control: ¿la GPU de este equipo da lo mismo que la CPU?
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
// Cuánto se aleja la GPU de lo esperado, en logits. Infinito si no sirve o si no hay con qué comparar.
async function desvio(cual, sesion, info) {
  try {
    const { salidas, logits } = info.control, [sal] = await pasar(sesion, info, ...FIJAS[cual](info));
    return sal.every(Number.isFinite) ? Math.max(...salidas.map((k, j) => Math.abs(sal[k] - logits[j]))) : Infinity;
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

// Un error que deja a ONNX Runtime inservible: motor.js cierra este trabajador y arranca otro, con todo de cero
const deCero = e => Object.assign(e, { deCero: true });
async function abrir(cual, quiere = memoria < 16 ? "ligero" : undefined) {
  // se mira antes de bajar nada: son más de 100 MB que no servirían
  if (!WebAssembly.validate(Uint8Array.from(SIMD))) throw new Falla("otra", "este navegador no tiene WebAssembly SIMD");
  // El juego guardado sirve sin preguntarle nada a la red. Si ya hay uno más nuevo, de eso se encarga novedad()
  const inicio = performance.now(), mio = fijos.get(cual) || await juego(cual), info = mio || await delServidor(cual);
  if (!info?.partes) throw new Falla("no_esta", cual);
  if (info.lista !== LISTA) throw new Falla("vieja", cual);
  arranque ||= arrancar(quiere).catch(e => { throw deCero(e); });
  const [{ bytes: todo, guardado }] = await Promise.all([bajar(cual, info, !mio), arranque]).catch(async e => {
    // lo guardado estaba incompleto y el servidor ya tiene otro: se olvida, para empezar con ese
    if (e.clase === "danado" && mio) { fijos.delete(cual); await (await caja())?.delete(llave(cual, "juego")); }
    throw e;
  }), bajado = performance.now();
  const bytes = todo.subarray(0, info.red), mapa = info.red && await desinflar(todo.subarray(info.red));      // el de lugar trae detrás nuestro mapa
  postMessage({ avance: { cual, van: info.bytes, total: info.bytes, preparando: true } });
  return enTurno(async () => {
    const ligero = quiere === "ligero";
    if (memoria < 16) await cerrar({ oido: "ojo", ojo: "oido" }[cual]);
    let sesion, red, motor = "wasm", lejos = null;
    // las matrices en 4 bits se abren una sola vez, al cargar. En modo ligero no: abrirlas al correr es lo que ahorra memoria
    const crear = async donde => ort.InferenceSession.create(red ||= await sinPesos(bytes, cual), {
      executionProviders: [donde], externalData: [{ path: cual, data: bytes }], graphOptimizationLevel: ligero ? "disabled" : "all", logSeverityLevel: 3,
      ...(donde === "wasm" && !ligero && { extra: { session: { disable_quant_qdq: "1" } } }) });
    if (conGpu && FIJAS[cual] && (!quiere || quiere === "webgpu")) {
      await marca("poner");
      sesion = await crear("webgpu").catch(() => null);
      lejos = sesion ? await desvio(cual, sesion, info) : Infinity;
      if (lejos < 0.5) motor = "webgpu";
      else { await sesion?.release().catch(() => {}); sesion = null; }
      await marca("quitar");
    }
    try { sesion ||= await crear("wasm"); }
    catch (e) { throw deCero(new Falla(/memory|alloc|abort/i.test(e.message) ? "memoria" : "otra", e.message)); }
    const m = { sesion, mapa, info, motor, ligero, lejos, guardado, hilos: ort.env.wasm.numThreads, tiempos: { bajar: bajado - inicio, crear: performance.now() - bajado } };
    fijos.set(cual, info); vivos.set(cual, m);
    return m;
  });
}

function modelo(cual, quiere) {
  if (!abiertos.has(cual)) {
    // Si llegó dañado, se baja una vez más antes de rendirse. Si ya se había abierto no: podría volver otro distinto, con la página
    // a mitad de una cuenta
    const fijo = fijos.has(cual), p = abrir(cual, quiere).catch(e => { if (e.clase !== "danado" || fijo) throw e; return abrir(cual, quiere); });
    abiertos.set(cual, p);
    p.catch(() => abiertos.delete(cual));
  }
  return abiertos.get(cual);
}
// En un celular no caben juntos el oído y el ojo: para abrir uno se cierra el otro, que se abre solo cuando vuelva a hacer falta.
// Si no quedó guardado se deja, porque habría que bajarlo otra vez.
async function cerrar(cual) {
  const m = vivos.get(cual);
  if (!m?.guardado) return;
  vivos.delete(cual); abiertos.delete(cual);
  postMessage({ avance: { cual, cerrado: true } });
  await m.sesion.release().catch(() => {});
}

async function correr(cual, ...lo) {
  const m = await modelo(cual);
  try {
    const sale = await enTurno(() => vivos.get(cual) === m && pasar(m.sesion, m.info, ...lo));
    return sale || correr(cual, ...lo);      // mientras esperaba turno lo cerraron: se abre otra vez
  } catch (e) {
    if (m.motor !== "webgpu") throw e;
    abiertos.delete(cual);                   // la GPU se cayó a mitad de camino: se sigue en la CPU
    const n = await modelo(cual, "ligero");
    return enTurno(() => pasar(n.sesion, n.info, ...lo));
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
  async guardado({ cual }) { return !!await juego(cual); },
  // ¿Hay uno más nuevo que el guardado? null si no. Si sí, cuántos bytes pesa, o 0 si ya bajó todo o solo cambió la calibración. Al
  // servidor se le pregunta solo si la página ya es de otra versión, para no gastar datos. De paso borra lo que quedó de versiones viejas.
  async novedad({ cual }) {
    const c = await caja(), mio = await juego(cual), igual = x => JSON.stringify(x) === JSON.stringify(mio);
    if (!mio) return null;
    let otro;
    try { otro = await pedirJson(`${cual}.json`, mio); if (!igual(otro)) otro = await delServidor(cual); }
    catch { return null; }                                     // sin red no se sabe. Lo que ya bajó del nuevo se queda
    if (otro?.lista !== LISTA) return null;                    // es para una página más nueva que esta
    await limpiar(cual, [...mio.huellas, ...otro.huellas]);
    if (igual(otro)) return null;
    for (const h of otro.huellas) if (!await c.match(llave(cual, h))) return otro.bytes;
    return 0;
  },
  // Baja el nuevo aparte. El que está abierto sigue igual: el nuevo sirve desde la próxima vez que se abra la página
  async actualizar({ cual }) { return (await bajar(cual, await delServidor(cual), true)).guardado; },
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
    if (!audio) throw new Falla("sin_audio");                  // lo tenía el trabajador anterior, que se cayó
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
  catch (e) { postMessage({ id, error: { clase: e.clase || "otra", texto: String(e?.message || e), deCero: e.deCero } }); }
};
