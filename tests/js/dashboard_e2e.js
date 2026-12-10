const { JSDOM } = require("jsdom");
const fs = require("fs");
const file = process.argv[2];
const html = fs.readFileSync(file, "utf-8");
const errors = [];
const dom = new JSDOM(html, { runScripts: "dangerously", pretendToBeVisual: true, url: "file:///dashboard.html",
  beforeParse(w) { w.addEventListener("error", e => errors.push(String(e.error || e.message))); } });
const w = dom.window, d = w.document;
let fails = 0;
const check = (name, ok, extra) => { if (!ok) fails++; console.log((ok ? "OK   " : "FALLA") + " " + name + (extra ? "  -> " + extra : "")); };
const click = el => el.dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
const type = (el, v) => { el.value = v; el.dispatchEvent(new w.Event("input", { bubbles: true })); };

check("sin errores de script al cargar", errors.length === 0, errors.join(" | "));
const navs = [...d.querySelectorAll("button.nav")];
check("menu con vistas", navs.length >= 8, navs.map(b => b.dataset.v).join(","));
check("vista inicial = resumen", d.querySelector("section.view.on").id === "s-resumen");
check("titulo actualizado", d.getElementById("title").textContent === "Resumen");

for (const b of navs) {
  click(b);
  const on = d.querySelectorAll("section.view.on");
  check("navegar a " + b.dataset.v, on.length === 1 && on[0].id === "s-" + b.dataset.v && w.location.hash === "#" + b.dataset.v);
}

click(navs.find(b => b.dataset.v === "hallazgos"));
const total = d.querySelectorAll("#t-find tbody tr").length;
click(d.querySelector('.chip[data-l="AVISO"]'));
const avisos = d.querySelectorAll("#t-find tbody tr").length;
check("filtro por nivel AVISO", avisos > 0 && avisos < total, avisos + " de " + total);
type(d.querySelector('input[data-t="t-find"]'), "retardo");
const rr = d.querySelectorAll("#t-find tbody tr").length;
check("busqueda dentro del filtro", rr > 0 && rr < avisos, String(rr));
click(d.querySelector('.chip[data-l="TODOS"]')); type(d.querySelector('input[data-t="t-find"]'), "");
check("limpiar filtros restaura todo", d.querySelectorAll("#t-find tbody tr").length === total);

click(navs.find(b => b.dataset.v === "tablas"));
check("tabla de inputs con 26 canales", d.querySelectorAll("#t-inputs tbody tr").length === 26);
type(d.querySelector('input[data-t="t-inputs"]'), "sm58");
check("buscar sm58 -> 5 voces", d.querySelectorAll("#t-inputs tbody tr").length === 5);
type(d.querySelector('input[data-t="t-inputs"]'), "");
const th = d.querySelectorAll("#t-inputs th")[0]; click(th); click(d.querySelectorAll("#t-inputs th")[0]);
const first = d.querySelector("#t-inputs tbody tr td").textContent;
check("orden numerico descendente por CH", first === "26", first);
check("contador de filas", d.getElementById("t-inputs-n").textContent === "26 de 26");

click(navs.find(b => b.dataset.v === "equipos"));
check("tabla de equipos con estados", d.querySelectorAll("#t-cat .badge").length > 5);
check("enlaces de fuente seguros", [...d.querySelectorAll("#t-cat a")].every(a => a.rel === "noopener" && a.href.startsWith("https://")));

click(navs.find(b => b.dataset.v === "planta"));
const sps = d.querySelectorAll("#v-planta .sp");
check("planta con 10 cajas clicables", sps.length === 10);
const ext = [...sps].find(g => g.dataset.id === "EXT-L"); click(ext);
const info = d.getElementById("plan-info");
check("clic en EXT-L muestra ficha", !info.hidden && info.textContent.includes("EON510") && info.textContent.includes("verificado"), info.textContent.slice(0, 90));
check("caja resaltada", ext.classList.contains("hl"));
click(d.getElementById("v-planta"));
check("clic fuera cierra la ficha", info.hidden && !ext.classList.contains("hl"));

const inner = d.querySelector("#v-planta .inner");
const t0 = inner.style.transform;
d.querySelector('#v-planta [data-z="in"]').dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
check("boton + cambia el zoom", inner.style.transform !== t0, inner.style.transform);
d.querySelector('#v-planta [data-z="1"]').dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
check("boton 100% restablece", inner.style.transform.includes("scale(1)"), inner.style.transform);

d.getElementById("dark").dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
check("modo oscuro", d.body.classList.contains("dark"));
const ids = [...d.querySelectorAll("[id]")].map(e => e.id), dup = ids.filter((x, i) => ids.indexOf(x) !== i);
check("ids unicos en el documento", dup.length === 0, [...new Set(dup)].join(","));
check("sin recursos externos", !/<script[^>]+src=|<link[^>]+href=|@import/.test(html));
console.log(fails ? "\n" + fails + " FALLOS" : "\nTODO OK");
process.exit(fails ? 1 : 0);
