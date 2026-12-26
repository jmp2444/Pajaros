// El lugar y la fecha: los tres caminos, la cuenta de nuevo sin volver a oír, que nada salga del equipo y que dé lo mismo
// que mundo/lugar.py, el del servidor, en cualquier parte del mundo.
const { canto, ok, python, lanzar, abrir, foto, respuesta, servir, fs, path, SALIDAS, RAIZ } = require("./comun.cjs");
const primera = p => p.evaluate(() => { const r = quienCanta.estadoSonido().r; return { i: r.lista[0].i, p: r.lista[0].p, g: r.lista[0].lugar }; });

// Entre estos hay mar abierto, los dos polos y la línea donde cambia la fecha
const SITIOS = { "Bogotá": [4.71, -74.07, "2026-12-24"], "Leticia, Amazonas": [-4.21, -69.94, "2026-03-10"], "Galápagos": [-0.75, -90.3, "2026-10-22"], "Nueva York": [40.71, -74.01, "2026-05-07"],
  "Madrid": [40.42, -3.7, "2026-06-15"], "Nairobi": [-1.29, 36.82, "2026-09-01"], "Delhi": [28.61, 77.21, "2026-02-28"], "Sídney": [-33.87, 151.21, "2026-01-31"], "Fiyi": [-17.7, 180, "2026-08-08"],
  "Atlántico, mar abierto": [-20, -10, "2026-04-20"], "Polo Norte": [90, 180, "2026-07-01"], "Polo Sur": [-90, -180, "2026-12-31"] };

async function comoElServidor(p) {
  const nombres = Object.keys(SITIOS), pagina = await p.evaluate(async sitios => {
    const { semana } = await import("/mundo/cuenta.js"), pedir = puntos => quienCanta.pedir("lugar", { puntos, cuantas: 11131 }), puntos = sitios.map(([a, b, f]) => [a, b, semana(f)]), solos = [];
    for (const x of puntos) solos.push([...await pedir([x])]);
    const juntos = await pedir(puntos);                      // un país son varios puntos: de cada ave queda el mayor
    return { solos, mayor: Math.max(...juntos.map((v, i) => Math.abs(v - Math.max(...solos.map(g => g[i]))))) };
  }, Object.values(SITIOS));
  fs.writeFileSync(path.join(SALIDAS, "lugares.json"), JSON.stringify(Object.values(SITIOS)));
  python("web/pruebas_mundo/referencia.py", "lugares");
  const b = fs.readFileSync(path.join(SALIDAS, "lugares.f32")), todo = new Float32Array(b.buffer, b.byteOffset, b.length / 4), aves = JSON.parse(fs.readFileSync(path.join(RAIZ, "web/publico/mundo/especies.json"), "utf8")).n;
  // por debajo de 1e-5 no se compara: ahí la sigmoide de ONNX Runtime va a saltos de 1e-7, también en el servidor
  const piso = Math.max(1e-5, JSON.parse(fs.readFileSync(path.join(RAIZ, "web/publico/mundo/calibracion.json"), "utf8")).sonido.lugar_piso), tabla = [];
  for (const [k, nombre] of nombres.entries()) {
    const suya = pagina.solos[k], otra = todo.subarray(k * aves.length, (k + 1) * aves.length), mejor = f => suya.reduce((m, v, i) => (f(v, otra[i]) > m[0] ? [f(v, otra[i]), i] : m), [0, 0]);
    const [resta, i] = mejor((a, b) => Math.abs(a - b)), [puntaje, j] = mejor((a, b) => Math.abs(Math.log(Math.max(a, piso) / Math.max(b, piso))));
    const viven = otra.filter(v => v >= 0.03).length;
    tabla.push({ nombre, viven, resta, enResta: aves[i], puntaje, enPuntaje: aves[j] });
    ok(suya.length === aves.length && resta < 0.005 && puntaje < 0.05, `${nombre}: igual que el servidor`, `${viven} aves se esperan allí; lo más distinto, ${aves[i]} por ${resta.toFixed(4)}; en el puntaje, ${aves[j]} por ${puntaje.toFixed(3)}`);
  }
  ok(pagina.mayor < 1e-4, "con varios puntos, de cada ave queda el mayor", `juntos o de a uno, a ${pagina.mayor.toExponential(1)}`);
  fs.writeFileSync(path.join(SALIDAS, "tabla_lugar.json"), JSON.stringify(tabla, null, 1));
}

module.exports = async () => {
  const s = await servir(0, {}), b = await lanzar();
  let p = await abrir(b, s, { ancho: 390, contexto: { permissions: ["geolocation"], geolocation: { latitude: 4.65123, longitude: -74.05987 } } });
  const afuera = new Set();
  p.on("request", r => { const u = new URL(r.url()); if (!r.url().startsWith(s.url) && !/^(blob|data):/.test(r.url())) afuera.add(u.host); });
  await canto(p, "alcaravan");
  let t = await respuesta(p);
  ok(/Dime dónde fue/.test(t), "sin lugar, invita a ponerlo");
  const sin = await primera(p);
  await p.evaluate(() => { window.oidos = 0; const f = Worker.prototype.postMessage; Worker.prototype.postMessage = function (m, x) { if (m.que === "tramo") window.oidos++; return f.call(this, m, x); }; });

  await p.click("#respuesta .de-texto");
  ok(await p.evaluate(() => document.activeElement.id) === "ubicacion", "el botón de la respuesta lleva al lugar");
  await p.click("#ubicacion");
  await p.waitForFunction(() => /Tuve en cuenta/.test(document.querySelector("#respuesta").innerText), null, { timeout: 30000 });
  const con = await primera(p);
  ok(sin.p !== con.p && con.g !== null && await p.evaluate(() => window.oidos) === 0, "con mi ubicación cambia la cuenta sin volver a oír", `${(sin.p * 100).toFixed(1)} % a ${(con.p * 100).toFixed(1)} %`);
  ok(/Cerca de Bogotá/.test(await p.locator("#lugarTexto").innerText()), "dice cerca de dónde", (await p.locator("#lugarTexto").innerText()).replace(/\n/g, ", "));
  await comoElServidor(p);
  await p.waitForTimeout(2600);
  await foto(p, "lugar_puesto_390");

  await p.click("#cambiarLugar");
  await p.selectOption("#sitio", { label: "España" });
  await p.waitForFunction(() => /lugar: España/.test(document.querySelector("#respuesta").innerText), null, { timeout: 30000 });
  const es = await primera(p), suma = () => p.evaluate(() => quienCanta.estadoSonido().lugar.reduce((a, v) => a + v, 0)), diciembre = await suma();
  ok(es.i !== con.i || es.p < con.p - 0.05 || es.g < con.g, "un lugar lejano mueve la respuesta", `${(es.p * 100).toFixed(1)} %, esperada allí ${es.g?.toFixed(4)}`);
  await p.click("#cambiarLugar");
  await p.fill("#fecha", "2026-06-15");
  await p.waitForTimeout(700);
  const junio = await suma();
  ok(Math.abs(junio - diciembre) > 1, "cambiar la fecha vuelve a hacer la cuenta", `en España se esperan ${diciembre.toFixed(0)} aves en diciembre y ${junio.toFixed(0)} en junio`);
  // una migratoria que pasa el fin de año en Bogotá y en junio está en Norteamérica
  const [dic, jun] = await p.evaluate(async () => { const { numeroDe } = await import("/mundo/datos.js"), i = numeroDe("Piranga rubra"); return Promise.all([48, 23].map(async s => (await quienCanta.pedir("lugar", { puntos: [[4.71, -74.07, s]], cuantas: 11131 }))[i])); });
  ok(dic > 0.3 && jun < dic * 0.6, "la fecha también cuenta: Piranga rubra en Bogotá", `${dic.toFixed(3)} en diciembre, ${jun.toFixed(3)} en junio`);
  ok(/15 de junio/.test(await p.evaluate(() => { document.querySelector("#listoLugar").click(); return document.querySelector("#lugarTexto").innerText; })), "muestra la fecha escogida");
  await p.click("#cambiarLugar"); await p.click("#nose");
  await p.waitForFunction(() => /Dime dónde fue/.test(document.querySelector("#respuesta").innerText), null, { timeout: 10000 });
  ok(Math.abs((await primera(p)).p - sin.p) < 1e-9, "No sé: vuelve a la respuesta sin lugar");
  ok([...afuera].every(h => /inaturalist-open-data\.s3\.amazonaws\.com$/.test(h)), "solo salen pedidos de fotos de aves", [...afuera].join(", "));
  ok(!s.pedidos.some(x => /4\.65|74\.05|lat|lon/.test(x.ruta)), "las coordenadas no aparecen en ningún pedido");
  const mapas = s.pedidos.filter(x => /mapa/.test(x.ruta) && x.metodo !== "HEAD");
  ok(mapas.length === 1 && !mapas[0].rango, "el mapa se baja entero y una sola vez, sin importar el sitio", mapas.map(x => x.ruta).join(", "));

  // recuerda un lugar de la lista, nunca la ubicación exacta
  await p.click("#cambiarLugar"); await p.selectOption("#sitio", { label: "Leticia y el Amazonas" });
  await p.reload(); await p.waitForFunction(() => window.quienCanta?.listo);
  ok(/Leticia/.test(await p.locator("#lugarTexto").innerText()), "al volver recuerda el lugar de la lista");
  await p.click("#cambiarLugar"); await p.click("#ubicacion"); await p.waitForTimeout(500);
  ok(await p.evaluate(() => JSON.stringify(localStorage)).then(x => !/4\.65|74\.0|Leticia|Cerca/.test(x)), "la ubicación exacta no se guarda");
  await p.context().close();

  // sin permiso, sin señal y bloqueada por el servidor
  p = await abrir(b, s, { ancho: 390, contexto: { permissions: [] } });
  await p.click("#ubicacion"); await p.waitForFunction(() => document.querySelector("#notaLugar").textContent, null, { timeout: 20000 });
  ok(/No tengo permiso|No pude encontrar/.test(await p.locator("#notaLugar").innerText()) && await p.locator("#ubicacion").isEnabled(), "sin permiso de ubicación lo dice y sigue", await p.locator("#notaLugar").innerText());
  await p.evaluate(() => document.querySelector("#lugar").scrollIntoView());
  await foto(p, "lugar_sin_permiso_390", false);
  await p.context().close();
  s.control.permisos = "microphone=(self), camera=(), geolocation=()";      // un servidor que no deja
  p = await abrir(b, s, { ancho: 1280, contexto: { permissions: ["geolocation"], geolocation: { latitude: 4.65, longitude: -74.06 } } });
  await p.click("#ubicacion"); await p.waitForTimeout(400);
  ok(/no me deja ver tu ubicación/.test(await p.locator("#notaLugar").innerText()), "si el servidor bloquea la ubicación, lo dice", await p.locator("#notaLugar").innerText());
  await p.context().close();
  await b.close(); await s.cerrar();
};
