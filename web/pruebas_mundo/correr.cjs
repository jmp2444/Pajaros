// Pruebas de la página mundial en Chrome sin ventana. Antes: npm install y python falsos.py (una sola vez).
//   node correr.cjs                     las de Chrome con el servidor de prueba
//   node correr.cjs todo                todas, con las que piden algo más: otros, memoria y fotoreal
//   node correr.cjs oido                las que hay que repetir cuando cambia el modelo de sonido
//   node correr.cjs ojo                 lo mismo con el de fotos. También valen calibracion y fichas_csv
//   node correr.cjs paridad estados     solo esas
//   NAVEGADOR=msedge node correr.cjs    en Edge
//   RUTA=?motor=ligero SIN_GPU=1 node correr.cjs    sin tocar la tarjeta gráfica y con menos memoria, como en un celular
//   node correr.cjs servidor            con mundo/servidor.py en vez del servidor de prueba
//   node correr.cjs otros memoria       en Firefox y WebKit, y cuánta memoria pide en un equipo justo
//   node correr.cjs fotoreal            la red de fotos de verdad, con falsos.py real
//   node correr.cjs ajuste              120 cantos y fotos de verdad contra el motor de Python; pide data/
// Deja las capturas en capturas/ y los números en salidas/.
const { cuentas } = require("./comun.cjs");
const TANDAS = ["cuenta", "paridad", "tiempos", "estados", "microfono", "largo", "lugar", "fichas", "foto", "lista", "completo", "servidor", "red", "versiones", "carreras", "hilos", "accesible"];
const GRUPOS = { todo: [...TANDAS, "otros", "memoria", "fotoreal"], oido: ["paridad", "estados", "largo", "microfono", "tiempos", "memoria", "otros", "servidor", "red", "versiones", "carreras"], ojo: ["foto", "fotoreal", "memoria", "servidor"],
  calibracion: ["cuenta", "paridad", "estados", "servidor"], fichas_csv: ["fichas", "lista", "red"] };
(async () => {
  const pide = process.argv.slice(2).flatMap(x => GRUPOS[x] || x);
  for (const t of pide.length ? pide : TANDAS) {
    console.log(`\n${t}`);
    try { await require(`./p_${t}.cjs`)(); }
    catch (e) { console.log(`  FALLA ${t} se cayó: ${e.stack}`); process.exitCode = 1; }
  }
  const { bien, mal } = cuentas();
  console.log(`\n${bien} bien, ${mal} mal`);
  process.exit(mal ? 1 : process.exitCode);                  // si una se cayó, cierra también el navegador que dejó abierto
})();
