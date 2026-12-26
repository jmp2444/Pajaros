// La cuenta y el manejo del audio, sin navegador. La cuenta se compara con mundo/decidir.py en casos al azar.
const { ok, python, falso, fs, path, RAIZ, SALIDAS } = require("./comun.cjs");
const { pathToFileURL } = require("node:url");
const traer = n => import(pathToFileURL(path.join(RAIZ, "web", "publico", "mundo", n)));
const cerca = (a, b, t = 1e-9) => Math.abs(a - b) < t;

// Azar que siempre sale igual
function dado(s) { return () => { s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
const S = 60, E = 25, OTRAS = 9;                 // especies en la lista, las que conoce el modelo y lo que no es ave
function casos(cuantos) {
  const r = dado(2026), entre = (a, b) => a + (b - a) * r(), normal = () => Math.sqrt(-2 * Math.log(1 - r())) * Math.cos(2 * Math.PI * r());
  const corte = () => { const a = entre(0.2, 0.9); return { temperatura: entre(0.4, 2.5), umbral_ave: a, umbral_quiza: a * entre(0.3, 0.9) }; };
  return Array.from({ length: cuantos }, (_, n) => {
    const foto = n % 3 === 2, peso = foto ? r() : undefined, especies = [...Array(S).keys()].map(i => [r(), i]).sort((a, b) => a[0] - b[0]).slice(0, E).map(x => x[1]);
    const tramos = Array.from({ length: 1 + Math.floor(r() * (foto ? 2 : 12)) }, () => {     // en la foto: el centro y a veces el recorte
      const alto = entre(1, 7), baja = entre(-3, 6);
      return Array.from({ length: E + (foto ? 1 : OTRAS) }, (_, k) => Math.fround(normal() * alto - (k < E ? 0 : baja)));
    });
    return { tramos, peso, energia: foto ? undefined : tramos.map(() => (r() < 0.05 ? 0 : 10 ** entre(-4, 7))), especies, otras: foto ? [] : Array.from({ length: OTRAS }, (_, k) => `cosa ${k}`),
      comun: foto ? especies.map(() => entre(-4, 6)) : undefined, lugar: r() < 0.35 ? null : Array.from({ length: S }, () => (r() < 0.15 ? null : r() < 0.12 ? 0 : Math.fround(r() ** 6))),
      c: { filo: r() < 0.3 ? undefined : entre(0.2, 5), volumen: [undefined, 0, 0.35, entre(0, 1.5)][Math.floor(r() * 4)], lugar_peso: entre(0.3, 1.5), lugar_piso: 10 ** entre(-5, -2), lugar_desconocida: entre(0.001, 0.1), ave_base: entre(-1, 3),
        ave_pesos: foto ? { ave: entre(0.3, 2), claro: entre(0, 0.6) } : { mejor: entre(0.1, 1), otra: -entre(0.1, 1), claro: entre(0, 0.6) },
        comun_peso: foto && r() < 0.8 ? entre(0, 0.5) : undefined, umbral_no_ave: entre(0.05, 0.6), sin_lugar: corte(), con_lugar: corte() } };
  });
}

// Mapas de 18 x 18 con una a cuatro aves de distinto tamaño, más algo de ruido
function manchas(cuantos) {
  const r = dado(77), G = 18;
  return Array.from({ length: cuantos }, () => {
    const mapa = Array.from({ length: G * G }, () => 0.25 * r());
    for (let n = Math.floor(r() * 5); n > 0; n--) {
      const [x, y, a, b, alto] = [r() * G, r() * G, 0.5 + r() * 5, 0.5 + r() * 5, 0.2 + 0.8 * r()];
      for (let i = 0; i < G * G; i++) if (((i % G - x) / a) ** 2 + ((Math.floor(i / G) - y) / b) ** 2 < 1) mapa[i] = Math.max(mapa[i], alto * (0.7 + 0.3 * r()));
    }
    return { mapa: mapa.map(Math.fround), ancho: 200 + Math.floor(r() * 3000), alto: 200 + Math.floor(r() * 3000) };
  });
}

// Fotos inventadas con una fórmula que da lo mismo en los dos lados: el tamaño y el recorte que se achica
function recortes(cuantos) {
  const r = dado(31), fijos = [[252, 252, 0, 0, 252], [500, 375, 62.5, 0, 375], [4096, 3072, 512, 0, 3072], [3800, 3800, 0, 0, 3800], [60, 41, 9.5, 0, 41], [1512, 1600, 0, 44, 1512], [700, 701, 0, 0.5, 700],
    [3024, 4032, 0, 504, 3024], [4032, 3024, 801.3, 222.7, 1900.4], [2000, 1500, 0.4, 3.2, 1490.6], [1200, 3900, 7.1, 2100.9, 1100.3]];
  return [...fijos, ...Array.from({ length: cuantos }, () => { const w = Math.round(40 * 100 ** r()), h = Math.round(40 * 60 ** r()), l = Math.min(w, h) * (0.06 + 0.94 * r()); return [w, h, (w - l) * r(), (h - l) * r(), l]; })];
}

module.exports = async () => {
  const C = await traer("cuenta.js"), A = await traer("audio.js");

  // achicar una foto: los mismos bytes que Pillow
  const cortes_ = recortes(33), achicadas = cortes_.map(([width, height, x, y, ancho]) => C.achicar({ width, height }, { x, y, ancho }, 252, (x0, y0, w, h) => {
    const d = new Uint8ClampedArray(w * h * 4);
    for (let j = 0, o = 0; j < h; j++) for (let i = 0; i < w; i++, o += 4) { const u = x0 + i, v = y0 + j; d[o] = (u * u * 3 + v * 7 + (u * v >> 4)) & 255; d[o + 1] = (u * 5 + v * v) & 255; d[o + 2] = (u >> 3) * 11 + (v >> 2) & 255; d[o + 3] = 255; }
    return d;
  }));
  fs.writeFileSync(path.join(SALIDAS, "achicar.rgb"), Buffer.concat(achicadas.map(d => Buffer.from(d.buffer)))); fs.writeFileSync(path.join(SALIDAS, "achicar.json"), JSON.stringify(cortes_));
  const [masLejos, otros, bytes] = python("-c", `
import json, sys, numpy as np
from PIL import Image
sys.path.insert(0, "mundo")
from ojo import encuadrar
casos, suyo = json.load(open(r"${path.join(SALIDAS, "achicar.json")}")), np.fromfile(r"${path.join(SALIDAS, "achicar.rgb")}", np.uint8).reshape(-1, 252, 252, 3).astype(int)
peor = distintos = 0
for (w, h, x, y, l), s in zip(casos, suyo):
    u, v = np.meshgrid(np.arange(w), np.arange(h))
    f = np.stack([u * u * 3 + v * 7 + (u * v >> 4), u * 5 + v * v, (u >> 3) * 11 + (v >> 2)], 2) & 255
    d = np.abs(encuadrar(Image.fromarray(f.astype(np.uint8)), (x, y, l)).astype(int) - s)
    peor, distintos = max(peor, d.max()), distintos + (d > 0).sum()
print(peor, distintos, suyo.size)`).trim().split(" ").map(Number);
  ok(masLejos <= 1 && otros < bytes * 1e-4, `achicar una foto da los mismos bytes que Pillow, en ${cortes_.length} recortes de 40 a 4.096 píxeles`, `${otros} distintos de ${(bytes / 1e6).toFixed(1)} millones, y por ${masLejos} de 255`);

  // a mano
  const cortes = { temperatura: 1, umbral_ave: 0.6, umbral_quiza: 0.3 };
  const c = { lugar_peso: 0.5, lugar_piso: 0.01, lugar_desconocida: 0.2, ave_base: 0, ave_pesos: { mejor: 0.5, otra: -0.5, claro: 0 }, umbral_no_ave: 0.1, sin_lugar: cortes, con_lugar: { ...cortes, temperatura: 2 } };
  const j = C.juntar([[0, 5], [Math.log(3), 5]], 2);
  ok(cerca(j[0], Math.log(2)) && cerca(j[1], 5), "juntar tramos: logaritmo del promedio de exp");
  const fuerte = (volumen, e) => C.juntar([[0], [Math.log(3)]], 1, { volumen }, e)[0];
  ok(cerca(fuerte(1, [1, 4]), Math.log((0.25 + 3) / 1.25)) && cerca(fuerte(0.5, [1, 4]), Math.log((0.5 + 3) / 1.5)) && cerca(fuerte(0, [1, 4]), Math.log(2)) && cerca(fuerte(undefined, [1, 4]), Math.log(2)) && cerca(fuerte(1, [0, 0]), Math.log(2)),
    "el tramo que suena más fuerte pesa más. Con volumen 0, o sin él, todos igual");
  const p6 = C.repartir(C.juntar([[9, 0], ...Array(5).fill([0, 3])], 2), [0, 1], null, c);
  ok(p6[0] > 0.98, "manda el mejor momento: un tramo claro le gana a cinco flojos", p6[0].toFixed(3));
  const especies = [4, 0, 2], lugar = Float32Array.from([0.9, 0, NaN, 0, 0.001]);
  const z = [(2 + 0.5 * Math.log(0.01)) / 2, (1 + 0.5 * Math.log(Math.fround(0.9))) / 2, 0.5 * Math.log(0.2) / 2], suma = z.reduce((t, v) => t + Math.exp(v), 0);
  const p = C.repartir(Float64Array.from([2, 1, 0]), especies, lugar, c);
  ok(p.every((v, k) => cerca(v, Math.exp(z[k]) / suma, 1e-7)), "piso, especie desconocida, peso y temperatura entran como dice la fórmula", [...p].map(v => v.toFixed(3)).join(" "));
  const canto = { especies, otras: ["Canis familiaris", "Engine"] }, r = (l, cc = c) => C.responder([l], canto, null, cc);
  ok(r([5, 0, 0, -9, -9]).estado === "ave" && r([5, 0, 0, -9, -9]).lista[0].i === 4, "estado ave y número de la lista maestra");
  ok(r([1, 0.5, 0, -9, -9]).estado === "quiza", "estado quizá");
  ok(r([0, 0, 0, -9, -9], { ...c, sin_lugar: { ...cortes, umbral_quiza: 0.4 } }).estado === "no_la_conozco", "estado no la conozco");
  ok(r([1, 0, 0, 0, 6]).estado === "no_es_ave" && r([1, 0, 0, 0, 6]).otra === "Engine", "no es un ave, y dice cuál");
  ok(r([1, 0, 0, 0, 5]).estado !== "no_es_ave", "si la duda es poca, sigue siendo ave");
  const cf = { ...c, ave_pesos: { ave: 1, claro: 0.2 } }, f = C.responder([[1, 0, 0, -9]], { especies }, null, cf);
  ok(f.estado === "no_es_ave" && f.otra === undefined && f.lista.length === 3 && C.responder([[9, 0, 0, 4]], { especies }, null, cf).estado === "ave", "foto: la última salida dice si hay un ave");
  const comun = [-2, 3, 0], sinLugar = { ...c, comun_peso: 0.5 }, q = (l, cc) => [...C.repartir(Float64Array.from([2, 1, 0]), especies, l, cc, comun)];
  ok(q(null, sinLugar)[1] > q(null, sinLugar)[0] && q(null, c).every((v, k) => cerca(v, C.repartir(Float64Array.from([2, 1, 0]), especies, null, c)[k])) && q(lugar, sinLugar).every((v, k) => cerca(v, p[k])),
    "sin lugar cuenta un poco qué tan común es el ave; con lugar, o si el modelo no lo trae, no");
  ok([...C.mezclar([3, 0, -3], [0, 3, 3], 2 / 3)].every((x, k) => cerca(x, [1, 2, 1][k])), "foto: el recorte pesa el doble que el centro");
  ok(C.momento({ ini: 5, fin: 10, logits: [1, 0.5, 0, -9, -9] }, canto, null, c).duda === true && C.momento({ ini: 0, fin: 5, logits: [1, 0, 0, 0, 6] }, canto, null, c) === null, "línea de tiempo: un tramo con duda y otro sin ave");
  ok([[0.97, "ave", "Casi seguro"], [0.85, "ave", "Muy probable"], [0.5, "ave", "Probable"], [0.97, "quiza", "Quizá"]].every(([p, e, t]) => C.enPalabras(p, e) === t), "las palabras no contradicen el estado");

  // al azar, contra decidir.py
  const v = casos(400), mapas = manchas(300);
  fs.writeFileSync(path.join(SALIDAS, "cuenta.json"), JSON.stringify(v));
  fs.writeFileSync(path.join(SALIDAS, "cajas.json"), JSON.stringify(mapas));
  const suerte = dado(48), ruido = Float32Array.from({ length: 2 * A.LEE }, () => suerte() * 1.6 - 0.8);
  fs.writeFileSync(path.join(SALIDAS, "ruido48.f32"), Buffer.from(ruido.buffer));
  // ruido con pedazos casi mudos al lado de otros fuertes: 23, 12 y 3 segundos
  const fuerzas = [23, 12, 3].map((s, k) => {
    const x = Float32Array.from({ length: s * A.SR }, (_, i) => (suerte() - 0.5) * [1, 1e-3, 0.2, 1e-4, 0.05][Math.floor(i / A.SR / 2.7) % 5] + 0.3 * Math.sin(i / 40));
    fs.writeFileSync(path.join(SALIDAS, `fuerza${k}.f32`), Buffer.from(x.buffer));
    return x;
  });
  python("web/pruebas_mundo/referencia.py", "cuenta");
  const ref = JSON.parse(fs.readFileSync(path.join(SALIDAS, "cuenta_ref.json"), "utf8")), cuentas = {};
  let peor = 0, distintos = 0;
  v.forEach((x, k) => {
    const vistas = x.peso !== undefined && x.tramos.length === 2 ? [C.mezclar(...x.tramos, x.peso)] : x.tramos;
    const g = x.lugar && Float64Array.from(x.lugar, y => y ?? NaN), m = C.responder(vistas, x, g, x.c, { cuantas: E, energia: x.energia }), R = ref[k];
    if (m.estado !== R.estado || m.otra !== R.otra || m.lista.some((y, j) => y.i !== R.lista[j].i)) distintos++;
    peor = Math.max(peor, Math.abs(C.hayAve(vistas, C.juntar(vistas, E, x.c, x.energia), x.otras, x.c).ave - R.ave), ...m.lista.map((y, j) => Math.abs(y.p - R.lista[j].p)));
    cuentas[m.estado] = (cuentas[m.estado] || 0) + 1;
  });
  ok(!distintos && peor < 1e-9, "400 casos al azar dan lo mismo que mundo/decidir.py: estado, orden, p y qué tan ave", `${distintos} distintos, diferencia máxima ${peor.toExponential(1)}`);
  ok(Object.keys(cuentas).length === 4 && Object.values(cuentas).every(n => n >= 20), "y los casos cubren los cuatro estados", JSON.stringify(cuentas));
  const cajas = JSON.parse(fs.readFileSync(path.join(SALIDAS, "cajas_ref.json"), "utf8")), mias = mapas.map(x => C.cajaDelAve(Float32Array.from(x.mapa), x.ancho, x.alto));
  const lejos = mias.map((m, k) => (!m || !cajas[k] ? (!m && !cajas[k] ? 0 : 9e9) : Math.max(Math.abs(m.x - cajas[k][0]), Math.abs(m.y - cajas[k][1]), Math.abs(m.ancho - cajas[k][2]))));
  ok(Math.max(...lejos) < 0.01, "300 fotos inventadas: acerca el cuadro al ave donde lo hace mundo/ojo.py", `${mias.filter(Boolean).length} con recorte, ${mias.filter(x => !x).length} sin él, a menos de ${Math.max(...lejos).toExponential(1)} px`);

  ok([["2026-01-01", 1], ["2026-01-07", 1], ["2026-01-08", 2], ["2026-01-22", 4], ["2026-01-31", 4], ["2026-02-01", 5], ["2026-12-24", 48], ["2026-12-31", 48]].every(([f, n]) => C.semana(f) === n), "semana de 1 a 48");
  const d = C.detectadas([{ ini: 0, i: 7, p: 0.5 }, { ini: 5, i: 7, p: 0.9 }, { ini: 10, i: 3, p: 0.95 }]);
  ok(d[0].i === 3 && d[1].veces === 2 && d[1].mejor.ini === 5, "aves detectadas: veces y mejor momento");

  // los pesos por fuera, para gastar menos memoria al abrir
  const { sinPesos } = await traer("onnx.js"), MUNDO = path.join(RAIZ, "web/publico/mundo"), chicos = {};
  let entero;
  for (const cual of ["lugar", "oido"]) {
    const d = JSON.parse(fs.readFileSync(path.join(MUNDO, `${cual}.json`), "utf8"));
    entero = new Uint8Array(Buffer.concat(d.partes.map(x => fs.readFileSync(path.join(MUNDO, x)))).subarray(0, d.red));
    const red = await sinPesos(entero, cual);
    fs.writeFileSync(path.join(SALIDAS, `${cual}_red.onnx`), red);
    chicos[cual] = `${(entero.length / 1e6).toFixed(1)} MB en ${(red.length / 1e6).toFixed(1)}`;
  }
  const armados = JSON.parse(python("web/pruebas_mundo/referencia.py", "pesos"));
  ok(["lugar", "oido"].every(x => armados[x].igual && armados[x].afuera > 10), "el modelo sin pesos es el mismo modelo", Object.entries(chicos).map(([k, x]) => `${k}: ${x}, con ${armados[k].afuera} pesos afuera`).join("; "));
  const falla = b => sinPesos(b, "x").then(() => false, () => true), medio = entero.slice(0, 5e6);
  ok(await falla(medio) && await falla(new Uint8Array(1e6)) && await falla(new Uint8Array(1e6).fill(7)) && await falla(new TextEncoder().encode("<!doctype html><title>404</title>")), "un modelo cortado o dañado se nota al abrirlo");

  // de 48 a 32 kHz: ruido con todas las frecuencias, contra ffmpeg. Los bordes no cuentan: ffmpeg los rellena distinto
  const b32 = fs.readFileSync(path.join(SALIDAS, "ruido32.f32")), suyo = new Float32Array(b32.buffer, b32.byteOffset, b32.length / 4), mio = A.bajar(ruido);
  const resta = Math.max(...mio.subarray(100, mio.length - 100).map((v, k) => Math.abs(v - suyo[k + 100])));
  ok(mio.length === 2 * A.SR && resta < 1e-3, "pasa el audio de 48 a 32 kHz igual que ffmpeg", `diferencia máxima ${resta.toExponential(1)}`);
  const rutas = { "canto1.mp3": 44100, "canto2.mp3": 48000, "largo.mp3": 32000, "esc_dog.wav": 44100, "microfono.wav": 48000, "silencio.wav": 32000, "canto3.m4a": 0, "no_es_audio.mp3": 0 };
  const leidas = Object.keys(rutas).map(n => { const b = fs.readFileSync(/^canto\d.mp3/.test(n) ? path.join(RAIZ, "web/publico/cantos", n) : falso(n)); return A.frecuencia(b.buffer.slice(b.byteOffset, b.byteOffset + b.length)); });
  ok(leidas.join() === Object.values(rutas).join() && A.frecuencia(new ArrayBuffer(3)) === 0, "lee a qué frecuencia viene un WAV o un MP3", Object.keys(rutas).map((n, k) => `${n} ${leidas[k]}`).join(", "));
  const SR = A.SR;
  ok([[SR, "0"], [5 * SR, "0"], [6.9 * SR, "0"], [7 * SR, `0,${2 * SR}`], [12 * SR, `0,${5 * SR},${7 * SR}`], [300 * SR, "60"]].every(([n, x]) => { const v = A.cortar(n); return n === 300 * SR ? v.length === 60 : v.join() === x; }), "tramos de 5 s y el resto pegado al final");
  const cortes5 = JSON.parse(fs.readFileSync(path.join(SALIDAS, "cortes_ref.json"), "utf8")), raros = cortes5.filter(x => A.cortar(x.largo).join() !== x.inicios.join());
  ok(!raros.length, `${cortes5.length} largos al azar: los mismos tramos de mundo/comun.py`);
  const t = A.tramo(Float32Array.from({ length: 3 * SR }, (_, i) => 0.1 * Math.sin(i / 5)), 0);
  ok(t.length === 5 * SR && cerca(Math.max(...t.subarray(0, SR)), 0.9, 1e-3) && t[4 * SR] === 0, "tramo corto: ceros al final y pico en 0,9");
  // un tono de 3 kHz en el segundo tramo y uno grave, más fuerte, en el primero: el de más canto es el segundo
  const y = Float32Array.from({ length: 10 * SR }, (_, i) => (i < 5 * SR ? 0.9 * Math.sin(2 * Math.PI * 300 * i / SR) : 0.2 * Math.sin(2 * Math.PI * 3000 * i / SR)));
  const energia = A.energia(y, A.cortar(y.length)), { espectro, filas, columnas } = A.analizar(y);
  ok(energia[1] > energia[0] * 100, "la energía cuenta solo entre 1 y 10 kHz");
  const suyas = JSON.parse(fs.readFileSync(path.join(SALIDAS, "fuerza_ref.json"), "utf8")), mias2 = fuerzas.map(x => A.energia(x, A.cortar(x.length)));
  const corre = Math.max(...mias2.flatMap((v, k) => v.map((e, t) => Math.abs(e / suyas[k][t] - 1))));
  ok(mias2.map(v => v.length).join() === suyas.map(v => v.length).join() && corre < 1e-9, "y es la de mundo/comun.py, aun en un tramo casi mudo al lado de uno fuerte", `${mias2.flat().length} tramos, a ${corre.toExponential(1)}`);
  const col = columnas * 3 >> 2, max = Array.from({ length: filas }, (_, f) => espectro[f * columnas + col]).reduce((m, v, f, a) => (v > a[m] ? f : m), 0);
  const mel = f => 2595 * Math.log10(1 + f / 700), espera = (mel(3000) - mel(150)) / (mel(15000) - mel(150)) * filas;
  ok(Math.abs(max - espera) < 2, "el dibujo pone 3 kHz en su sitio", `fila ${max}, esperada ${espera.toFixed(1)}`);
};
