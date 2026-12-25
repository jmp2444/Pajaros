// Habla con trabajador.js. Cada pedido es una promesa; los avances de las descargas llegan aparte.
const esperan = new Map(), oyentes = new Set();
let trabajador, n = 0;

function abrir() {
  trabajador = new Worker(new URL("trabajador.js", import.meta.url), { type: "module" });
  trabajador.onmessage = ({ data }) => {
    if (data.avance) return oyentes.forEach(f => f(data.avance));
    const { si, no } = esperan.get(data.id);
    esperan.delete(data.id);
    if (data.error) no(Object.assign(new Error(data.error.texto), { clase: data.error.clase })); else si(data.valor);
  };
  // se cayó entero: casi siempre es falta de memoria. El siguiente pedido arranca uno nuevo
  trabajador.onerror = e => {
    e.preventDefault?.();
    trabajador.terminate(); trabajador = null;
    for (const { no } of esperan.values()) no(Object.assign(new Error(e.message || "el trabajador se cayó"), { clase: "memoria" }));
    esperan.clear();
  };
}

export function pedir(que, datos = {}, pasar = []) {
  if (!trabajador) abrir();
  return new Promise((si, no) => { esperan.set(++n, { si, no }); trabajador.postMessage({ id: n, que, ...datos }, pasar); });
}
export const alAvanzar = f => { oyentes.add(f); return () => oyentes.delete(f); };

// Para pruebas: ?motor=wasm obliga a usar la CPU, ?motor=ligero la usa como en un celular justo de memoria y ?motor=webgpu pide la GPU
const quiere = new URLSearchParams(location.search).get("motor") || undefined;
export const abrirModelo = cual => pedir("abrir", { cual, motor: quiere });
