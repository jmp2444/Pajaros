// Grabar con un micrófono de mentira que toca un canto. Nunca se abre el micrófono de verdad.
const { ok, lanzar, abrir, foto, respuesta, servir, falso } = require("./comun.cjs");

module.exports = async () => {
  const s = await servir(0, {});
  const b = await lanzar(["--use-fake-device-for-media-stream", `--use-file-for-fake-audio-capture=${falso("microfono.wav")}`]);
  const contexto = { permissions: ["microphone"] };
  for (const ancho of [390, 1280]) {
    const p = await abrir(b, s, { ancho, contexto });
    await p.click("#grabar");
    await p.waitForSelector("#cuenta:not([hidden])");
    await p.waitForTimeout(1600);
    ok(/^Espera \d s$/.test(await p.locator("#grabar").innerText()), `${ancho}: antes de 5 s no deja parar`, await p.locator("#grabar").innerText());
    await p.click("#grabar", { force: true });
    ok(await p.locator("#cuenta").isVisible(), `${ancho}: tocar antes de tiempo no corta la grabación`);
    await p.waitForFunction(() => document.querySelector("#grabar").textContent === "Parar y reconocer", null, { timeout: 8000 });
    await p.waitForTimeout(3500);
    ok(/^0:0[89] de 0:30$/.test((await p.locator("#cuenta").innerText()).trim()), `${ancho}: cuenta visible`, await p.locator("#cuenta").innerText());
    await foto(p, `grabando_${ancho}`, false);
    await p.click("#grabar");
    const t = await respuesta(p);
    ok(/Zonotrichia capensis/.test(t), `${ancho}: graba, para cuando la persona quiere y reconoce`, t.split("\n").filter(Boolean).slice(1, 3).join(", "));
    const dura = await p.evaluate(() => document.querySelector("#audio").duration);
    ok(dura > 7 && dura < 12, `${ancho}: lo grabado se puede oír`, `${dura.toFixed(1)} s`);
    ok(!p.errores.length, `${ancho}: sin errores de la página`, p.errores.join(" | "));
    if (ancho === 390) {                                      // cancelar y el tope de 30 s, una sola vez
      await p.evaluate(() => scrollTo(0, document.querySelector("#grabar").getBoundingClientRect().top + scrollY - 200));
      await p.click("#grabar"); await p.waitForTimeout(1500); await p.click("#cancelar");
      ok(/Graba un canto/.test(await p.locator("#aviso").innerText()) && await p.locator("#cuenta").isHidden(), "cancelar deja todo como al principio");
      await p.click("#grabar");
      await p.waitForSelector("#cuenta:not([hidden])");
      const t0 = Date.now();
      await p.waitForFunction(() => document.querySelector("#cuenta").hidden, null, { timeout: 36000 });
      ok(Math.abs(Date.now() - t0 - 30000) < 2000, "a los 30 s para sola", `${((Date.now() - t0) / 1000).toFixed(1)} s`);
      await respuesta(p);
      ok(await p.locator("#tramos button").count() === 6, "30 s son 6 tramos");
    }
    await p.context().close();
  }
  await b.close();

  // permisos y equipos sin micrófono
  const c = await lanzar();
  for (const ancho of [390, 1280]) for (const [error, dice, nombre] of [["NotAllowedError", /No tengo permiso/, "sin_permiso"], ["NotFoundError", /No encuentro un micrófono/, "sin_microfono"], ["NotReadableError", /ocupado/, "ocupado"]]) {
    const p = await abrir(c, s, { ancho, antes: p => p.addInitScript(e => { navigator.mediaDevices.getUserMedia = async () => { throw new DOMException("no", e); }; }, error) });
    await p.click("#grabar");
    await p.waitForTimeout(300);
    const t = (await p.locator("#aviso").innerText()).replace(/\n/g, " ");
    ok(dice.test(t) && await p.locator("#grabar").isEnabled(), `${ancho}: ${nombre}`, t);
    if (nombre === "sin_permiso") await foto(p, `sin_permiso_${ancho}`, false);
    await p.context().close();
  }
  await c.close(); await s.cerrar();
};
