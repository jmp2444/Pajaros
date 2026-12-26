// Muchas fotos traen guardado dónde y cuándo se tomaron (EXIF). Que lo lea bien, que lo diga, que solo valga para esa foto y que la
// persona lo pueda cambiar.
const { ok, lanzar, abrir, foto, FINAL, subirFoto, servir, falso, fs, path, RAIZ, EJEMPLO } = require("./comun.cjs");
const { pathToFileURL } = require("node:url");
const SIDNEY = [-33.8688, 151.2093], DIA = "2019-11-30";

async function elLector() {
  const { leerExif } = await import(pathToFileURL(path.join(RAIZ, "web/publico/mundo/exif.js")));
  const lee = b => leerExif(new Blob([b])), nada = r => r.punto === null && r.fecha === "", b = fs.readFileSync(falso("sidney.jpg"));
  const r = await lee(b), f = await lee(fs.readFileSync(falso("con_fecha.jpg")));
  ok(r.fecha === DIA && r.punto.every((v, k) => Math.abs(v - SIDNEY[k]) < 1e-5), "lee el lugar y la fecha, al sur y al oriente", `${r.punto} el ${r.fecha}`);
  ok(f.fecha === DIA && f.punto === null, "si solo trae la fecha, lee la fecha");
  const otras = ["llena.png", "rota.jpg", "girada.jpg"].map(n => fs.readFileSync(falso(n)));
  ok((await Promise.all([...otras, b.subarray(0, 90), b.subarray(0, 2), Buffer.alloc(0)].map(lee))).every(nada), "sin EXIF, cortada o vacía: no dice nada");
  // la letra del sur en blanco: Sídney al norte sería Japón. Sin ella no hay lugar, pero la fecha sí vale
  const sinLetra = Buffer.from(b), sur = ["010002000200000053", "000100020000000253"].map(h => b.indexOf(Buffer.from(h, "hex"))).find(k => k > 0);
  sinLetra[sur + 8] = 0;
  const l = await lee(sinLetra);
  ok(l.punto === null && l.fecha === DIA, "si no dice en qué hemisferio, no inventa el lugar", JSON.stringify(l));
  const febrero = Buffer.from(b); febrero.write("2019:02:30", b.indexOf("2019:11:30"));
  const m = await lee(febrero);
  ok(m.fecha === "" && m.punto, "una fecha que no existe no vale", JSON.stringify(m));
  // el mismo archivo con cada pedazo del encabezado dañado: puede no leer, pero nunca se cae ni inventa un sitio que no existe
  let raras = 0;
  for (let k = 2; k < 420; k++) for (const v of [0, 255]) {
    const c = Buffer.from(b); c.fill(v, k, k + 4);
    const x = await lee(c).catch(() => null);
    if (!x || x.punto && !(Math.abs(x.punto[0]) <= 90 && Math.abs(x.punto[1]) <= 180) || x.fecha && !/^(199\d|20\d\d)-\d\d-\d\d$/.test(x.fecha)) raras++;
  }
  ok(raras === 0, "con el encabezado dañado no se cae", "836 maneras");
}

module.exports = async () => {
  await elLector();
  const s = await servir(0, { ojo: true }), b = await lanzar(), p = await abrir(b, s, { ancho: 390 });
  const tarjeta = async () => (await p.locator("#lugar").innerText()).replace(/\n+/g, " | "), nota = () => p.locator("#respuestaFoto").innerText();
  const usa = () => p.evaluate(async () => { const l = await import("/mundo/lugar.js"); return { foto: [l.puntosLugar(true)[0], l.fechaLugar(true)], canto: [l.puntosLugar()[0], l.fechaLugar()] }; });
  const dice = t => p.waitForFunction(t => new RegExp(t).test(document.querySelector("#respuestaFoto" + ".llena")?.innerText), t, { timeout: 60000 }).then(() => true, () => false);
  await p.selectOption("#sitio", { label: "Boyacá" });
  const hoy = (await usa()).canto[1];

  await p.click("#t-foto");
  ok(/Boyacá \| Hoy/.test(await tarjeta()), "antes de la foto, el lugar es el de la página", await tarjeta());
  await subirFoto(p, falso("sidney.jpg"));
  ok(/Donde se tomó la foto \| 30 de noviembre de 2019\. La foto lo trae guardado/.test(await tarjeta()), "la tarjeta dice que el lugar es el de la foto", await tarjeta());
  await p.click("#reconocerFoto");
  ok(await dice("Tuve en cuenta dónde y cuándo se tomó"), "la respuesta también");
  let u = await usa();
  ok(Math.abs(u.foto[0][0] - SIDNEY[0]) < 1e-5 && u.foto[1] === DIA && u.canto[0][0] === 5.53 && u.canto[1] === hoy, "la foto usa lo suyo y el canto no cambia", JSON.stringify(u));
  await p.waitForTimeout(2600);
  await foto(p, "foto_con_su_lugar_390");

  await p.click("#t-sonido");
  ok(/Boyacá \| Hoy/.test(await tarjeta()), "en Sonido sigue el lugar de la persona", await tarjeta());
  await p.click("#t-foto");
  ok(/Donde se tomó la foto/.test(await tarjeta()), "y al volver, el de la foto");
  await p.click("#cambiarLugar");
  ok(await p.inputValue("#fecha") === DIA, "al cambiarlo se ve la fecha de la foto");
  await p.selectOption("#sitio", { label: "España" });
  ok(await dice("Tuve en cuenta el lugar: España"), "si la persona escoge otro, vale el suyo");
  u = await usa();
  ok(u.foto[1] === DIA && u.canto[1] === hoy, "y la fecha de la foto se queda", JSON.stringify(u));
  await p.click("#cambiarLugar"); await p.fill("#fecha", "2021-06-15"); await p.waitForTimeout(400);
  ok((await usa()).foto[1] === "2021-06-15", "si cambia la fecha, también vale la suya");

  await subirFoto(p, falso("sidney.jpg"));
  await subirFoto(p, falso("con_fecha.jpg"));
  ok(/España \| 30 de noviembre de 2019/.test(await tarjeta()), "una foto solo con la fecha: el lugar de la persona y su fecha", await tarjeta());
  await subirFoto(p, falso("llena.png"));
  ok(/España \| 15 de junio de 2021/.test(await tarjeta()), "con otra que no trae nada se olvida lo de la anterior", await tarjeta());
  ok(!s.pedidos.some(x => /33\.8|151\.2/.test(x.ruta)), "las coordenadas no aparecen en ningún pedido");
  ok(!p.errores.length, "sin errores de la página", p.errores.join(" | "));
  await p.context().close();

  // la ubicación del equipo puede tardar, y mientras tanto la persona sigue
  const g = await abrir(b, s, { ancho: 390 });
  await g.evaluate(() => { navigator.geolocation.getCurrentPosition = si => { window.llega = () => si({ coords: { latitude: 4.65, longitude: -74.08 } }); }; });
  const de = () => g.evaluate(async () => { const l = await import("/mundo/lugar.js"); return [l.puntosLugar(true)[0]?.[0], l.puntosLugar()[0]?.[0]].map(v => v && Math.round(v)); });
  await g.click("#ubicacion"); await g.click("#t-foto"); await subirFoto(g, falso("sidney.jpg"));
  await g.evaluate(() => llega());
  ok(`${await de()}` === "-34,5", "la ubicación que llega tarde no le quita el lugar a la foto que abrió después", `foto y canto en ${await de()}`);
  await g.click("#cambiarLugar"); await g.click("#ubicacion"); await g.click("#t-sonido");
  await g.evaluate(() => llega());
  ok(`${await de()}` === "5,5", "y si la pidió para la foto, la foto la toma aunque ya esté en Sonido", `foto y canto en ${await de()}`);
  ok(!g.errores.length, "sin errores de la página", g.errores.join(" | "));
  await g.context().close();

  // al motor completo, que es de este computador, sí le llega el sitio de la foto
  s.control.completo = structuredClone(EJEMPLO); s.recibidos.length = 0;
  const q = await abrir(b, s, { ruta: `${process.env.RUTA || ""}#foto-panel` });
  await q.waitForSelector("#completo:not([hidden])", { timeout: 5000 });
  await subirFoto(q, falso("sidney.jpg"));
  ok(/Donde se tomó la foto/.test(await q.locator("#lugar").innerText()), "sin haber puesto un lugar, también lo toma de la foto");
  await q.click("#reconocerFoto");
  await q.waitForSelector("#respuestaFoto" + FINAL, { timeout: 20000 });
  const r = s.recibidos.at(-1);
  ok(Math.abs(r.lat - SIDNEY[0]) < 1e-5 && Math.abs(r.lon - SIDNEY[1]) < 1e-5 && r.fecha === DIA, "el motor completo recibe el lugar y la fecha de la foto", `${r.lat}, ${r.lon}, ${r.fecha}`);
  await b.close(); await s.cerrar();
};
