// Abre un modelo gastando menos memoria. ONNX Runtime hace dos copias del archivo antes de empezar, y un celular justo cierra
// la pestaña. Aquí se arma un archivo pequeño que trae solo la red: de cada peso grande dice en qué parte del original está,
// y ONNX Runtime lo toma de ahí, una sola vez.
// Un ONNX es una lista de campos (protobuf). Cada uno trae un número, un tipo y, casi siempre, un largo y otra lista adentro.

function campos(b, p, hasta) {
  const sale = [], entero = () => { let v = 0, m = 1, c; do { c = b[p++]; v += (c & 127) * m; m *= 128; } while (c > 127); return v; };
  while (p < hasta) {
    const ini = p, llave = entero(), tipo = llave & 7, num = llave >> 3;
    let dato = p;
    if (tipo === 2) { const largo = entero(); dato = p; p += largo; } else if (tipo) p += { 1: 8, 5: 4 }[tipo]; else entero();
    if (!num || !(p <= hasta)) throw new Error("el modelo llegó dañado");
    sale.push({ num, ini, dato, fin: p });
  }
  return sale;
}

const RED = 7, PESO = 5, DATOS = 9, AFUERA = 13, DONDE = 14, GRANDE = 4096;
// b: el archivo entero. nombre: como se le va a decir en externalData
export async function sinPesos(b, nombre) {
  const entero = n => { const s = []; for (; n > 127; n = Math.floor(n / 128)) s.push(n % 128 + 128); return [...s, n]; };
  const campo = (num, v) => [Uint8Array.from([...entero(num * 8 + 2), ...entero(v.reduce((t, x) => t + x.length, 0))]), ...v];
  const texto = (num, t) => campo(num, [new TextEncoder().encode(t)]), igual = x => [b.subarray(x.ini, x.fin)];
  const peso = t => {
    const c = campos(b, t.dato, t.fin), d = c.find(x => x.num === DATOS);
    if (!d || d.fin - d.dato < GRANDE) return igual(t);
    const donde = { location: nombre, offset: d.dato, length: d.fin - d.dato };
    return campo(PESO, [...c.filter(x => x !== d).flatMap(igual), ...Object.entries(donde).flatMap(([k, v]) => campo(AFUERA, [...texto(1, k), ...texto(2, String(v))])), Uint8Array.of(DONDE * 8, 1)]);
  };
  const red = r => campo(RED, campos(b, r.dato, r.fin).flatMap(x => (x.num === PESO ? peso(x) : igual(x))));
  return new Uint8Array(await new Blob(campos(b, 0, b.length).flatMap(x => (x.num === RED ? red(x) : igual(x)))).arrayBuffer());
}
