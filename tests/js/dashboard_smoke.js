const { JSDOM } = require("jsdom"); const fs = require("fs");
for (const f of process.argv.slice(2)) {
  const errs = []; const dom = new JSDOM(fs.readFileSync(f, "utf-8"), { runScripts: "dangerously", pretendToBeVisual: true, url: "file:///x.html",
    beforeParse(w) { w.addEventListener("error", e => errs.push(String(e.error || e.message))); } });
  const d = dom.window.document;
  const navs = [...d.querySelectorAll("button.nav")];
  navs.forEach(b => b.dispatchEvent(new dom.window.MouseEvent("click", { bubbles: true })));
  console.log(f.split("/").slice(-2).join("/"), "| vistas:", navs.length, "| errores JS:", errs.length, errs.join(";"));
  if (errs.length) process.exitCode = 1;
}
