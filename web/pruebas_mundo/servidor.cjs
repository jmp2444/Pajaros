// Servidor local para probar la página mundial. Sirve web/publico como lo haría Cloudflare y sabe fingir fallas.
//   node servidor.cjs [puerto]        abre http://localhost:8790/mundo/
//   --completo                        además finge el motor completo en mundo/api/
//   --ojo                             además sirve un modelo de foto falso (lo arma falsos.py)
//   --sin-hilos                       sin COOP ni COEP, como si el navegador no los entendiera: WASM usa un solo hilo
const http = require("node:http"), fs = require("node:fs"), path = require("node:path"), { createHash } = require("node:crypto");

const PUB = path.join(__dirname, "..", "publico"), MUNDO = path.join(PUB, "mundo"), FALSOS = path.join(__dirname, "falsos"), SALIDAS = path.join(__dirname, "salidas");
const TIPOS = { html: "text/html; charset=utf-8", js: "text/javascript; charset=utf-8", mjs: "text/javascript; charset=utf-8", css: "text/css; charset=utf-8",
  json: "application/json", wasm: "application/wasm", svg: "image/svg+xml", jpg: "image/jpeg", png: "image/png", mp3: "audio/mpeg", wav: "audio/wav", txt: "text/plain; charset=utf-8" };

// Las mismas cabeceras que manda Cloudflare: las reglas de web/publico/_headers que le tocan a cada ruta
const REGLAS = [];
for (const l of fs.readFileSync(path.join(PUB, "_headers"), "utf8").split(/\r?\n/)) {
  const m = /^\s+([\w-]+):\s*(.+?)\s*$/.exec(l);
  if (m) REGLAS.at(-1).pone[m[1]] = m[2];
  else if (l.trim()) REGLAS.push({ va: new RegExp(`^${l.trim().split("*").map(x => x.replace(/[^\w/-]/g, "\\$&")).join(".*")}$`), pone: {} });
}
// Y las de _redirects, que van antes que los archivos
const DESVIOS = new Map(fs.readFileSync(path.join(PUB, "_redirects"), "utf8").split(/\r?\n/).filter(l => l.trim() && !l.startsWith("#")).map(l => l.trim().split(/\s+/)).map(([de, a, n]) => [de, { a, n: +n }]));
const cabeceras = ruta => Object.assign({}, ...REGLAS.filter(r => r.va.test(ruta)).map(r => r.pone));

const huella = b => createHash("sha256").update(b).digest("hex").slice(0, 12), json = (...r) => JSON.parse(fs.readFileSync(path.join(...r), "utf8"));
// A los modelos de falsos/ se les pone aquí lo que web/construir_mundo.py les pone a los de la página
const sellados = new Map();
function sellar(f) {
  if (!sellados.has(f)) {
    const d = json(f);
    sellados.set(f, Buffer.from(JSON.stringify({ lista: json(MUNDO, "lugar.json").lista, huellas: d.partes.map(p => huella(fs.readFileSync(path.join(f, "..", p)))),
      cuenta: json(MUNDO, "calibracion.json")[/ojo\.json$/.test(f) ? "foto" : "sonido"], ...d })));
  }
  return sellados.get(f);
}
// Otra versión del oído: el mismo modelo con un campo de más al comienzo, así que todas sus partes son distintas. Y con una
// calibración propia que se nota: nada le parece un ave
let otra = {};
function otraVersion(version) {
  if (otra.version !== version) {
    const d = json(MUNDO, "oido.json"), b = Buffer.concat([Buffer.from([0x12, version.length]), Buffer.from(version), ...d.partes.map(p => fs.readFileSync(path.join(MUNDO, p)))]);
    const tam = fs.statSync(path.join(MUNDO, d.partes[0])).size, partes = d.partes.map((_, k) => b.subarray(k * tam, d.partes[k + 1] ? (k + 1) * tam : b.length));
    otra = { version, "oido.json": Buffer.from(JSON.stringify({ ...d, version, cuenta: { ...d.cuenta, umbral_no_ave: 2 }, bytes: b.length, huellas: partes.map(huella) })), ...Object.fromEntries(d.partes.map((p, k) => [p, partes[k]])) };
  }
  return otra;
}

// control se puede cambiar mientras corre:
//   freno: bytes por segundo. caida: regla de las rutas que cortan la conexión. error: regla de las que responden 503
//   corta: se caen a la mitad la primera vez. atasca: lo mismo, pero se quedan quietas sin cerrar. cuelga: nunca responden, como con señal muy mala
//   cambia(ruta, texto): otra versión de un .js, para comparar variantes. version: el nombre de otra versión del oído. permisos: otra Permissions-Policy. hilos: false quita COOP y COEP. ojo: servir el modelo de foto falso, "real" para la red de verdad de falsos/real/ o "pagina" para la que ya esté en web/publico/mundo/. Sin esto no hay modelo de foto. oido: otro oído, en una carpeta de falsos/. archivos: { ruta: archivo del disco }. completo: null o { estado, sonido, foto } con lo que responde el motor falso
async function servir(puerto = 0, control = {}) {
  const pedidos = [];
  const servidor = http.createServer(async (q, r) => {
    const ruta = decodeURIComponent(new URL(q.url, "http://x").pathname);
    pedidos.push({ metodo: q.method, ruta, rango: q.headers.range });
    if (control.caida?.test(ruta)) return q.socket.destroy();
    if (control.cuelga?.test(ruta)) return;
    if (control.error?.test(ruta)) { r.writeHead(503); return r.end(); }
    const cab = { ...cabeceras(ruta), ...(control.permisos && { "Permissions-Policy": control.permisos }) };
    if (control.hilos === false) for (const c in cab) if (/^Cross-Origin-/.test(c)) delete cab[c];
    if (DESVIOS.has(ruta)) { const { a, n } = DESVIOS.get(ruta); r.writeHead(n, { ...cab, Location: a }); return r.end(); }
    if (ruta.startsWith("/mundo/api/")) return completo(q, r, ruta.split("/").pop(), cab);
    // lo que una prueba saca de la página y pesa mucho (audio crudo, logits) va derecho al disco, sin pasar por la memoria de node
    if (q.method === "PUT" && ruta.startsWith("/salidas/")) return q.pipe(fs.createWriteStream(path.join(SALIDAS, path.basename(ruta)))).on("finish", () => { r.writeHead(204); r.end(); });

    const archivo = ruta.replace(/\/$/, "/index.html");
    // los audios y fotos de falsos.py quedan en /falsos/. Van por el servidor y no simulados: el modo sin conexión no ve lo simulado
    let f = ruta.startsWith("/falsos/") ? path.join(FALSOS, path.basename(ruta)) : path.join(PUB, archivo);
    if (control.ojo !== "pagina" && /^\/mundo\/ojo\.(json|onnx)/.test(archivo)) f = control.ojo ? path.join(FALSOS, control.ojo === "real" ? "real" : "", path.basename(archivo)) : f + ".no";
    if (!path.resolve(f).startsWith(path.resolve(PUB)) && !path.resolve(f).startsWith(FALSOS)) { r.writeHead(403); return r.end(); }
    if (control.archivos?.[ruta]) f = control.archivos[ruta];                       // un canto o una foto de data/, para p_ajuste.cjs
    else if (control.oido && /^\/mundo\/oido\.(json|onnx)/.test(archivo)) f = path.join(FALSOS, control.oido, path.basename(archivo));
    let s;
    try { s = fs.statSync(f); if (s.isDirectory()) throw 0; } catch { r.writeHead(404, cab); return r.end("no está"); }
    // lo que no sale tal cual del disco
    const texto = /\.js$/.test(ruta) && control.cambia?.(ruta, fs.readFileSync(f, "utf8"));
    const hecho = texto ? Buffer.from(texto) : control.version && otraVersion(control.version)[path.relative(MUNDO, f)] || f.startsWith(FALSOS) && /(oido|ojo)\.json$/.test(f) && sellar(f);
    const largo = hecho ? hecho.length : s.size;
    cab["Content-Type"] = TIPOS[f.split(".").pop()] || "application/octet-stream";
    cab.ETag = `"${hecho ? huella(hecho) : `${s.size.toString(16)}-${Math.round(s.mtimeMs).toString(16)}`}"`;
    cab["Cache-Control"] = "public, max-age=0, must-revalidate";
    cab["Accept-Ranges"] = "bytes";
    if (q.headers["if-none-match"] === cab.ETag) { r.writeHead(304, cab); return r.end(); }
    let desde = 0;
    const m = /^bytes=(\d+)-$/.exec(q.headers.range || "");
    if (m) { desde = +m[1]; cab["Content-Range"] = `bytes ${desde}-${largo - 1}/${largo}`; }
    cab["Content-Length"] = largo - desde;
    r.writeHead(m ? 206 : 200, cab);
    if (q.method === "HEAD") return r.end();
    const seCorta = control.corta?.test(ruta), seAtasca = control.atasca?.test(ruta);
    if (!control.freno && !seCorta && !seAtasca) return hecho ? r.end(hecho.subarray(desde)) : fs.createReadStream(f, { start: desde }).pipe(r);
    // con freno, a pedazos
    const b = (hecho || fs.readFileSync(f)).subarray(desde), pedazo = Math.max(4096, Math.round((control.freno || 5e7) / 20));
    const corte = (seCorta || seAtasca) && !m ? b.length >> 1 : Infinity;
    for (let i = 0; i < b.length && !r.destroyed; i += pedazo) {
      if (i > corte) return seCorta && q.socket.destroy();
      await new Promise(l => r.write(b.subarray(i, i + pedazo), l));
      if (control.freno) await new Promise(l => setTimeout(l, 50));
    }
    r.end();
  });

  // Un motor completo de mentira. Guarda lo que le mandaron para revisarlo
  const recibidos = [];
  async function completo(q, r, que, cab) {
    const c = control.completo, json = (n, d) => { r.writeHead(n, { ...cab, "Content-Type": "application/json" }); r.end(JSON.stringify(d)); };
    if (!c) return json(404, { error: "no hay motor completo" });
    if (que === "estado") return json(200, { motor: "completo", sonido: !!c.sonido, foto: !!c.foto, ojo_grande: true });
    const partes = [];
    for await (const b of q) partes.push(b);
    const f = await new Response(Buffer.concat(partes), { headers: { "content-type": q.headers["content-type"] } }).formData(), a = f.get("archivo");
    recibidos.push({ que, nombre: a.name, tipo: a.type, bytes: a.size, contenido: Buffer.from(await a.arrayBuffer()), ...Object.fromEntries([...f].filter(([k]) => k !== "archivo")) });
    if (c.espera) await new Promise(l => setTimeout(l, c.espera));
    if (c.falla) return json(500, { error: "se dañó" });
    json(200, c[que]);
  }

  await new Promise((si, no) => { servidor.on("error", no); servidor.listen(puerto, "127.0.0.1", si); });
  return { url: `http://localhost:${servidor.address().port}`, control, pedidos, recibidos, cerrar: () => { servidor.closeAllConnections(); return new Promise(l => servidor.close(l)); } };
}

const EJEMPLO = {
  sonido: { estado: "ave", lista: [{ i: 10424, p: 0.83, lugar: 0.97 }, { i: 9000, p: 0.06, lugar: 0.4 }, { i: 8000, p: 0.04, lugar: 0.01 }, { i: 7000, p: 0.02, lugar: null }, { i: 6000, p: 0.01, lugar: 0.002 }], momentos: [{ ini: 0, fin: 5, i: 10424, p: 0.8 }] },
  foto: { estado: "quiza", lista: [{ i: 10424, p: 0.45, lugar: 0.97 }, { i: 9000, p: 0.3, lugar: 0.4 }], momentos: [], recorte: [0.6, 0.1, 0.3, 0.4], ojo_grande: false },
};
module.exports = { servir, sellar, EJEMPLO };

if (require.main === module) {
  const a = process.argv.slice(2), tiene = x => a.includes(x);
  servir(+a.find(x => /^\d+$/.test(x)) || 8790, { ojo: tiene("--ojo"), hilos: !tiene("--sin-hilos"), completo: tiene("--completo") && EJEMPLO })
    .then(s => console.log(`${s.url}/mundo/`));
}
