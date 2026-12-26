// Lo que se hace con el sonido antes del modelo: leerlo, partirlo en tramos de 5 s y dibujarlo.
export const SR = 32000, N = SR * 5, MAX_S = 300, LEE = 48000;
const NFFT = 2048, SALTO = 512, BINS = NFFT / 2 + 1;
export const FILAS = 128;
const COLUMNAS = 3000;                       // tope de columnas del dibujo, para grabaciones largas

// ---------- leer
// El navegador no dice a qué frecuencia viene un archivo. En un WAV y en un MP3 se lee fácil; en los demás da 0.
export function frecuencia(bytes) {
  const v = new DataView(bytes), en = p => (p + 4 <= bytes.byteLength ? v.getUint32(p) : 0), largo = en(6);
  if (en(0) === 0x52494646 && en(12) === 0x666D7420) return v.getUint32(24, true);                   // "RIFF" y "fmt "
  // un MP3 puede traer antes una etiqueta "ID3", que dice su largo en cuatro grupos de 7 bits
  const c = en(en(0) >>> 8 === 0x494433 ? 10 + ((largo >>> 24) << 21 | (largo >>> 16 & 127) << 14 | (largo >>> 8 & 127) << 7 | largo & 127) : 0);
  return c >>> 21 === 0x7FF && (c >>> 19 & 3) === 3 && [44100, 48000, 32000][c >>> 10 & 3] || 0;
}
// Mono, máximo 5 minutos. El navegador abre mp3, m4a, wav, ogg y el audio de los videos. Lo deja a 48 kHz, menos lo que ya
// viene a 32, que es como lo oye el modelo. x: las muestras. de: cuántas por segundo.
export async function leerAudio(archivo) {
  const bytes = await archivo.arrayBuffer(), de = frecuencia(bytes) === SR ? SR : LEE;
  const b = await new OfflineAudioContext(1, 1, de).decodeAudioData(bytes);
  const n = Math.min(b.length, MAX_S * de), x = new Float32Array(n);
  for (let c = 0; c < b.numberOfChannels; c++) {
    const uno = b.getChannelData(c);
    for (let i = 0; i < n; i++) x[i] += uno[i] / b.numberOfChannels;
  }
  return { x, de, segundos: b.duration };
}

// De 48 a 32 kHz. No se le deja al navegador porque apaga los agudos: 8 dB arriba de 15 kHz.
// Es el filtro de ffmpeg, con el que se leyeron los audios para entrenar: seno cardinal con ventana de Kaiser. De cada 3
// muestras salen 2, una justo encima de una original y otra a mitad de camino entre dos: por eso son dos filtros.
const LARGO = 50, CORTE = 0.97 * SR / LEE;
const bessel = x => { let suma = 1; for (let k = 1, t = 1; t > suma * 1e-12; k++) suma += t *= (x / 2 / k) ** 2; return suma; };
const FILTROS = [0, 0.5].map(corrido => {
  const h = Float64Array.from({ length: LARGO }, (_, i) => {
    const t = i - 24 - corrido, a = Math.PI * CORTE * t;
    return (a ? Math.sin(a) / a : 1) * bessel(9 * Math.sqrt(Math.max(0, 1 - (2 * t / LARGO) ** 2)));
  }), suma = h.reduce((a, b) => a + b);
  return h.map(v => v / suma);
});
export function bajar(x, de = LEE) {
  if (de === SR) return x;
  const y = new Float32Array(Math.floor(x.length * 2 / 3));
  for (let k = 0; k < y.length; k++) {
    const h = FILTROS[k % 2], desde = Math.floor(k * 1.5) - 24, hasta = Math.min(LARGO, x.length - desde);
    let v = 0;
    for (let i = Math.max(0, -desde); i < hasta; i++) v += h[i] * x[desde + i];
    y[k] = v;
  }
  return y;
}

// Segundos que dura un archivo sin abrirlo entero. Sirve para no llenar la memoria con uno de una hora.
export function duracion(archivo) {
  return new Promise(listo => {
    const a = new Audio(), url = URL.createObjectURL(archivo);
    const fin = d => { URL.revokeObjectURL(url); listo(Number.isFinite(d) ? d : 0); };
    a.onloadedmetadata = () => fin(a.duration);
    a.onerror = () => fin(0);
    setTimeout(() => fin(0), 4000);
    a.preload = "metadata";
    a.src = url;
  });
}

// Lo grabado aquí se oye en WAV: el formato del navegador no deja saltar a un segundo exacto.
export function aWav(x) {
  const b = new DataView(new ArrayBuffer(44 + x.length * 2)), letras = (p, s) => [...s].forEach((c, i) => b.setUint8(p + i, c.charCodeAt(0)));
  letras(0, "RIFF"); b.setUint32(4, 36 + x.length * 2, true); letras(8, "WAVEfmt "); b.setUint32(16, 16, true);
  b.setUint16(20, 1, true); b.setUint16(22, 1, true); b.setUint32(24, LEE, true); b.setUint32(28, LEE * 2, true);
  b.setUint16(32, 2, true); b.setUint16(34, 16, true); letras(36, "data"); b.setUint32(40, x.length * 2, true);
  for (let i = 0; i < x.length; i++) b.setInt16(44 + i * 2, Math.max(-1, Math.min(1, x[i])) * 32767, true);
  return new Blob([b], { type: "audio/wav" });
}

// ---------- partir
// Igual que ventanas() en mundo/comun.py: tramos seguidos de 5 s y, si al final sobran 2 s o más, uno pegado al final.
export function cortar(largo) {
  const sale = [0];
  for (let i = N; i + N <= largo; i += N) sale.push(i);
  if (largo - sale.at(-1) - N >= 2 * SR) sale.push(largo - N);
  return sale;
}

// Un tramo listo para el modelo: 5 s, con ceros si el audio es más corto, y su punto más alto en 0,9.
export function tramo(y, desde) {
  const x = new Float32Array(N);
  x.set(y.subarray(desde, desde + N));
  let pico = 1e-6;
  for (const v of x) if (Math.abs(v) > pico) pico = Math.abs(v);
  for (let i = 0; i < N; i++) x[i] = x[i] / pico * 0.9;
  return x;
}

// ---------- medir
// La transformada de un tramo entero: 160.000 = 4·4·4·4·5·5·5·5 muestras (Stockham). Cada vuelta junta de a 4 o de a 5 pedazos.
let giros;
function entera(xr, xi) {
  giros ||= [Math.cos, Math.sin].map(f => Float64Array.from({ length: N }, (_, i) => f(-2 * Math.PI * i / N)));
  const [C, S] = giros, c1 = C[N / 5], s1 = S[N / 5], c2 = C[2 * N / 5], s2 = S[2 * N / 5];
  let yr = new Float64Array(N), yi = new Float64Array(N);
  for (let l = 1, p; l < N; l *= p) {
    p = l < 256 ? 4 : 5;
    const d = N / p;
    for (let k = 0; k < d; k += l) for (let j = 0; j < l; j++) {
      const a = k * p + j, w = j * d / l, r0 = xr[k + j], i0 = xi[k + j];
      let e = k + j + d, u = xr[e], v = xi[e], c = C[w], s = S[w];
      const r1 = u * c - v * s, i1 = u * s + v * c;
      e += d; u = xr[e]; v = xi[e]; c = C[2 * w]; s = S[2 * w];
      const r2 = u * c - v * s, i2 = u * s + v * c;
      e += d; u = xr[e]; v = xi[e]; c = C[3 * w]; s = S[3 * w];
      const r3 = u * c - v * s, i3 = u * s + v * c;
      if (p === 4) {
        const ar = r0 + r2, ai = i0 + i2, br = r0 - r2, bi = i0 - i2, cr = r1 + r3, ci = i1 + i3, dr = i1 - i3, di = r3 - r1;
        yr[a] = ar + cr; yi[a] = ai + ci; yr[a + l] = br + dr; yi[a + l] = bi + di;
        yr[a + 2 * l] = ar - cr; yi[a + 2 * l] = ai - ci; yr[a + 3 * l] = br - dr; yi[a + 3 * l] = bi - di;
        continue;
      }
      e += d; u = xr[e]; v = xi[e]; c = C[4 * w]; s = S[4 * w];
      const r4 = u * c - v * s, i4 = u * s + v * c;
      const ar = r1 + r4, ai = i1 + i4, br = r2 + r3, bi = i2 + i3, cr = r1 - r4, ci = i1 - i4, dr = r2 - r3, di = i2 - i3;
      const er = r0 + c1 * ar + c2 * br, ei = i0 + c1 * ai + c2 * bi, fr = r0 + c2 * ar + c1 * br, fi = i0 + c2 * ai + c1 * bi;
      const gr = s1 * ci + s2 * di, gi = s1 * cr + s2 * dr, hr = s2 * ci - s1 * di, hi = s2 * cr - s1 * dr;
      yr[a] = r0 + ar + br; yi[a] = i0 + ai + bi;
      yr[a + l] = er - gr; yi[a + l] = ei + gi; yr[a + 4 * l] = er + gr; yi[a + 4 * l] = ei - gi;
      yr[a + 2 * l] = fr - hr; yi[a + 2 * l] = fi + hi; yr[a + 3 * l] = fr + hr; yi[a + 3 * l] = fi - hi;
    }
    [xr, xi, yr, yi] = [yr, yi, xr, xi];
  }
  return [xr, xi];
}
// Qué tan fuerte suena cada tramo entre 1 y 10 kHz, tal como viene. Es la de energia(), en mundo/comun.py: con ella se escogen los
// tramos que deciden y cuánto pesa cada uno. Van dos por transformada: uno en la parte real y otro en la imaginaria.
export function energia(y, inicios) {
  const sale = inicios.map(() => 0);
  for (let t = 0; t < inicios.length; t += 2) {
    const [re, im] = entera(...[t, t + 1].map(u => { const x = new Float64Array(N); if (u < inicios.length) x.set(y.subarray(inicios[u], inicios[u] + N)); return x; }));
    let a = 0, b = 0;
    for (let k = 1000 * N / SR + 1; k < 10000 * N / SR; k++) {
      const m = N - k;
      a += (re[k] + re[m]) ** 2 + (im[k] - im[m]) ** 2; b += (im[k] + im[m]) ** 2 + (re[m] - re[k]) ** 2;
    }
    sale[t] = a / 4;
    if (t + 1 < sale.length) sale[t + 1] = b / 4;
  }
  return sale;
}

// ---------- dibujar
const ventana = Float64Array.from({ length: NFFT }, (_, i) => 0.5 - 0.5 * Math.cos(2 * Math.PI * i / NFFT));
const cosenos = Float64Array.from({ length: NFFT / 2 }, (_, i) => Math.cos(2 * Math.PI * i / NFFT));
const senos = Float64Array.from({ length: NFFT / 2 }, (_, i) => -Math.sin(2 * Math.PI * i / NFFT));
const inverso = Uint16Array.from({ length: NFFT }, (_, i) => {
  let r = 0;
  for (let b = 0; b < 11; b++) r |= ((i >> b) & 1) << (10 - b);
  return r;
});

function fft(re, im) {
  for (let largo = 2; largo <= NFFT; largo <<= 1) {
    const mitad = largo >> 1, paso = NFFT / largo;
    for (let i = 0; i < NFFT; i += largo) for (let j = 0, k = 0; j < mitad; j++, k += paso) {
      const a = i + j, b = a + mitad, xr = re[b] * cosenos[k] - im[b] * senos[k], xi = re[b] * senos[k] + im[b] * cosenos[k];
      re[b] = re[a] - xr; im[b] = im[a] - xi;
      re[a] += xr; im[a] += xi;
    }
  }
}

const mel = f => 2595 * Math.log10(1 + f / 700), hertz = m => 700 * (10 ** (m / 2595) - 1);
// De qué a qué frecuencia va cada fila del dibujo: de 150 a 15.000 Hz en escala mel, grave abajo.
const FRANJAS = Array.from({ length: FILAS }, (_, f) => {
  const [a, b] = [0, 1].map(d => hertz(mel(150) + (mel(15000) - mel(150)) * (f + d) / FILAS) * NFFT / SR);
  return [Math.floor(a), Math.max(Math.ceil(b), Math.floor(a) + 1)];
});

// El espectrograma de todo el audio.
export function analizar(y) {
  const marcos = Math.max(1, Math.ceil(y.length / SALTO)), junta = Math.ceil(marcos / COLUMNAS), columnas = Math.ceil(marcos / junta);
  const db = new Float32Array(FILAS * columnas).fill(-100);
  const re = new Float64Array(NFFT), im = new Float64Array(NFFT), pot = [new Float64Array(BINS), new Float64Array(BINS)];
  // dos marcos por cada transformada: uno en la parte real y otro en la imaginaria
  for (let t = 0; t < marcos; t += 2) {
    for (let i = 0; i < NFFT; i++) {
      const p = t * SALTO - NFFT / 2 + i, q = p + SALTO;
      re[inverso[i]] = p >= 0 && p < y.length ? y[p] * ventana[i] : 0;
      im[inverso[i]] = q >= 0 && q < y.length ? y[q] * ventana[i] : 0;
    }
    fft(re, im);
    for (let k = 0; k < BINS; k++) {
      const m = (NFFT - k) % NFFT, a = re[k] + re[m], b = im[k] - im[m], c = im[k] + im[m], d = re[m] - re[k];
      pot[0][k] = (a * a + b * b) / 4; pot[1][k] = (c * c + d * d) / 4;
    }
    for (let s = 0; s < 2 && t + s < marcos; s++) {
      const P = pot[s], columna = Math.floor((t + s) / junta);
      for (let f = 0; f < FILAS; f++) {
        const [a, b] = FRANJAS[f];
        let v = 0;
        for (let k = a; k < b; k++) v += P[k];
        v = 10 * Math.log10(v / (b - a) + 1e-10);
        if (v > db[f * columnas + columna]) db[f * columnas + columna] = v;
      }
    }
  }
  // el tono más claro es casi el máximo: un golpe suelto no debe apagar todo lo demás
  const orden = db.slice().sort(), tope = orden[Math.floor(orden.length * 0.9995)];
  return { espectro: Uint8Array.from(db, v => Math.max(0, Math.min(1, (v - tope + 62) / 62)) * 255), filas: FILAS, columnas };
}
