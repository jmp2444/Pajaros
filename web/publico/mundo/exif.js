// Dónde y cuándo se tomó una foto, si ella lo trae guardado: es el EXIF de los JPG. Se lee aquí mismo, y no sale del equipo.
const TAMANOS = [0, 1, 1, 2, 4, 8, 1, 1, 2, 4, 8];          // lo que ocupa cada tipo de dato, en bytes
const EXIF = 0x8769, GPS = 0x8825, TOMADA = 0x9003;

function leerTiff(v) {
  const alReves = v.getUint16(0) === 0x4949, u16 = o => v.getUint16(o, alReves), u32 = o => v.getUint32(o, alReves);
  // {etiqueta: [cuántos datos, dónde empiezan]}. Los que caben en 4 bytes van ahí mismo
  const carpeta = o => new Map(Array.from({ length: u16(o) }, (_, k) => {
    const e = o + 2 + 12 * k, n = u32(e + 4);
    return [u16(e), [n, n * (TAMANOS[u16(e + 2)] || 1) <= 4 ? e + 8 : u32(e + 8)]];
  }));
  const texto = ([n, o] = [0, 0]) => Array.from({ length: Math.min(n, 40) }, (_, k) => String.fromCharCode(v.getUint8(o + k))).join("").split("\0")[0];
  const raiz = carpeta(u32(4)), dentro = t => (raiz.has(t) ? carpeta(u32(raiz.get(t)[1])) : new Map()), gps = dentro(GPS);
  // grados, minutos y segundos, cada uno como una división. Algunos celulares dejan los segundos en 0/0. El signo lo da una letra: si no
  // está, no se sabe en qué mitad del mundo fue, y es como si la foto no trajera el lugar
  const grados = (cual, lado, signo) => {
    const [n, o] = gps.get(cual) || [0], [g, m, s] = [0, 1, 2].map(k => (k < n ? u32(o + 8 * k) / u32(o + 8 * k + 4) : 0));
    return n ? (g + (m || 0) / 60 + (s || 0) / 3600) * (signo[texto(gps.get(lado))[0]?.toUpperCase()] ?? NaN) : NaN;
  };
  const lat = grados(2, 1, { N: 1, S: -1 }), lon = grados(4, 3, { E: 1, W: -1 }), dia = /^(\d{4}):(\d\d):(\d\d)/.exec(texto(dentro(EXIF).get(TOMADA)));
  // un 30 de febrero el navegador lo vuelve 1 de marzo: solo vale si queda igual
  const fecha = dia ? dia.slice(1).join("-") : "", t = Date.parse(fecha), buena = !Number.isNaN(t) && new Date(t).toISOString().startsWith(fecha) && fecha > "1995" && t < Date.now() + 864e5;
  // 0, 0 es lo que escribe una cámara que no encontró satélites
  return { punto: Math.abs(lat) <= 90 && Math.abs(lon) <= 180 && (lat || lon) ? [lat, lon] : null, fecha: buena ? fecha : "" };
}

// { punto: [lat, lon] o null, fecha: "2024-05-03" o "" }
export async function leerExif(archivo) {
  try {
    const v = new DataView(await archivo.slice(0, 262144).arrayBuffer());
    if (v.getUint16(0) === 0xFFD8) for (let i = 2; v.getUint8(i) === 0xFF && v.getUint8(i + 1) !== 0xDA; i += 2 + v.getUint16(i + 2)) {
      if (v.getUint8(i + 1) === 0xE1 && v.getUint32(i + 4) === 0x45786966) return leerTiff(new DataView(v.buffer, i + 10, Math.min(v.getUint16(i + 2) - 8, v.byteLength - i - 10)));
    }
  } catch { /* cortado o mal escrito: como si no trajera nada */ }
  return { punto: null, fecha: "" };
}
