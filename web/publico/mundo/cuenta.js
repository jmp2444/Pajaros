// La cuenta, igual en todas partes: de los logits del modelo a una respuesta. Es la misma de mundo/decidir.py.
//   1. se juntan las partes
//      canto, los tramos:     s = ln(promedio de exp(filo * logit)) / filo    manda el mejor momento, y más con más filo
//                             en ese promedio cada tramo pesa energía ^ volumen: el que suena más fuerte suele ser el ave que quisieron grabar
//      foto, las dos vistas:  s = (1 - peso) * centro + peso * recorte        el recorte es donde está el ave
//   2. entra el lugar:        puntaje = s + lugar_peso * ln(max(lugar, lugar_piso))
//      foto sin lugar:        puntaje = s + comun_peso * comun            qué tan común es cada ave en el mundo
//   3. la seguridad:          p = softmax(puntaje / temperatura) entre las aves
//   4. antes de contestar:    ¿hay un ave? Una suma de señales y una curva logística
// Los números salen de calibracion.json, bloques "sonido" y "foto". Este archivo no toca la página.

// La temperatura y los umbrales se calibran aparte con lugar y sin lugar.
export const cortes = (c, hayLugar) => c[hayLugar ? "con_lugar" : "sin_lugar"];

// Dónde está el mayor valor, desde la posición `de`.
function mayor(v, de = 0) {
  let k = de;
  for (let j = de + 1; j < v.length; j++) if (v[j] > v[k]) k = j;
  return k;
}
// ln(suma de exp(v / t)), sin que se desborde
function lnSuma(v, t = 1) {
  const m = v[mayor(v)] / t;
  let suma = 0;
  for (let k = 0; k < v.length; k++) suma += Math.exp(v[k] / t - m);
  return m + Math.log(suma);
}

// Varios tramos en uno. n: cuántas salidas son aves, que siempre van primero. filo y volumen vienen en calibracion.json. Si faltan,
// 1 y 0: todos pesan igual. energia: qué tan fuerte suena cada tramo
export function juntar(tramos, n, { filo = 1, volumen = 0 } = {}, energia = tramos.map(() => 1)) {
  const s = new Float64Array(n), tope = Math.max(...energia, 1e-12), pesos = energia.map(e => Math.max(e / tope, 1e-6) ** volumen), total = pesos.reduce((a, b) => a + b);
  for (let k = 0; k < n; k++) {
    let m = -Infinity, suma = 0;
    for (const l of tramos) if (l[k] > m) m = l[k];
    for (let t = 0; t < tramos.length; t++) suma += pesos[t] * Math.exp(filo * (tramos[t][k] - m));
    s[k] = m + Math.log(suma / total) / filo;
  }
  return s;
}

// Las dos vistas de una foto en una sola: el cuadrado del centro y el recorte del ave. peso: cuánto cuenta el recorte.
export const mezclar = (centro, recorte, peso) => Float64Array.from(centro, (v, k) => (1 - peso) * v + peso * recorte[k]);

// especies[k]: número en la lista maestra de la salida k. lugar[i]: qué tan esperada es la especie i, NaN si el
// modelo de lugar no la conoce, o null si no hay lugar. comun[k]: qué tan común es la salida k. Lo traen los modelos a los que les sirve.
export function repartir(s, especies, lugar, c, comun) {
  const t = cortes(c, lugar).temperatura, puntaje = lugar ? s.map((v, k) => {
    const g = lugar[especies[k]];
    return v + c.lugar_peso * Math.log(Math.max(Number.isNaN(g) ? c.lugar_desconocida : g, c.lugar_piso));
  }) : comun && c.comun_peso ? s.map((v, k) => v + c.comun_peso * comun[k]) : s, total = lnSuma(puntaje, t);
  return puntaje.map(v => Math.exp(v / t - total));
}

// Las posiciones de los n valores más altos, de mayor a menor.
export function mayores(v, n) {
  const sale = [];
  for (let k = 0; k < v.length; k++) {
    if (sale.length === n && v[k] <= v[sale[n - 1]]) continue;
    let j = sale.length;
    while (j && v[sale[j - 1]] < v[k]) j--;
    sale.splice(j, 0, k);
    if (sale.length > n) sale.pop();
  }
  return sale;
}

// Qué tan seguro es que haya un ave, sin contar el lugar. Señales:
//   claro   cuánto sobresale la primera especie: el mayor valor de log_softmax(s)
//   mejor   canto: el mayor s
//   otra    canto: lo que más suena entre lo que no es ave, en promedio entre tramos. Esas salidas van detrás de las aves
//   ave     foto: la última salida del modelo
export function hayAve(vistas, s, otras, c) {
  const n = s.length, mejor = s[mayor(s)], senal = { mejor, claro: mejor - lnSuma(s) };
  let cual;
  if (otras.length) {
    const v = vistas.map(l => { const k = mayor(l, n); return { k, l: l[k] }; });
    senal.otra = v.reduce((t, x) => t + x.l, 0) / v.length;
    cual = otras[v.reduce((a, b) => (b.l > a.l ? b : a)).k - n];
  } else senal.ave = vistas[0][n];
  const z = Object.entries(c.ave_pesos).reduce((t, [x, peso]) => t + peso * senal[x], c.ave_base);
  return { ave: 1 / (1 + Math.exp(-z)), cual };
}

// vistas: los logits de cada tramo de la grabación. En la foto, uno solo: lo que da mezclar(). energia: la de cada tramo
export function responder(vistas, { especies, otras = [], comun }, lugar, c, { cuantas = 5, energia } = {}) {
  const s = juntar(vistas, especies.length, c, energia), p = repartir(s, especies, lugar, c, comun), { ave, cual } = hayAve(vistas, s, otras, c);
  const lista = mayores(p, cuantas).map(k => {
    const g = lugar ? lugar[especies[k]] : NaN;
    return { i: especies[k], p: p[k], lugar: Number.isNaN(g) ? null : g };
  });
  if (ave < c.umbral_no_ave) return { estado: "no_es_ave", lista, otra: cual };
  const { umbral_ave, umbral_quiza } = cortes(c, lugar), seguro = lista[0].p;
  return { estado: seguro >= umbral_ave ? "ave" : seguro >= umbral_quiza ? "quiza" : "no_la_conozco", lista };
}

// La misma cuenta con un solo tramo, para la línea de tiempo. Devuelve null si ahí no se oye un ave con claridad.
export function momento(tramo, modelo, lugar, c) {
  const { estado, lista: [{ i, p }] } = responder([tramo.logits], modelo, lugar, c, { cuantas: 1 });
  return estado === "ave" || estado === "quiza" ? { ini: tramo.ini, fin: tramo.fin, i, p, duda: estado === "quiza" } : null;
}

// Las aves de una grabación: en cuántos tramos suena cada una y su mejor momento.
export function detectadas(lista) {
  const por = new Map();
  for (const m of lista) {
    const x = por.get(m.i) || { i: m.i, veces: 0, mejor: m };
    x.veces++;
    if (m.p > x.mejor.p) x.mejor = m;
    por.set(m.i, x);
  }
  return [...por.values()].sort((a, b) => b.mejor.p - a.mejor.p || b.veces - a.veces);
}

// Dónde recortar una foto para que el ave llene el cuadro: { x, y, ancho } en píxeles, o null si no se ve un ave o ya lo
// llena. mapa: qué tan probable es que haya un ave en cada pedazo del recorte del centro, por filas. Se toma la mancha con
// más ave, se le da aire alrededor y se deja cuadrada y dentro de la foto. Es la cuenta de caja_del_ave, en mundo/ojo.py.
export function cajaDelAve(mapa, ancho, alto, margen = 1.35, minimo = 0.25) {
  const g = Math.sqrt(mapa.length), m = Math.min(ancho, alto), tope = mapa[mayor(mapa)];
  if (tope < 0.3) return null;
  const corte = tope < 0.4 ? tope / 2 : Math.max(0.4, tope / 2), vistos = new Uint8Array(mapa.length);
  let mejor = 0, caja;
  for (let i = 0; i < mapa.length; i++) {
    if (vistos[i] || mapa[i] < corte) continue;
    const pila = [i], c = [g, g, 0, 0];                  // izquierda, arriba, derecha y abajo de la mancha
    let suma = 0;
    vistos[i] = 1;
    while (pila.length) {
      const n = pila.pop(), f = Math.floor(n / g), k = n % g;
      suma += mapa[n];
      c[0] = Math.min(c[0], k); c[1] = Math.min(c[1], f); c[2] = Math.max(c[2], k + 1); c[3] = Math.max(c[3], f + 1);
      for (let a = Math.max(f - 1, 0); a < Math.min(f + 2, g); a++) for (let b = Math.max(k - 1, 0); b < Math.min(k + 2, g); b++) {
        const v = a * g + b;
        if (mapa[v] >= corte && !vistos[v]) { vistos[v] = 1; pila.push(v); }
      }
    }
    if (suma > mejor) { mejor = suma; caja = c; }
  }
  const [x0, y0, x1, y1] = caja.map(v => v * m / g), lado = Math.max(Math.max(x1 - x0, y1 - y0) * margen, minimo * m);
  if (lado >= 0.85 * m) return null;
  const poner = (centro, largo) => Math.max(0, Math.min(largo - lado, (largo - m) / 2 + centro - lado / 2));
  return { x: poner((x0 + x1) / 2, ancho), y: poner((y0 + y1) / 2, alto), ancho: lado };
}

// Semana de 1 a 48 como la usa el modelo de lugar: cuatro por mes (días 1-7, 8-14, 15-21 y 22 en adelante).
export function semana(fecha) {
  const [, mes, dia] = fecha.split("-").map(Number);
  return (mes - 1) * 4 + Math.min(Math.floor((dia - 1) / 7), 3) + 1;
}

// La seguridad en palabras. El estado manda: así las palabras nunca contradicen los umbrales.
export const enPalabras = (p, estado) => (estado !== "ave" ? "Quizá" : p >= 0.95 ? "Casi seguro" : p >= 0.8 ? "Muy probable" : "Probable");
