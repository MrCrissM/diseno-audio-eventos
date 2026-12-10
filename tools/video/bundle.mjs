import * as esbuild from "esbuild";
import { writeFileSync, mkdirSync, statSync, existsSync, readdirSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const args = {};
const argv = process.argv.slice(2);
for (let i = 0; i < argv.length; i++) if (argv[i].startsWith("--")) args[argv[i].slice(2)] = argv[++i];
const entry = path.resolve(args.entry);
const out = path.resolve(args.out);
mkdirSync(path.dirname(out), { recursive: true });

const srcDir = path.dirname(entry);
const newest = Math.max(...readdirSync(srcDir).filter((f) => f.endsWith(".js")).map((f) => statSync(path.join(srcDir, f)).mtimeMs));
if (existsSync(out) && statSync(out).mtimeMs > newest && !args.force) {
  console.log(`bundle al dia: ${out} (${(statSync(out).size / 1024).toFixed(0)} KB)`);
} else {
  const r = await esbuild.build({
    entryPoints: [entry], bundle: true, format: "iife", platform: "browser", target: "chrome120",
    minify: true, legalComments: "none", write: false, nodePaths: [path.join(here, "node_modules")], logLevel: "error",
  });
  writeFileSync(out, r.outputFiles[0].text);
  console.log(`bundle creado: ${out} (${(statSync(out).size / 1024).toFixed(0)} KB)`);
}
