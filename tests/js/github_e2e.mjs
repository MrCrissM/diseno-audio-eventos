// Prueba de la web publicada: el boton Editar pide identificarse como propietario del repositorio (GitHub, simulado) y envia los cambios.
//   node tests/js/github_e2e.mjs <ruta o URL de index.html>
import { chromium } from "../../tools/video/node_modules/playwright-core/index.mjs";
import { pathToFileURL } from "node:url";

const arg = process.argv[2];
const url = /^https?:|^file:/.test(arg) ? arg : pathToFileURL(arg).href;
const browser = await chromium.launch({ headless: true });
let fails = 0;
const check = (name, ok, extra) => { if (!ok) fails++; console.log((ok ? "OK   " : "FALLA") + " " + name + (extra ? "  -> " + extra : "")); };
const p = await (await browser.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
const errors = [];
p.on("pageerror", (e) => errors.push(e.message));
p.on("console", (m) => { if (m.type() === "error" && !/Failed to load resource|net::/.test(m.text())) errors.push(m.text()); });

let login = "otra-persona", canPush = true, puts = [], putStatus = 201;
const cors = { "access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "GET,PUT,OPTIONS", "content-type": "application/json" };
await p.route("https://api.github.com/**", async (route) => {
  const req = route.request(), u = new URL(req.url());
  if (req.method() === "OPTIONS") return route.fulfill({ status: 204, headers: cors });
  if (u.pathname === "/user") return route.fulfill({ status: 200, headers: cors, body: JSON.stringify({ login }) });
  if (/^\/repos\/[^/]+\/[^/]+$/.test(u.pathname)) return route.fulfill({ status: 200, headers: cors, body: JSON.stringify({ permissions: { push: canPush } }) });
  if (req.method() === "PUT" && u.pathname.includes("/contents/.ediciones/")) {
    puts.push({ path: u.pathname, body: JSON.parse(req.postData()), auth: req.headers()["authorization"] });
    return route.fulfill({ status: putStatus, headers: cors, body: JSON.stringify(putStatus === 201 ? { content: {} } : { message: "Bad credentials" }) });
  }
  return route.fulfill({ status: 404, headers: cors, body: "{}" });
});

try {
  await p.goto(url);
  await p.waitForSelector("#gs");
  check("un visitante no ve ningun boton Editar ni herramientas de edicion", (await p.isHidden("#edt")) && (await p.isHidden("#logout")) && (await p.isHidden('button.nav[data-v="proyecto"]')) && !(await p.evaluate(() => document.body.classList.contains("edit"))));
  await p.goto(url + "?admin");
  await p.waitForSelector("#edt");
  check("el propietario abre la web con ?admin y aparece el boton Editar, sin errores", (await p.isVisible("#edt")) && errors.length === 0, errors.join(" | "));
  await p.click("#edt");
  await p.waitForSelector("dialog#dlg[open]");
  check("Editar pide identificarse como administrador", (await p.textContent("dialog#dlg h3")).includes("administrador"));

  await p.fill("dialog#dlg input[type=password]", "ghp_token_de_otra_persona");
  await p.click("dialog#dlg button:has-text('Entrar')");
  await p.waitForSelector("dialog#dlg .derr:not([hidden])");
  check("otra cuenta de GitHub no puede entrar", (await p.textContent("dialog#dlg .derr")).includes("Solo el propietario") && !(await p.evaluate(() => document.body.classList.contains("edit"))), await p.textContent("dialog#dlg .derr"));

  login = "MrCrissM"; canPush = false;
  await p.click("dialog#dlg button:has-text('Entrar')");
  await p.waitForFunction(() => /no escribir|permiso/i.test(document.querySelector("dialog#dlg .derr")?.textContent || ""));
  check("un token sin permiso de escritura se rechaza", true);

  canPush = true;
  await p.click("dialog#dlg button:has-text('Entrar')");
  await p.waitForFunction(() => document.body.classList.contains("edit"));
  check("el propietario entra y se activa la edicion", (await p.isVisible("#logout")) && (await p.isVisible('button.nav[data-v="proyecto"]')) && (await p.isHidden("#undo")));

  await p.dblclick('[data-tx="panel.capacidad"]');
  await p.fill("dialog#dlg input[type=text]", "Capacidad del sistema");
  await p.click("dialog#dlg button:has-text('Aplicar')");
  await p.click('button.nav[data-v="proyecto"]');
  const aud = p.locator('input[data-path=\'["recinto","audiencia"]\']');
  await aud.fill("1500"); await aud.press("Tab");
  check("los cambios se acumulan antes de enviarlos", (await p.textContent("#edbar")).includes("2 cambios"));
  await p.click("#ed-save");
  await p.waitForFunction(() => /Enviado a GitHub/.test(document.querySelector("#toast")?.textContent || ""));
  check("guardar envia un lote de cambios a .ediciones/ del repositorio", puts.length === 1 && /\/contents\/\.ediciones\/\d+-\w+\.json$/.test(puts[0].path) && puts[0].auth === "Bearer ghp_token_de_otra_persona", JSON.stringify(puts.map((x) => x.path)));
  const sent = JSON.parse(Buffer.from(puts[0].body.content, "base64").toString("utf-8"));
  check("el lote lleva el texto y el dato cambiados", sent.ops.some((o) => o.op === "texto" && o.key === "panel.capacidad" && o.value === "Capacidad del sistema") && sent.ops.some((o) => o.op === "set" && o.path.join(".") === "recinto.audiencia" && o.value === 1500), JSON.stringify(sent));
  check("la barra de cambios se limpia tras enviar", await p.isHidden("#edbar"));

  putStatus = 401;
  await p.click('button.nav[data-v="resumen"]');
  await p.dblclick('[data-tx="panel.sistema"]');
  await p.fill("dialog#dlg input[type=text]", "Sistema");
  await p.click("dialog#dlg button:has-text('Aplicar')");
  await p.click("#ed-save");
  await p.waitForFunction(() => /no acept/i.test(document.querySelector("#toast")?.textContent || ""));
  check("si GitHub rechaza el token se cierra la sesion de administrador", (await p.evaluate(() => !sessionStorage.getItem("ed.gh"))));
  await p.goto(url); await p.waitForSelector("#gs");
  check("tras cerrar la sesion el boton vuelve a esconderse", (await p.isHidden("#edt")) && !(await p.evaluate(() => document.body.classList.contains("edit"))));
  check("sin errores de JavaScript en toda la sesion", errors.length === 0, errors.join(" | "));
} finally {
  await browser.close();
}
console.log(fails ? "\n" + fails + " FALLOS" : "\nTODO OK");
process.exit(fails ? 1 : 0);
