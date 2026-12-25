// La franja que cuenta cómo va la descarga de los modelos y qué hacer si falla.
import { $, megas, traer } from "./datos.js";
import { abrirModelo, alAvanzar, pedir } from "./motor.js";

const FALLAS = {
  sin_red: "Sin conexión. El modelo todavía no está en este equipo. Conéctate y toca Reintentar.",
  servidor: "El modelo no está disponible en este momento. Prueba otra vez en unos minutos.",
  danado: "El modelo llegó dañado. Toca Reintentar para bajarlo otra vez.",
  memoria: "A este equipo no le alcanzó la memoria para el modelo. Cierra otras pestañas y toca Reintentar.",
  otra: "El modelo no arrancó en este navegador. Prueba con Chrome, Edge o Safari al día.",
};
const listos = {}, vienen = new Map(), fallas = new Map();       // lo que ya abrió, lo que viene bajando y lo que espera otro intento
let abriendo = 0;

function pintar() {
  const deRed = [...vienen.values()].filter(a => a.deRed), falta = deRed.filter(a => a.van < a.total), suma = c => deRed.reduce((t, a) => t + a[c], 0);
  // una falla se queda a la vista hasta que toquen Reintentar, aunque otro modelo siga bajando
  const falla = [...fallas.values()][0], caja = $("bajada"), barra = $("bajadaBarra");
  const texto = falla || (falta.length ? `Bajando el modelo: ${megas(suma("van"))} de ${megas(suma("total"))} MB. Solo la primera vez.` : "Preparando el modelo…");
  caja.hidden = !vienen.size && !falla;
  caja.classList.toggle("falla", !!falla);
  if (falla) caja.setAttribute("role", "alert"); else caja.removeAttribute("role");
  if ($("bajadaTexto").textContent !== texto) $("bajadaTexto").textContent = texto;      // sin repetirlo: un lector de pantalla lo diría otra vez
  $("reintentar").hidden = !falla;
  barra.hidden = !!falla;
  if (falta.length) barra.value = suma("van") / suma("total"); else barra.removeAttribute("value");
}
// ONNX Runtime ("ort") baja junto con el primer modelo. Todo lo que viene se cuenta en la misma barra, hasta que termine lo último
alAvanzar(a => { if (vienen.has(a.cual) || a.cual === "ort" && vienen.size) { vienen.set(a.cual, { ...vienen.get(a.cual), ...a }); pintar(); } });

// Un solo intento, con la franja a la vista. Si ya está abierto responde de una vez.
export async function intentar(cual) {
  if (listos[cual]) return listos[cual];
  abriendo++;
  if (!vienen.has(cual)) vienen.set(cual, { cual, van: 0, total: 1 });
  pintar();
  try {
    const m = listos[cual] = await abrirModelo(cual);
    // con el modelo en el equipo, la página también se guarda para abrirla sin conexión
    if (cual === "oido") navigator.serviceWorker?.register("servicio.js").catch(e => console.warn(e));
    return m;
  }
  finally {
    if (!--abriendo) vienen.clear();
    pintar();
  }
}

// Espera hasta que el modelo abra. Si algo falla lo dice, y sigue cuando toquen Reintentar o vuelva la red.
export async function asegurar(cual) {
  for (;;) {
    try { return await intentar(cual); }
    catch (e) {
      if (e.clase === "no_esta") throw e;
      console.error(e);
      fallas.set(cual, FALLAS[e.clase] || FALLAS.otra);
      pintar();
      await new Promise(listo => {
        $("reintentar").addEventListener("click", listo, { once: true });
        if (e.clase === "sin_red") addEventListener("online", listo, { once: true });
      });
      fallas.delete(cual);
    }
  }
}
export const estaGuardado = cual => pedir("guardado", { cual }).catch(() => false);
// Lo que se le avisa a quien paga sus datos. Vacío si el modelo ya está en el equipo. Cuenta también el del lugar y ONNX Runtime,
// que bajan una sola vez para el sonido y la foto
export async function avisoDeBajada(cual, { bytes }) {
  if (await estaGuardado(cual)) return "";
  const { archivos = {} } = cual !== "oido" && await estaGuardado("oido") ? {} : await traer("ort/version.json", {});
  const lugar = await estaGuardado("lugar") ? {} : await traer("lugar.json", {});
  return `La primera vez bajo el modelo, unos\u00a0${Math.round((bytes + (lugar.bytes || 0) + Math.max(0, ...Object.values(archivos))) / 1e6)}\u00a0MB. Después queda guardado.`;
}
