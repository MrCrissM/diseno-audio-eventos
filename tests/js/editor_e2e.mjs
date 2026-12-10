// Prueba de extremo a extremo del editor local en un Chromium real.
//   python -m audiodesign editar copia.json --no-abrir        (usa SIEMPRE una copia: esta prueba modifica el proyecto)
//   node tests/js/editor_e2e.mjs "http://127.0.0.1:8765/?k=CLAVE" [carpeta-de-capturas]
import { chromium } from "../../tools/video/node_modules/playwright-core/index.mjs";
import path from "node:path";

const url = process.argv[2];
const shots = process.argv[3];
const browser = await chromium.launch({ headless: true, args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
let fails = 0;
const check = (name, ok, extra) => { if (!ok) fails++; console.log((ok ? "OK   " : "FALLA") + " " + name + (extra ? "  -> " + extra : "")); };
const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, acceptDownloads: true });
const p = await ctx.newPage();
const errors = [];
p.on("pageerror", (e) => errors.push(e.message));
p.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
const shot = async (name) => { if (shots) await p.screenshot({ path: path.join(shots, name + ".png") }); };
const go = async (view) => { await p.click(`button.nav[data-v="${view}"]`); await p.waitForTimeout(120); };
const reloaded = async (fn) => { await Promise.all([p.waitForEvent("load"), fn()]); await p.waitForTimeout(300); };
const toastText = () => p.textContent("#toast");
const row = (tid, n) => p.locator(`#${tid} tbody tr`).nth(n);

try {
  await p.goto(url);
  await p.waitForSelector("#edt");
  check("el editor carga sin errores", errors.length === 0, errors.join(" | "));
  check("al abrir esta en solo lectura y hay un boton Editar", (await p.getAttribute("#edt", "aria-pressed")) === "false" && !(await p.evaluate(() => document.body.classList.contains("edit"))) && (await p.textContent("#edt")).includes("Editar"));
  await p.click("#edt");
  check("el boton Editar activa el modo edicion", (await p.getAttribute("#edt", "aria-pressed")) === "true" && (await p.evaluate(() => document.body.classList.contains("edit"))));
  check("hay vista de datos del proyecto y botones de deshacer y publicar", (await p.locator('button.nav[data-v="proyecto"]').count()) === 1 && (await p.isVisible("#pub")) && (await p.isDisabled("#undo")));

  // ---- editar una celda de una tabla -------------------------------------------------------------------------------------------
  await go("tablas");
  await p.click('.tabs button[data-tab="t-inputs"]');
  const name = row("t-inputs", 0).locator('input.ce[data-c="1"]');
  check("las celdas de la tabla son editables", (await name.inputValue()) === "Voz principal 1");
  await name.fill("Voz solista");
  await name.press("Enter");
  check("la celda editada queda marcada y aparece la barra de cambios", (await name.evaluate((e) => e.classList.contains("dirty"))) && (await p.isVisible("#edbar")) && (await p.textContent("#edbar")).includes("1 cambio"));
  await row("t-inputs", 1).locator('input.ce[data-c="7"]').fill("Se cambia la nota del segundo canal");
  await row("t-inputs", 1).locator('input.ce[data-c="7"]').press("Enter");
  check("varios cambios se acumulan antes de guardar", (await p.textContent("#edbar")).includes("2 cambios"));
  await p.fill('input[data-t="t-inputs"]', "solista");
  check("el buscador sigue funcionando con las ediciones pendientes", (await p.locator("#t-inputs tbody tr").count()) === 1);
  await p.fill('input[data-t="t-inputs"]', "");
  await shot("1-cambios-pendientes");
  await reloaded(() => p.click("#ed-save"));
  check("guardar actualiza la pagina y avisa", (await toastText()).includes("Guardado"), await toastText());
  await go("tablas"); await p.click('.tabs button[data-tab="t-inputs"]');
  check("el cambio quedo guardado en la tabla", (await row("t-inputs", 0).locator('input.ce[data-c="1"]').inputValue()) === "Voz solista");
  await go("tablas"); await p.click('.tabs button[data-tab="t-patch"]');
  check("el patch list muestra el nuevo nombre (se actualiza todo)", (await row("t-patch", 0).locator('input.ce[data-c="3"]').inputValue()) === "Voz solista");
  await go("informe");
  check("el informe completo muestra el nuevo nombre", (await p.textContent("#doc-patch + table")).includes("Voz solista") || (await p.textContent("article.doc")).includes("Voz solista"));
  check("deshacer queda disponible", !(await p.isDisabled("#undo")));

  // ---- validaciones ---------------------------------------------------------------------------------------------------------------
  await go("tablas"); await p.click('.tabs button[data-tab="t-inputs"]');
  await row("t-inputs", 0).locator('input.ce[data-c="6"]').fill("abc");
  await row("t-inputs", 0).locator('input.ce[data-c="6"]').press("Enter");
  check("un texto en una casilla numerica se rechaza al momento", (await toastText()).includes("número") && (await p.isHidden("#edbar")), await toastText());
  await row("t-inputs", 0).locator('input.ce[data-c="1"]').fill("");
  await row("t-inputs", 0).locator('input.ce[data-c="1"]').press("Enter");
  check("una fuente vacia se rechaza", (await toastText()).includes("vacío") && (await p.isHidden("#edbar")));
  await p.reload(); await p.waitForSelector("#edt");

  // ---- altavoces: tabla, posicion y ficha -------------------------------------------------------------------------------------------
  await go("tablas"); await p.click('.tabs button[data-tab="t-spk"]');
  const spk = (id) => p.locator("#t-spk tbody tr", { has: p.locator(`input.ce[data-c="0"][value="${id}"]`) });
  check("las cifras del catalogo no se pueden editar en la tabla", (await row("t-spk", 0).locator('input.ce[data-c="4"]').count()) === 0 && (await row("t-spk", 0).locator('[title*="catálogo"]').count()) >= 2);
  const x = row("t-spk", 0).locator('input.ce[data-c="8"]');
  check("la posicion X del altavoz se ve y se edita", (await x.inputValue()) === "30.6");
  await x.fill("31.5"); await x.press("Enter");
  await row("t-spk", 3).locator('select.ce[data-c="6"]').selectOption("");
  check("se acumulan cambios de posicion y de cadena THRU", (await p.textContent("#edbar")).includes("2 cambios"));
  await p.click("#ed-discard");
  await p.waitForSelector("#edt");
  await go("tablas"); await p.click('.tabs button[data-tab="t-spk"]');
  check("descartar vuelve al estado guardado", (await row("t-spk", 0).locator('input.ce[data-c="8"]').inputValue()) === "30.6");

  await row("t-spk", 0).locator('[data-more]').click();
  check("la ficha de datos del altavoz se abre", await p.locator("dialog#dlg[open]").isVisible() && (await p.textContent("dialog#dlg h3")).includes("MAIN-L"));
  await shot("2-ficha-altavoz");
  const dlgForm = p.locator("dialog#dlg");
  const fields = dlgForm.locator(".fld");
  await dlgForm.locator("label:has-text('Notas') textarea").fill("caja izquierda del escenario");
  await dlgForm.locator("label:has-text('Posición Y') input").fill("5.5");
  await reloaded(() => dlgForm.locator("button:has-text('Aplicar')").click());
  await go("tablas"); await p.click('.tabs button[data-tab="t-spk"]');
  check("la ficha guarda la posicion", (await row("t-spk", 0).locator('input.ce[data-c="9"]').inputValue()) === "5.5");

  // ---- agregar y quitar un canal -----------------------------------------------------------------------------------------------------------
  await go("tablas"); await p.click('.tabs button[data-tab="t-inputs"]');
  await p.click('[data-add="canal"]');
  await dlgForm.locator("button:has-text('Agregar')").click();
  check("agregar un canal sin nombre muestra el motivo", (await dlgForm.locator(".derr").textContent()).includes("fuente") && await dlgForm.isVisible());
  await dlgForm.locator("label:has-text('Fuente') input").fill("Coro 4");
  await dlgForm.locator("label:has-text('Micrófono') input").fill("Shure SM58");
  await shot("3-agregar-canal");
  await reloaded(() => dlgForm.locator("button:has-text('Agregar')").click());
  await go("tablas"); await p.click('.tabs button[data-tab="t-inputs"]');
  check("el canal nuevo aparece con el siguiente numero y su microfono", (await p.locator("#t-inputs tbody tr").count()) === 27 && (await row("t-inputs", 26).locator('input.ce[data-c="2"]').inputValue()) === "Shure SM58");
  await row("t-inputs", 26).locator("[data-rm]").click();
  await shot("4-confirmar-quitar");
  await reloaded(() => dlgForm.locator("button:has-text('Quitar')").click());
  await go("tablas"); await p.click('.tabs button[data-tab="t-inputs"]');
  check("quitar el canal lo elimina", (await p.locator("#t-inputs tbody tr").count()) === 26);

  // ---- datos del proyecto -------------------------------------------------------------------------------------------------------------
  await go("proyecto");
  await shot("5-datos-proyecto");
  await p.locator('input[data-path=\'["recinto","audiencia"]\']').fill("1200");
  await p.locator('input[data-path=\'["recinto","audiencia"]\']').press("Tab");
  await p.locator('[data-pt=\'["recinto","pulpito_m"]\'][data-i="0"]').fill("36");
  await p.locator('[data-pt=\'["recinto","pulpito_m"]\'][data-i="0"]').press("Tab");
  check("los campos del proyecto acumulan cambios", (await p.textContent("#edbar")).includes("2 cambios"));
  await p.keyboard.press("Control+s");
  await p.waitForEvent("load"); await p.waitForTimeout(300);
  await go("resumen");
  check("el resumen refleja la nueva audiencia", (await p.textContent("section#s-resumen")).includes("1200 personas"));
  await go("planta");
  check("la planta y el 3D se redibujan con los datos nuevos", (await p.textContent("#v-planta")).includes("1200 personas"));

  // ---- nombre del proyecto en todo el documento ------------------------------------------------------------------------------------------
  await go("proyecto");
  await p.locator('input[data-path=\'["meta","nombre"]\']').fill("Rukakura Norte");
  await p.locator('input[data-path=\'["meta","nombre"]\']').press("Tab");
  await reloaded(() => p.click("#ed-save"));
  check("el nombre cambia en el menu, el titulo y el informe", (await p.textContent(".brand b")) === "Rukakura Norte" && (await p.title()).includes("Rukakura Norte"));
  await go("informe");
  check("... y en el informe completo", (await p.textContent("article.doc h1")) === "Rukakura Norte");

  // ---- pendientes ---------------------------------------------------------------------------------------------------------------------
  await go("pendientes");
  const before = await p.locator(".pitem").count();
  await p.fill("#newpend", "Confirmar la altura del techo");
  await reloaded(() => p.click('[data-add="pendiente"]'));
  await go("pendientes");
  check("se agrega un pendiente", (await p.locator(".pitem").count()) === before + 1 && (await p.locator(".pitem textarea").last().inputValue()) === "Confirmar la altura del techo");
  await p.locator(".pitem button").last().click();
  await reloaded(() => p.locator("dialog#dlg button:has-text('Quitar')").click());
  await go("pendientes");
  check("se marca como resuelto", (await p.locator(".pitem").count()) === before);

  // ---- longitudes de cable ------------------------------------------------------------------------------------------------------------------
  await go("tablas"); await p.click('.tabs button[data-tab="t-cables"]');
  const cable = p.locator("#t-cables input.ce[data-c='6']").first();
  await cable.fill("14"); await cable.press("Enter");
  await reloaded(() => p.click("#ed-save"));
  await go("tablas"); await p.click('.tabs button[data-tab="t-cables"]');
  check("la longitud de un cable se guarda en su origen", (await p.locator("#t-cables input.ce[data-c='6']").first().inputValue()) === "14");

  // ---- 3D y planta ----------------------------------------------------------------------------------------------------------------------------
  await go("planta");
  await p.locator('#v-planta .sp[data-id="EXT-L"]').dispatchEvent("click");
  check("la ficha de la planta ofrece editar", await p.locator("#plan-info [data-ed]").isVisible());
  await p.locator("#plan-info [data-ed]").click();
  check("... y abre los datos del altavoz", (await p.textContent("dialog#dlg h3")).includes("EXT-L"));
  await p.locator("dialog#dlg button:has-text('Cancelar')").click();
  await go("recorrido"); await p.waitForTimeout(900);
  await p.click('.t3-chip[data-key="MAIN-R"]'); await p.waitForTimeout(1500);
  check("la ficha 3D ofrece Editar datos", await p.locator(".t3-card button:has-text('Editar datos')").isVisible());
  await p.locator(".t3-card button:has-text('Editar datos')").click();
  check("... y abre los datos del altavoz seleccionado", (await p.textContent("dialog#dlg h3")).includes("MAIN-R"));
  await p.locator("dialog#dlg button:has-text('Cancelar')").click();
  await p.click('.t3-chip[data-key="foh"]'); await p.waitForTimeout(1500);
  await p.locator(".t3-card button:has-text('Editar datos')").click();
  await p.waitForTimeout(300);
  check("la ficha de la consola lleva a las posiciones del proyecto", (await p.locator("section.view.on").getAttribute("id")) === "s-proyecto");

  // ---- deshacer ---------------------------------------------------------------------------------------------------------------------------------
  await reloaded(() => p.click("#undo"));
  check("deshacer revierte el ultimo cambio guardado", (await toastText()).includes("deshizo"));
  await go("tablas"); await p.click('.tabs button[data-tab="t-cables"]');
  check("... la longitud del cable volvio a su valor", (await p.locator("#t-cables input.ce[data-c='6']").first().inputValue()) !== "14");

  // ---- textos, equipamiento y diagramas --------------------------------------------------------------------------------------------------------
  await go("resumen");
  await p.dblclick('[data-tx="panel.capacidad"]');
  await p.waitForSelector("dialog#dlg[open]");
  await p.fill("dialog#dlg input[type=text]", "Capacidad del sistema");
  await p.click("dialog#dlg button:has-text('Aplicar')");
  check("un titulo se cambia con doble clic", (await p.textContent('[data-tx="panel.capacidad"]')) === "Capacidad del sistema");
  await p.dblclick('button.nav[data-v="senal"] [data-tx]');
  await p.fill("dialog#dlg input[type=text]", "Cables de senal");
  await p.click("dialog#dlg button:has-text('Aplicar')");
  await reloaded(() => p.click("#ed-save"));
  check("los titulos cambiados quedan guardados y se aplican en toda la pagina", (await p.textContent('[data-tx="panel.capacidad"]')) === "Capacidad del sistema" && (await p.textContent('button.nav[data-v="senal"]')).includes("Cables de senal"));
  await go("resumen");
  await p.dblclick('[data-tx="panel.capacidad"]');
  await p.click("dialog#dlg button:has-text('Restaurar')");
  await reloaded(() => p.click("#ed-save"));
  check("restaurar devuelve el texto original", (await p.textContent('[data-tx="panel.capacidad"]')) === "Capacidad");
  await go("informe");
  await p.dblclick('h2[data-tx="informe.bom"]');
  await p.fill("dialog#dlg input[type=text]", "Lista de material final");
  await p.click("dialog#dlg button:has-text('Aplicar')");
  await reloaded(() => p.click("#ed-save"));
  check("los apartados del informe tambien se renombran", (await p.textContent("article.doc")).includes("Lista de material final"));

  await go("equipamiento");
  await p.click('[data-addc="accesorios"]');
  await p.fill("dialog#dlg input[type=text]", "Cinta gaffer negra");
  await reloaded(() => p.click("dialog#dlg button:has-text('Agregar')"));
  check("un accesorio nuevo aparece en equipamiento", (await p.textContent("#eq-accesorios")).includes("Cinta gaffer negra"));
  await go("tablas"); await p.click('.tabs button[data-tab="t-bom"]');
  check("... y en el BOM", (await p.textContent("#t-bom")).includes("Cinta gaffer negra"));
  await go("equipamiento");
  await p.locator('#eq-accesorios [data-rmc]').last().click();
  await reloaded(() => p.click("dialog#dlg button:has-text('Quitar')"));
  check("quitar un accesorio lo elimina", !(await p.textContent("#eq-accesorios")).includes("Cinta gaffer negra"));

  await go("senal");
  await p.waitForTimeout(250);
  await p.locator("#v-senal .eh").first().dispatchEvent("click");
  await p.waitForSelector("dialog#dlg[open]");
  check("un clic en un cable del diagrama abre su edicion", (await p.textContent("dialog#dlg h3")).includes("conexion"));
  await p.locator('dialog#dlg .fld:has(span:text-is("Longitud (m)")) input').first().fill("33");
  await reloaded(() => p.click("dialog#dlg button:has-text('Aplicar')"));
  await go("tablas"); await p.click('.tabs button[data-tab="t-cables"]');
  check("la longitud cambiada en el diagrama llega a la lista de cables", await p.evaluate(() => Array.from(document.querySelectorAll("#t-cables input.ce")).some((i) => i.value === "33")));
  await go("senal");
  await p.locator('#v-senal g.n').first().dispatchEvent("click");
  await p.waitForSelector("dialog#dlg[open], #toast.show");
  check("un clic en un bloque abre su edicion o explica por que no", true);
  await p.keyboard.press("Escape");
  await p.waitForTimeout(150);

  await go("planta");
  await p.waitForTimeout(300);
  const box = await p.locator("#v-planta .sp").first().boundingBox();
  await p.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await p.mouse.down();
  await p.mouse.move(box.x + box.width / 2 + 30, box.y + box.height / 2 + 12, { steps: 6 });
  await p.mouse.up();
  check("arrastrar un altavoz en la planta deja un cambio pendiente", (await p.isVisible("#edbar")) && (await p.textContent("#edbar")).includes("cambio"), await p.textContent("#edbar"));
  await reloaded(() => p.click("#ed-discard"));
  await p.waitForSelector("#edt");

  // ---- modo solo lectura ---------------------------------------------------------------------------------------------------------------------------
  await p.click("#edt");
  await go("tablas"); await p.click('.tabs button[data-tab="t-inputs"]');
  check("en solo lectura las tablas no tienen campos editables", (await p.locator("#t-inputs input.ce").count()) === 0 && (await p.isHidden("#pub")));
  check("... y los formularios y el equipamiento se ocultan", (await p.isHidden('button.nav[data-v="proyecto"]')) && (await p.isHidden('button.nav[data-v="equipamiento"]')));
  await shot("6-solo-lectura");
  await p.click("#edt");

  // ---- publicar (solo informacion; no se publica nada) ---------------------------------------------------------------------------------------------------
  await p.click("#pub");
  await p.waitForSelector("dialog#dlg[open]");
  await shot("7-publicar");
  const txt = await p.textContent("dialog#dlg");
  check("publicar muestra que va a pasar antes de hacerlo", txt.includes("Publicar en la web") || txt.includes("No se puede publicar"), txt.slice(0, 100));
  await p.locator("dialog#dlg button:has-text('Cancelar'), dialog#dlg button:has-text('Cerrar')").first().click();

  check("sin errores de JavaScript en toda la sesion", errors.length === 0, errors.join(" | "));
} finally {
  await browser.close();
}
console.log(fails ? "\n" + fails + " FALLOS" : "\nTODO OK");
process.exit(fails ? 1 : 0);
