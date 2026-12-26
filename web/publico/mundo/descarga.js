// La franja que cuenta cómo va la descarga de los modelos y qué hacer si falla.
import { $, megas, traer } from "./datos.js";
import { abrirModelo, alAvanzar, pedir } from "./motor.js";

const FALLAS = {
  sin_red: "Sin conexión. El modelo todavía no está en este equipo. Conéctate y toca Reintentar.",
  servidor: "El modelo no está disponible en este momento. Prueba otra vez en unos minutos.",
  danado: "El modelo llegó dañado. Toca Reintentar para bajarlo otra vez.",
  memoria: "A este equipo no le alcanzó la memoria para el modelo. Cierra otras pestañas y toca Reintentar.",
  vieja: "Hay una versión nueva de la página. Ciérrala y ábrela otra vez.",
  otra: "El modelo no arrancó en este navegador. Prueba con Chrome, Edge o Safari al día.",
};
const SIN_ESPACIO = "No pude guardar el modelo en este equipo, quizá por falta de espacio. Hoy funciona, pero la próxima vez hay que bajarlo otra vez.";
const listos = {}, vienen = new Map(), fallas = new Map();       // lo que ya abrió, lo que viene bajando y lo que espera un toque
let abriendo = 0, avisado = false;

function pintar() {
  const deRed = [...vienen.values()].filter(a => a.deRed), falta = deRed.filter(a => a.van < a.total), suma = c => deRed.reduce((t, a) => t + a[c], 0);
  // una falla se queda a la vista hasta que toquen el botón, aunque otro modelo siga bajando
  const falla = [...fallas.values()][0], caja = $("bajada"), barra = $("bajadaBarra"), nuevo = falta.some(a => a.nuevo);
  const texto = falla || (falta.length ? `Bajando el modelo${nuevo ? " nuevo" : ""}: ${megas(suma("van"))} de ${megas(suma("total"))} MB.${nuevo ? "" : " Solo la primera vez."}` : "Preparando el modelo…");
  caja.hidden = !vienen.size && !falla;
  caja.classList.toggle("falla", !!falla);
  if (falla) caja.setAttribute("role", "alert"); else caja.removeAttribute("role");
  if ($("bajadaTexto").textContent !== texto) $("bajadaTexto").textContent = texto;      // sin repetirlo: un lector de pantalla lo diría otra vez
  $("reintentar").hidden = !falla;
  $("reintentar").textContent = falla === SIN_ESPACIO ? "Entendido" : "Reintentar";
  barra.hidden = !!falla;
  if (falta.length) barra.value = suma("van") / suma("total"); else barra.removeAttribute("value");
}
alAvanzar(a => {
  if (a.cerrado) delete listos[a.cual];                          // lo cerró el trabajador: la próxima vez se abre otra vez
  // ONNX Runtime ("ort") baja junto con el primer modelo. Todo lo que viene se cuenta en la misma barra, hasta que termine lo último
  else if (vienen.has(a.cual) || a.cual === "ort" && vienen.size) { vienen.set(a.cual, { ...vienen.get(a.cual), ...a }); pintar(); }
});

// Con la franja a la vista mientras termina
async function conFranja(cual, hacer, nuevo) {
  abriendo++;
  if (!vienen.has(cual)) vienen.set(cual, { cual, van: 0, total: 1, nuevo });
  pintar();
  try { return await hacer(); }
  finally {
    if (!--abriendo) vienen.clear();
    pintar();
  }
}
// Lo que pasó, a la vista hasta que toquen el botón o vuelva la red
async function decirFalla(cual, texto, clase) {
  fallas.set(cual, texto);
  pintar();
  await new Promise(listo => {
    $("reintentar").addEventListener("click", listo, { once: true });
    if (clase === "sin_red") addEventListener("online", listo, { once: true });
  });
  fallas.delete(cual);
  pintar();
}

// Un solo intento. Si ya está abierto responde de una vez.
export async function intentar(cual) {
  return listos[cual] || conFranja(cual, async () => {
    const m = listos[cual] = await abrirModelo(cual);
    if (!m.guardado && !avisado) { avisado = true; decirFalla("espacio", SIN_ESPACIO); }
    if (cual === "lugar") return m;
    // con el modelo en el equipo, la página también se guarda para abrirla sin conexión
    navigator.serviceWorker?.register("servicio.js").catch(e => console.warn(e));
    // que el navegador no borre por su cuenta lo que se acaba de bajar. Firefox lo pregunta: por eso solo si la persona ya tocó algo
    if (m.guardado && vienen.get(cual)?.deRed && navigator.userActivation?.hasBeenActive !== false) navigator.storage?.persist?.();
    return m;
  });
}

// Espera hasta que el modelo abra. Si algo falla lo dice, y sigue cuando toquen Reintentar o vuelva la red.
export async function asegurar(cual) {
  for (;;) {
    try { return await intentar(cual); }
    catch (e) {
      if (e.clase === "no_esta") throw e;
      console.error(e);
      await decirFalla(cual, FALLAS[e.clase] || FALLAS.otra, e.clase);
    }
  }
}
export const estaGuardado = cual => pedir("guardado", { cual }).catch(() => false);

// Los modelos guardados que ya tienen uno más nuevo, y cuánto falta por bajar
export async function novedades() {
  const cuales = [];
  let bytes = 0;
  for (const cual of ["oido", "lugar", "ojo"]) {
    const n = await pedir("novedad", { cual }).catch(() => null);
    if (n !== null) { cuales.push(cual); bytes += n; }
  }
  return { cuales, bytes };
}
// Baja aparte los nuevos. Los de ahora siguen sirviendo hasta que se vuelva a abrir la página. Falso si alguno no quedó guardado
export async function actualizar(cuales, callado) {
  let bien = true;
  for (const cual of cuales) {
    const baja = () => pedir("actualizar", { cual });
    bien = await (callado ? baja() : conFranja(cual, baja, true)) && bien;
  }
  return bien;
}

// Lo que se le avisa a quien paga sus datos. Vacío si el modelo ya está en el equipo. Cuenta también el del lugar y ONNX Runtime,
// que bajan una sola vez para el sonido y la foto
export async function avisoDeBajada(cual, { bytes }) {
  if (await estaGuardado(cual)) return "";
  const { archivos = {} } = cual !== "oido" && await estaGuardado("oido") ? {} : await traer("ort/version.json", {});
  const lugar = await estaGuardado("lugar") ? {} : await traer("lugar.json", {});
  return `La primera vez bajo el modelo, unos\u00a0${Math.round((bytes + (lugar.bytes || 0) + Math.max(0, ...Object.values(archivos))) / 1e6)}\u00a0MB. Después queda guardado.`;
}
