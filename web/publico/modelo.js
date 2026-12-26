// El mismo camino que src/audio.py y src/predecir.py, dentro del navegador.
const SR = 32000, N = SR * 5, NFFT = 2048, SALTO = 512, BANDAS = 128, MARCOS = 313, MAXIMO = 6;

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
    for (let i = 0; i < NFFT; i += largo) {
      for (let j = 0, k = 0; j < mitad; j++, k += paso) {
        const a = i + j, b = a + mitad;
        const xr = re[b] * cosenos[k] - im[b] * senos[k], xi = re[b] * senos[k] + im[b] * cosenos[k];
        re[b] = re[a] - xr; im[b] = im[a] - xi;
        re[a] += xr; im[a] += xi;
      }
    }
  }
}

// Potencia por marco: MARCOS x 1025
function potencias(y) {
  const re = new Float64Array(NFFT), im = new Float64Array(NFFT), bins = NFFT / 2 + 1;
  const sal = new Float32Array(MARCOS * bins), borde = NFFT / 2, n = y.length;
  for (let t = 0; t < MARCOS; t++) {
    const ini = t * SALTO - borde;
    for (let i = 0; i < NFFT; i++) {
      let p = ini + i;
      if (p < 0) p = -p; else if (p >= n) p = 2 * (n - 1) - p;      // borde en espejo, como torch
      re[inverso[i]] = y[p] * ventana[i];
    }
    im.fill(0);
    fft(re, im);
    for (let k = 0; k < bins; k++) sal[t * bins + k] = re[k] * re[k] + im[k] * im[k];
  }
  return sal;
}

function melDb(pot, filtros) {
  const bins = NFFT / 2 + 1, m = new Float32Array(BANDAS * MARCOS);
  let max = -Infinity;
  for (let b = 0; b < BANDAS; b++) {
    const [ini, w] = filtros[b];
    for (let t = 0; t < MARCOS; t++) {
      let s = 0;
      for (let k = 0; k < w.length; k++) s += pot[t * bins + ini + k] * w[k];
      const v = 10 * Math.log10(Math.max(s, 1e-10));
      m[b * MARCOS + t] = v;
      if (v > max) max = v;
    }
  }
  for (let i = 0; i < m.length; i++) if (m[i] < max - 80) m[i] = max - 80;
  return m;
}

function normalizar(m) {
  let media = 0;
  for (const v of m) media += v;
  media /= m.length;
  let va = 0;
  for (const v of m) va += (v - media) ** 2;
  const d = Math.sqrt(va / (m.length - 1)) + 1e-4;
  return m.map(v => (v - media) / d);
}

function cortar(y) {
  if (y.length < N) { const z = new Float32Array(N); z.set(y); y = z; }
  const partes = [];
  for (let i = 0; i + N <= y.length; i += N) partes.push({ ini: i, y: y.slice(i, i + N) });
  if (y.length % N >= 2 * SR) partes.push({ ini: y.length - N, y: y.slice(-N) });
  return partes;
}

export async function leerAudio(datos) {
  const ctx = new OfflineAudioContext(1, 1, SR);
  const b = await ctx.decodeAudioData(datos);
  const n = Math.min(b.length, 60 * SR), y = new Float32Array(n);
  for (let c = 0; c < b.numberOfChannels; c++) {
    const x = b.getChannelData(c);
    for (let i = 0; i < n; i++) y[i] += x[i] / b.numberOfChannels;
  }
  return y;
}

export class Modelo {
  static async abrir(avance = () => {}) {
    const m = new Modelo();
    m.datos = await (await fetch("datos.json")).json();
    ort.env.wasm.wasmPaths = new URL("ort/", document.baseURI).href;
    ort.env.wasm.numThreads = 1;
    const r = await fetch("modelo.onnx");
    if (!r.ok) throw new Error("modelo " + r.status);
    const total = 16.3e6, lector = r.body.getReader(), trozos = [];
    let van = 0;
    for (;;) {
      const { done, value } = await lector.read();
      if (done) break;
      trozos.push(value); van += value.length;
      avance(Math.min(van / total, 1));
    }
    const bytes = new Uint8Array(await new Blob(trozos).arrayBuffer());
    m.sesion = await ort.InferenceSession.create(bytes, { executionProviders: ["wasm"] });
    return m;
  }

  // Mismos pasos que imagen/predecir.py: reducir, recortar el centro, y promediar la foto con su espejo.
  async predecirFoto(archivo) {
    this.sesionFotos ??= ort.InferenceSession.create(new URL("fotos.onnx", document.baseURI).href, { executionProviders: ["wasm"] });
    this.sesionFotos.catch(() => { this.sesionFotos = undefined; });
    const sesion = await this.sesionFotos, im = await createImageBitmap(archivo, { imageOrientation: "from-image" });
    const reducir = (o, w, h) => {
      const c = document.createElement("canvas"); c.width = Math.max(1, Math.round(w)); c.height = Math.max(1, Math.round(h));
      const x = c.getContext("2d", { willReadFrequently: true }); x.imageSmoothingQuality = "high";
      x.drawImage(o, 0, 0, c.width, c.height); return c;
    };
    const e = Math.min(1, 360 / Math.max(im.width, im.height)), a = reducir(im, im.width * e, im.height * e);
    const f = 256 / Math.min(a.width, a.height), b = reducir(a, a.width * f, a.height * f);
    const d = b.getContext("2d").getImageData(Math.round((b.width - 224) / 2), Math.round((b.height - 224) / 2), 224, 224).data;
    const L = 224 * 224, x = new Float32Array(2 * 3 * L), media = [.485, .456, .406], desv = [.229, .224, .225];
    for (let i = 0; i < L; i++) for (let c = 0; c < 3; c++) {
      const v = (d[i * 4 + c] / 255 - media[c]) / desv[c], fila = (i / 224) | 0, col = i % 224;
      x[c * L + i] = v; x[(3 + c) * L + fila * 224 + 223 - col] = v;
    }
    const { logits } = await sesion.run({ foto: new ort.Tensor("float32", x, [2, 3, 224, 224]) });
    const E = this.datos.fotos.especies, k = E.length, s = E.map((_, i) => (logits.data[i] + logits.data[k + i]) / 2);
    const max = Math.max(...s), ex = s.map(v => Math.exp(v - max)), t = ex.reduce((p, q) => p + q);
    const lista = E.map((n, i) => [n, ex[i] / t]).sort((p, q) => q[1] - p[1]);
    return { estado: lista[0][1] < this.datos.fotos.umbral ? "no_la_conozco" : "ave", lista };
  }

  // y: audio mono a 32 kHz. Devuelve la lista ordenada y el espectrograma del trozo mas claro.
  async predecir(y) {
    let pico = 0;
    for (const v of y) if (Math.abs(v) > pico) pico = Math.abs(v);
    if (y.length < SR / 2 || pico < 1e-4) return { vacio: true };
    let partes = cortar(y);
    const bins = NFFT / 2 + 1, desde = Math.ceil(1000 * NFFT / SR), hasta = Math.floor(10000 * NFFT / SR);
    for (const p of partes) {
      p.pot = potencias(p.y);
      p.energia = 0;
      for (let t = 0; t < MARCOS; t++) for (let k = desde; k <= hasta; k++) p.energia += p.pot[t * bins + k];
    }
    const fuerte = partes.reduce((a, b) => (b.energia > a.energia ? b : a));
    if (partes.length > MAXIMO) partes = [...partes].sort((a, b) => b.energia - a.energia).slice(0, MAXIMO);

    const k = this.datos.especies.length, suma = new Float64Array(k);
    for (const p of partes) {
      // el volumen no cambia la entrada: un factor fijo es una resta en dB y la normalizacion la quita
      const x = normalizar(melDb(p.pot, this.datos.filtros));
      const { logits } = await this.sesion.run({ mel: new ort.Tensor("float32", x, [1, 1, BANDAS, MARCOS]) });
      const l = logits.data, max = Math.max(...l), e = Array.from(l, v => Math.exp(v - max)), s = e.reduce((a, b) => a + b);
      e.forEach((v, i) => { suma[i] += v / s / partes.length; });
      await new Promise(r => setTimeout(r));
    }
    const lista = this.datos.especies.map((e, i) => [e, suma[i]]).sort((a, b) => b[1] - a[1]);
    const estado = lista[0][0] === "sin_ave" ? "sin_ave" : lista[0][1] < this.datos.umbral ? "no_la_conozco" : "ave";
    return { estado, lista, mel: melDb(fuerte.pot, this.datos.filtros), inicio: fuerte.ini / SR };
  }
}

export const FORMA = { BANDAS, MARCOS };
