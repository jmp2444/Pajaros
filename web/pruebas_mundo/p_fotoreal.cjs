// La red de fotos de verdad: tiempo, si cada motor da lo mismo que Python y dónde recorta en fotos de aves.
// No entra en la corrida completa: hace falta ojo.json en la página o, mientras no esté, `falsos.py real`.
const { ok, OJO, MOTORES, python, lanzar, abrir, contraPython, servir, falso, fs, path, AQUI, RAIZ, SALIDAS, mediana } = require("./comun.cjs");
const FOTOS = path.join(RAIZ, "data", "fotos");

module.exports = async () => {
  if (!OJO) return ok(false, "falta la red: python web/pruebas_mundo/falsos.py real");
  const s = await servir(0, { ojo: OJO.control }), b = await lanzar(), sale = {};
  console.log(`        ${OJO.control === "pagina" ? "el modelo de la página" : "la red de verdad con una cabeza al azar: los nombres no importan"}`);
  for (const motor of MOTORES) {
    const p = await abrir(b, s, { ruta: `?motor=${motor}#foto-panel` });
    const m = await p.evaluate(async motor => { const x = await quienCanta.pedir("abrir", { cual: "ojo", motor }); return { motor: x.ligero && x.motor === "wasm" ? "ligero" : x.motor, lejos: x.lejos, crear: x.tiempos.crear }; }, motor);
    ok(m.motor === motor, `la red abre con ${motor}`, `${(m.crear / 1000).toFixed(1)} s${m.lejos === null ? "" : `, control a ${m.lejos.toFixed(3)} logits`}`);
    const v = await p.evaluate(async ([ruta, motor]) => {
      const [{ delCentro, entrada }, { pedir }] = await Promise.all(["ojo", "motor"].map(m => import(`/mundo/${m}.js`))), im = new Image(), v = [];
      im.src = URL.createObjectURL(await (await fetch(ruta)).blob()); await im.decode();
      const c = document.createElement("canvas"); c.width = im.naturalWidth; c.height = im.naturalHeight; c.getContext("2d").drawImage(im, 0, 0);
      const { info } = await pedir("abrir", { cual: "ojo" }), x = entrada(c, delCentro(c), info);
      let r;
      for (let k = 0; k < 3; k++) { const t = performance.now(); r = await pedir("foto", { x, lado: info.lado }); v.push(performance.now() - t); }
      for (const [n, y] of Object.entries({ x, ...r })) await fetch(`/salidas/ojo_${motor}_${n}.f32`, { method: "PUT", body: y });
      return v;
    }, ["/falsos/ave_real.jpg", motor]);
    sale[motor] = { crear: m.crear, vista: mediana(v) };
    const [l, g] = python("-c", `
import sys, numpy as np
from pathlib import Path
sys.path.insert(0, "web/pruebas_mundo")
from referencia import SALIDAS, abrir
lee = lambda n: np.fromfile(SALIDAS / f"ojo_${motor}_{n}.f32", "<f4")
s, d = abrir("ojo", Path(r"${OJO.carpeta}"))
l, m = s.run(["logits", "mapa"], {d["entrada"]: lee("x").reshape(1, 3, d["lado"], d["lado"])})
print(np.abs(l.ravel() - lee("logits")).max(), np.abs(m.ravel() - lee("mapa")).max())`).trim().split(" ").map(Number);
    ok(l < (motor === "webgpu" ? 0.5 : 0.05) && g < 0.05, `${motor} = Python`, `logits a ${l.toFixed(4)}, mapa a ${g.toFixed(4)}. Cada vista ${(sale[motor].vista / 1000).toFixed(2)} s`);
    await p.context().close();
  }

  // Dónde recorta en fotos de verdad. Que coincida con Python se mide; que el recorte sea bueno hay que mirarlo en capturas/
  const p = await abrir(b, s, { ancho: 390, ruta: "#foto-panel" }), carpetas = fs.readdirSync(FOTOS).filter(d => fs.statSync(path.join(FOTOS, d)).isDirectory());
  const rutas = carpetas.filter((_, k) => k % Math.ceil(carpetas.length / 8) === 0).map(d => path.join(FOTOS, d, fs.readdirSync(path.join(FOTOS, d)).filter(x => /\.jpe?g$/i.test(x))[3]));
  for (const [k, r] of (await contraPython(p, OJO.carpeta, rutas)).entries()) {
    // la página lleva los pesos en 8 bits y convierte los colores de algunas fotos: p se mueve unas centésimas, y justo en un corte eso cambia la palabra
    const { pagina: a, python: s } = r, misma = a.lista[0].i === s.lista[0].i, mismo = a.estado === s.estado;
    ok(r.cuadro < 0.08 && (mismo || misma && r.p < 0.05), `${path.basename(path.dirname(rutas[k]))}: recorta donde Python`, `${a.caja ? `cuadro de ${Math.round(a.caja[2] / a.m * 100)} % del lado, a ${(r.cuadro * 100).toFixed(1)} %` : "sin recorte"}. ${a.estado}${mismo ? "" : ` y en Python ${s.estado}`}, ${misma ? "misma" : "OTRA"} primera, p a ${r.p.toFixed(3)}`);
    await p.setInputFiles("#foto", rutas[k]);
    await p.waitForTimeout(1500 + 3 * Math.max(...Object.values(sale).map(x => x.vista)));
    await p.locator("#cuadro").screenshot({ path: path.join(AQUI, "capturas", `recorte_${k + 1}.png`) });
    fs.copyFileSync(rutas[k], path.join(AQUI, "capturas", `recorte_${k + 1}_antes.jpg`));
  }
  fs.writeFileSync(path.join(SALIDAS, "fotoreal_tiempos.json"), JSON.stringify(sale, null, 1));
  await b.close(); await s.cerrar();
};
