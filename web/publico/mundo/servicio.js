// Deja la página guardada para abrirla sin conexión, por ejemplo en el monte. No toca los modelos: de esos se
// encarga trabajador.js.
// La página sale siempre de un juego completo de archivos de la misma versión, aunque haya red: así nunca se revuelve un
// archivo nuevo con uno viejo. CAJA lleva la huella de todos juntos; la pone web/construir_mundo.py. Si algo cambia, el navegador
// nota que este archivo es otro, guarda aparte el juego nuevo y lo usa la próxima vez que se abra la página. La que ya está
// abierta termina con el suyo: por eso no hay skipWaiting. Tampoco clients.claim: en Firefox dejaba los pedidos de la primera
// visita un minuto en espera.
const CAJA = "quien-canta-pagina-ed0218e4c8ff";
const PAGINA = ["./", "mundo.css", "pagina.js", "datos.js", "motor.js", "descarga.js", "lugar.js", "lugares.js", "respuesta.js", "cuenta.js", "sonido.js", "audio.js", "foto.js", "exif.js", "ojo.js",
  "lista.js", "completo.js", "trabajador.js", "onnx.js", "especies.json", "calibracion.json", "oido.json", "lugar.json", "otras.json", "licencia_birdnet.txt",
  "ort/version.json", "ort/ort.wasm.min.mjs", "ort/ort-wasm-simd-threaded.mjs", "ort/ort.jspi.min.mjs", "ort/ort-wasm-simd-threaded.jspi.mjs",
  "letra/alegreya.woff2", "letra/alegreya-italica.woff2", "letra/OFL.txt", "../guia.css", "../datos.json", "../img/portada.jpg", "../img/siluetas.svg"];
// Estos pueden no existir todavía, y eso también se guarda. Si falta uno de los de arriba no se guarda nada
const QUIZA = ["ojo.json", "cantos/cantos.json"];

const pesado = u => /\.onnx(\.\d+)?$|\.wasm$|\.bin$|\/api\//.test(u.pathname);
const deHoy = u => new Request(u, { cache: "no-cache" });      // el navegador puede tener a mano uno de la versión anterior

addEventListener("install", e => e.waitUntil((async () => {
  const c = await caches.open(CAJA);
  await c.addAll(PAGINA.map(deHoy));
  await Promise.all(QUIZA.map(async u => {
    const r = await fetch(deHoy(u));
    if (!r.ok && r.status !== 404) throw new Error(`${u} ${r.status}`);
    await c.put(u, r);
  }));
})()));
addEventListener("activate", e => e.waitUntil((async () => {
  for (const n of await caches.keys()) if (n.startsWith("quien-canta-pagina") && n !== CAJA) await caches.delete(n);
})()));
addEventListener("fetch", e => {
  const q = e.request, u = new URL(q.url);
  // con no-store trabajador.js pregunta qué modelo hay ahora mismo en el servidor
  if (q.method !== "GET" || u.origin !== location.origin || pesado(u) || q.cache === "no-store" || q.headers.has("range")) return;
  e.respondWith((async () => {
    const c = await caches.open(CAJA), guardado = await c.match(q, { ignoreSearch: true });
    if (guardado) return guardado;
    const r = await fetch(q);                                    // los resúmenes y los cantos de ejemplo se guardan al usarlos
    if (r.status === 200) e.waitUntil(c.put(u.pathname, r.clone()));
    return r;
  })());
});
