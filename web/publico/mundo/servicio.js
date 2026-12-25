// Deja la página guardada para abrirla sin conexión, por ejemplo en el monte. No toca los modelos: de esos se
// encarga trabajador.js. Con red siempre sirve lo nuevo; lo guardado solo sale si la red no responde.
// Empieza a servir la próxima vez que se abra la página. No toma la que ya está abierta (clients.claim): en Firefox eso dejaba
// sus pedidos un minuto en espera.
const CAJA = "quien-canta-pagina", PACIENCIA = 6000;
const PAGINA = ["./", "mundo.css", "pagina.js", "datos.js", "motor.js", "descarga.js", "lugar.js", "lugares.js", "respuesta.js", "cuenta.js", "sonido.js", "audio.js", "foto.js", "ojo.js",
  "lista.js", "completo.js", "trabajador.js", "onnx.js", "especies.json", "calibracion.json", "oido.json", "oido_control.json", "lugar.json", "otras.json", "licencia_birdnet.txt",
  "ort/version.json", "ort/ort.wasm.min.mjs", "ort/ort-wasm-simd-threaded.mjs", "ort/ort.jspi.min.mjs", "ort/ort-wasm-simd-threaded.jspi.mjs",
  "../guia.css", "../datos.json", "../img/portada.jpg", "../img/siluetas.svg"];
// Los cantos de ejemplo se guardan al oírlos. Estos otros pueden no existir todavía, y eso también se guarda: así, con mala
// señal, la página no se queda esperando para saberlo
const QUIZA = ["ojo.json", "ojo_control.json"];

const pesado = u => /\.onnx(\.\d+)?$|\.wasm$|\.bin$|\/api\//.test(u.pathname);

addEventListener("install", e => e.waitUntil((async () => {
  const c = await caches.open(CAJA);
  await c.addAll(PAGINA);
  await Promise.all(QUIZA.map(u => fetch(u).then(r => c.put(u, r)).catch(() => {})));
  await skipWaiting();
})()));
let mala = 0;                                // cuándo se vio por última vez que la red no contesta
addEventListener("fetch", e => {
  const q = e.request, u = new URL(q.url);
  if (q.method !== "GET" || u.origin !== location.origin || pesado(u) || q.headers.has("range")) return;
  e.respondWith((async () => {
    const c = await caches.open(CAJA), guardado = () => c.match(q, { ignoreSearch: true });
    const red = fetch(q).then(r => { mala = 0; if (r.status === 200) e.waitUntil(c.put(u.pathname, r.clone())); return r; });
    red.catch(() => {});
    // con señal muy mala el pedido se queda esperando: pasados unos segundos sale lo guardado. Los que siguen ya no esperan
    const lento = new Promise(l => setTimeout(async () => { const r = await guardado(); if (r) mala ||= Date.now(); l(r); }, Date.now() - mala < 60000 ? 0 : PACIENCIA));
    try { return await Promise.race([red, lento.then(r => r || red)]); }
    catch (x) { const r = await guardado(); if (r) return r; throw x; }
  })());
});
