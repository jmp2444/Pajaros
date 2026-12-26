// Habla con trabajador.js. Cada pedido es una promesa; los avances de las descargas llegan aparte.
const esperan = new Map(), oyentes = new Set();
let trabajador, n = 0;

function abrir() {
  const este = trabajador = new Worker(new URL("trabajador.js", import.meta.url), { type: "module" });
  const avisar = a => oyentes.forEach(f => f(a));
  // Lo cierra con todo lo que tenía abierto. Lo que esperaba respuesta falla, y el siguiente pedido arranca uno nuevo
  const cerrar = (clase, texto) => {
    este.onmessage = este.onerror = null;
    este.terminate(); trabajador = null;
    for (const { no } of esperan.values()) no(Object.assign(new Error(texto), { clase }));
    esperan.clear();
    for (const cual of ["oido", "lugar", "ojo"]) avisar({ cual, cerrado: true });
  };
  este.onmessage = ({ data }) => {
    if (data.avance) return avisar(data.avance);
    if (data.error?.deCero) return cerrar(data.error.clase, data.error.texto);
    const { si, no } = esperan.get(data.id);
    esperan.delete(data.id);
    if (data.error) no(Object.assign(new Error(data.error.texto), { clase: data.error.clase })); else si(data.valor);
  };
  // se cayó entero. Con mensaje, casi siempre es falta de memoria; sin mensaje, es que el archivo no bajó
  este.onerror = e => { e.preventDefault?.(); cerrar(e.message ? "memoria" : "sin_red", e.message || "el trabajador no bajó"); };
}

export function pedir(que, datos = {}, pasar = []) {
  if (!trabajador) abrir();
  return new Promise((si, no) => { esperan.set(++n, { si, no }); trabajador.postMessage({ id: n, que, ...datos }, pasar); });
}
export const alAvanzar = f => { oyentes.add(f); return () => oyentes.delete(f); };

// Para pruebas: ?motor=wasm obliga a usar la CPU, ?motor=ligero la usa como en un celular justo de memoria y ?motor=webgpu pide la GPU
const quiere = new URLSearchParams(location.search).get("motor") || undefined;
export const abrirModelo = cual => pedir("abrir", { cual, motor: quiere });
