// Prueba de extremo a extremo del dashboard en un Chromium real (Playwright), incluido el visor 3D con WebGL.
//   python -m audiodesign dashboard proyectos/amplificacion_rukakura/amplificacion_rukakura.json -o salida
//   node tests/js/dashboard_e2e.mjs salida/dashboard.html
import { chromium } from "../../tools/video/node_modules/playwright-core/index.mjs";
import { pathToFileURL } from "node:url";
import path from "node:path";

const file = path.resolve(process.argv[2]);
const url = pathToFileURL(file).href;
const browser = await chromium.launch({ headless: true, args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
let fails = 0;
const check = (name, ok, extra) => { if (!ok) fails++; console.log((ok ? "OK   " : "FALLA") + " " + name + (extra ? "  -> " + extra : "")); };
const open = async (opts = {}) => {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, acceptDownloads: true, ...opts });
  const page = await ctx.newPage();
  page.errors = [];
  page.on("pageerror", (e) => page.errors.push(e.message));
  page.on("console", (m) => { if (m.type() === "error") page.errors.push(m.text()); });
  await page.goto(url);
  return page;
};
const rows = (page, sel) => page.locator(sel + " tbody tr").count();

try {
  const p = await open();
  check("sin errores al cargar", p.errors.length === 0, p.errors.join(" | "));
  const navs = await p.$$eval("button.nav", (b) => b.map((x) => x.dataset.v));
  check("menu con todas las vistas", navs.length >= 10 && navs.includes("recorrido") && navs.includes("informe"), navs.join(","));
  check("vista inicial = resumen", (await p.locator("section.view.on").getAttribute("id")) === "s-resumen" && (await p.textContent("#title")) === "Resumen");

  for (const v of navs) {
    await p.click(`button.nav[data-v="${v}"]`);
    await p.waitForTimeout(v === "recorrido" ? 800 : 60);
    const on = await p.$$eval("section.view.on", (s) => s.map((x) => x.id));
    check("navegar a " + v, on.length === 1 && on[0] === "s-" + v && (await p.evaluate(() => location.hash)) === "#" + v);
  }
  check("sin errores tras recorrer las vistas", p.errors.length === 0, p.errors.join(" | "));

  await p.click('button.nav[data-v="hallazgos"]');
  const total = await rows(p, "#t-find");
  await p.click('.chip[data-l="AVISO"]');
  const avisos = await rows(p, "#t-find");
  check("filtro por nivel AVISO", avisos > 0 && avisos < total, `${avisos} de ${total}`);
  await p.fill('input[data-t="t-find"]', "retardo");
  const rr = await rows(p, "#t-find");
  check("busqueda dentro del filtro", rr > 0 && rr < avisos, String(rr));
  await p.click('.chip[data-l="TODOS"]'); await p.fill('input[data-t="t-find"]', "");
  check("limpiar filtros restaura todo", (await rows(p, "#t-find")) === total);
  await p.fill('input[data-t="t-find"]', "zzzz-no-existe");
  check("estado vacio explicado", (await p.textContent("#t-find")).includes("Ningún hallazgo"));
  await p.fill('input[data-t="t-find"]', "");

  await p.click('button.nav[data-v="tablas"]');
  check("tablas en pestanas: solo una visible", (await p.locator(".tabpanel:not([hidden])").count()) === 1);
  await p.click('.tabs button[data-tab="t-inputs"]');
  check("tabla de inputs con 26 canales", (await rows(p, "#t-inputs")) === 26);
  await p.fill('input[data-t="t-inputs"]', "sm58");
  check("buscar sm58 -> 5 voces", (await rows(p, "#t-inputs")) === 5);
  const [dl] = await Promise.all([p.waitForEvent("download"), p.click('[data-csv="t-inputs"]')]);
  const csv = (await import("node:fs")).readFileSync(await dl.path(), "utf-8");
  check("CSV de lo filtrado", csv.startsWith("\ufeffCH,Fuente") && csv.trim().split(/\r?\n/).length === 6, dl.suggestedFilename());
  await p.fill('input[data-t="t-inputs"]', "");
  await p.click("#t-inputs th >> nth=0"); await p.click("#t-inputs th >> nth=0");
  check("orden numerico descendente por CH", (await p.textContent("#t-inputs tbody tr td")) === "26");
  check("contador de filas", (await p.textContent("#t-inputs-n")) === "26 de 26");
  await p.click('.tabs button[data-tab="t-bom"]');
  check("cambiar de pestana", (await p.locator('.tabpanel[data-panel="t-bom"]').isVisible()) && !(await p.locator('.tabpanel[data-panel="t-inputs"]').isVisible()));

  await p.click('button.nav[data-v="equipos"]');
  check("tabla de equipos con estados", (await p.locator("#t-cat .badge").count()) > 5);
  check("enlaces de fuente seguros", await p.$$eval("#t-cat a", (a) => a.length > 0 && a.every((x) => x.rel === "noopener" && x.href.startsWith("https://"))));

  await p.click('button.nav[data-v="planta"]');
  await p.waitForTimeout(100);
  check("planta con 10 cajas clicables", (await p.locator("#v-planta .sp").count()) === 10);
  await p.locator('#v-planta .sp[data-id="EXT-L"]').dispatchEvent("click");
  const info = await p.textContent("#plan-info");
  check("clic en EXT-L muestra ficha", !(await p.locator("#plan-info").isHidden()) && info.includes("EON510") && info.includes("verificado"), info.slice(0, 80));
  check("caja resaltada", await p.locator('#v-planta .sp[data-id="EXT-L"].hl').count() === 1);
  const t0 = await p.getAttribute("#v-planta .inner", "style");
  await p.click('#v-planta [data-z="in"]');
  check("boton + cambia el zoom", (await p.getAttribute("#v-planta .inner", "style")) !== t0);
  await p.click('#v-planta [data-z="1"]');
  check("boton 100% restablece", (await p.getAttribute("#v-planta .inner", "style")).includes("scale(1)"));

  check("los botones de zoom no cierran la ficha", await p.locator("#plan-info").isVisible());
  await p.mouse.click(700, 700);
  check("clic fuera cierra la ficha", (await p.locator("#plan-info").isHidden()) && (await p.locator('#v-planta .sp.hl').count()) === 0);
  await p.locator('#v-planta .sp[data-id="EXT-L"]').dispatchEvent("click");
  // de la planta al visor 3D con la caja ya seleccionada
  await p.click('#plan-info [data-3d]');
  await p.waitForTimeout(1500);
  check("'Ver en 3D' abre el recorrido con la ficha de EXT-L", (await p.locator("section.view.on").getAttribute("id")) === "s-recorrido" && (await p.textContent(".t3-card")).includes("EXT-L"));

  // visor 3D
  await p.click('button.nav[data-v="recorrido"]');
  await p.waitForTimeout(800);
  const stageShot = await p.locator(".t3-stage").screenshot();
  check("el visor 3D dibuja la escena (no esta en blanco)", stageShot.length > 30000, `${stageShot.length} bytes`);
  await p.click('.t3-chip:has-text("Consola FOH")');
  await p.waitForTimeout(1800);
  await p.click(".t3-x").catch(() => {});
  check("vista predefinida: se mueve la camara y se puede cerrar la ficha", (await p.locator(".t3-card").isHidden()));
  // clic sobre un equipo del propio lienzo: se centra la camara y se acierta el objeto en el centro
  await p.click('.t3-chip[data-key="MAIN-L"]');
  await p.waitForTimeout(2000);
  await p.click(".t3-x").catch(() => {});
  const box = await p.locator(".t3-gl canvas").boundingBox();
  await p.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
  await p.waitForTimeout(300);
  check("clic en el equipo del lienzo abre su ficha", !(await p.locator(".t3-card").isHidden()) && (await p.textContent(".t3-card")).includes("MAIN-L"), (await p.textContent(".t3-card")).slice(0, 40));
  await p.locator(".t3-chap >> nth=3").click();
  await p.waitForTimeout(1200);
  const cap = await p.textContent(".t3-cap");
  check("recorrido guiado: capitulo con subtitulo y controles", cap.length > 10 && (await p.locator(".t3-stop").isVisible()) && (await p.textContent(".t3-title")).length > 3, cap.slice(0, 50));
  check("el capitulo activo queda marcado", (await p.locator(".t3-chap.on").count()) === 1);
  await p.fill(".t3-slider", "2000").catch(() => {});
  await p.locator(".t3-slider").evaluate((s) => { s.value = "2000"; s.dispatchEvent(new Event("input", { bubbles: true })); });
  await p.waitForTimeout(500);
  check("la barra de tiempo mueve el recorrido", (await p.textContent(".t3-time")).startsWith("0:20"), await p.textContent(".t3-time"));
  await p.click(".t3-stop");
  check("salir del recorrido", (await p.locator(".t3-stop").isHidden()) && (await p.textContent(".t3-cap")) === "");
  await p.locator(".t3-check:has-text('Público') input").uncheck();
  await p.locator(".t3-check:has-text('Etiquetas') input").uncheck();
  await p.waitForTimeout(300);
  check("capas: se pueden ocultar", !(await p.locator(".t3-check:has-text('Público') input").isChecked()));
  check("sin errores en el visor 3D", p.errors.length === 0, p.errors.join(" | "));

  await p.click('button.nav[data-v="informe"]');
  check("informe completo con todas las secciones", (await p.locator(".doc h2").count()) >= 14 && (await p.locator(".doc svg").count()) >= 5);
  await p.click('.tocb[data-doc="doc-bom"]');
  await p.waitForTimeout(2500);
  const bomTop = await p.evaluate(() => Math.round(document.getElementById("doc-bom").getBoundingClientRect().top));
  check("el indice del informe desplaza hasta la seccion", bomTop > 0 && bomTop < 300, String(bomTop));
  check("el indice marca la seccion que se esta leyendo", (await p.textContent(".tocb.on")) === "BOM", await p.textContent(".tocb.on"));

  await p.keyboard.press("Control+k");
  await p.keyboard.type("sm58");
  await p.waitForTimeout(150);
  check("busqueda global ofrece resultados", (await p.locator(".gs-item").count()) > 1);
  await p.keyboard.press("Enter");
  await p.waitForTimeout(150);
  check("la busqueda global lleva a la tabla filtrada", (await p.locator("section.view.on").getAttribute("id")) === "s-tablas" && (await rows(p, "#t-inputs")) === 5);

  await p.click("#dark");
  check("modo oscuro", await p.evaluate(() => document.body.classList.contains("dark")) && (await p.textContent("#dark")).includes("Modo claro"));
  const ids = await p.$$eval("[id]", (e) => e.map((x) => x.id)), dup = ids.filter((x, i) => ids.indexOf(x) !== i);
  check("ids unicos en el documento", dup.length === 0, [...new Set(dup)].join(","));
  await p.emulateMedia({ media: "print" });
  check("impresion: solo la vista actual, sin menu", (await p.evaluate(() => getComputedStyle(document.getElementById("side")).display)) === "none" && (await p.locator("section.view").evaluateAll((s) => s.filter((x) => getComputedStyle(x).display !== "none").length)) === 1);
  check("sin recursos externos", !/<script[^>]+src=|<link[^>]+href=|@import/.test(await p.content()));
  check("sin errores en toda la sesion", p.errors.length === 0, p.errors.join(" | "));
  await p.context().close();

  const m = await open({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });
  check("movil: el menu lateral empieza cerrado", (await m.locator("#side").boundingBox()).x < 0 && await m.locator("#menu").isVisible());
  await m.click("#menu");
  await m.waitForTimeout(350);
  check("movil: el boton de menu abre el panel", (await m.locator("#side").boundingBox()).x >= 0);
  await m.click('button.nav[data-v="hallazgos"]');
  await m.waitForTimeout(350);
  check("movil: al elegir una vista se cierra el panel", (await m.locator("#side").boundingBox()).x < 0 && (await m.textContent("#title")) === "Hallazgos");
  const overflow = await m.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  check("movil: sin desplazamiento horizontal de la pagina", overflow <= 1, String(overflow));
  await m.click("#menu"); await m.click('button.nav[data-v="recorrido"]');
  await m.waitForTimeout(900);
  check("movil: el visor 3D cabe en pantalla", (await m.locator(".t3-stage").boundingBox()).width <= 390);
  check("movil: sin errores", m.errors.length === 0, m.errors.join(" | "));
} finally {
  await browser.close();
}
console.log(fails ? "\n" + fails + " FALLOS" : "\nTODO OK");
process.exit(fails ? 1 : 0);
