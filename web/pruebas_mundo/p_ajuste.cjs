// 60 cantos y 60 fotos de verdad, de personas que no entrenaron: ¿la página contesta lo mismo que el motor de Python que se midió?
// Pide data/ y los modelos de verdad. Se demora: unos 20 minutos.
const { ok, python, lanzar, abrir, servir, subirFoto, fs, path, SALIDAS, RAIZ } = require("./comun.cjs");

// Corren dentro de la página, con sus propios módulos
async function deCanto([ruta, [la, lo, fecha]]) {
  const [{ leerAudio }, { pedir }, { responder, semana }, { calibracion }] = await Promise.all(["audio", "motor", "cuenta", "datos"].map(m => import(`/mundo/${m}.js`)));
  const c = calibracion.sonido, { x, de } = await leerAudio(await (await fetch(ruta)).blob());
  const { tramos } = await pedir("escuchar", { x, de }), { info } = await pedir("abrir", { cual: "oido" });
  const fuertes = [...tramos].sort((a, b) => b.energia - a.energia).slice(0, c.ventanas).sort((a, b) => a.k - b.k);
  for (const t of fuertes) t.logits = await pedir("tramo", { k: t.k });
  const g = await pedir("lugar", { puntos: [[la, lo, semana(fecha)]], cuantas: 11131 }), l = fuertes.map(t => t.logits), energia = fuertes.map(t => t.energia);
  return { sin: responder(l, info, null, c, { energia }), con: responder(l, info, g, c, { energia }) };
}
async function deFoto([la, lo, fecha]) {
  const [{ ubicar, mirar, delCentro }, { pedir }, { responder, semana }, { calibracion }] = await Promise.all(["ojo", "motor", "cuenta", "datos"].map(m => import(`/mundo/${m}.js`)));
  const { im } = quienCanta.encuadreActual(), { logits, modelo } = await mirar(im, (await ubicar(im)) || delCentro(im));
  const g = await pedir("lugar", { puntos: [[la, lo, semana(fecha)]], cuantas: 11131 });
  return { sin: responder([logits], modelo, null, calibracion.foto), con: responder([logits], modelo, g, calibracion.foto) };
}

module.exports = async () => {
  if (!process.env.MISMA) python("web/pruebas_mundo/referencia.py", "ajuste");              // MISMA=1: la referencia que ya está
  const ref = JSON.parse(fs.readFileSync(path.join(SALIDAS, "ajuste.json"), "utf8")), nombres = JSON.parse(fs.readFileSync(path.join(RAIZ, "web/publico/mundo/especies.json"), "utf8")).n;
  const archivos = Object.fromEntries(ref.sonido.map((x, k) => [`/ajuste/${k}`, x.archivo])), s = await servir(0, { ojo: "pagina", archivos }), b = await lanzar(), sale = {};
  for (const que of ["sonido", "foto"]) {
    if (!ref[que].length) { console.log(`  todavía no hay modelo de ${que}`); continue; }
    const p = await abrir(b, s, {}), filas = [];
    for (const [k, x] of ref[que].entries()) {
      try {
        if (que === "foto") await subirFoto(p, x.archivo);
        filas.push(await p.evaluate(que === "foto" ? deFoto : deCanto, que === "foto" ? x.sitio : [`/ajuste/${k}`, x.sitio]));
      } catch (e) { filas.push(null); console.log(`        ${path.basename(x.archivo)}: ${e.message.split("\n")[0]}`); }
    }
    await p.context().close();
    const n = filas.length, abiertas = filas.filter(Boolean).length;
    ok(abiertas === n, `${que}: la página abre los ${n} archivos`, `${abiertas}`);
    sale[que] = ref[que].map((x, k) => ({ archivo: path.basename(x.archivo), real: nombres[x.real], python: { sin: x.sin.lista[0], con: x.con.lista[0] }, pagina: filas[k] && { sin: filas[k].sin.lista[0], con: filas[k].con.lista[0] } }));
    for (const modo of ["sin", "con"]) {
      const hay = ref[que].map((x, k) => [x, x[modo], filas[k]?.[modo]]).filter(x => x[2]), suma = f => hay.filter(f).length;
      const igual = suma(([, a, b]) => a.lista[0].i === b.lista[0].i), estado = suma(([, a, b]) => a.estado === b.estado), pagina = suma(([x, , b]) => b.lista[0].i === x.real), py = suma(([x, a]) => a.lista[0].i === x.real);
      const lejos = hay.map(([, a, b]) => Math.abs(a.lista[0].p - (b.lista.find(y => y.i === a.lista[0].i)?.p ?? 0))).sort((a, b) => a - b);
      // La página guarda los pesos en 8 bits: donde Python ya dudaba entre dos (a menos de 5 puntos), puede ganar la otra. Fuera de eso no debe cambiar
      const empate = suma(([, a, b]) => a.lista[0].i !== b.lista[0].i && a.lista[0].p - (a.lista.find(y => y.i === b.lista[0].i)?.p ?? 0) < 0.05);
      ok(igual + empate >= 0.98 * hay.length && igual >= 0.9 * hay.length && estado >= 0.93 * hay.length && Math.abs(pagina - py) <= 2, `${que}, ${modo} lugar: la página contesta lo mismo que Python`,
        `misma ave en ${igual} de ${hay.length}${empate ? ` y ${empate} casi empates` : ""}, mismo estado en ${estado}; acierta ${pagina} y Python ${py}; p cambia ${lejos[lejos.length >> 1].toFixed(3)} en la del medio y ${lejos.at(-1).toFixed(2)} en la peor`);
    }
  }
  fs.writeFileSync(path.join(SALIDAS, "tabla_ajuste.json"), JSON.stringify(sale, null, 1));
  await b.close(); await s.cerrar();
};
