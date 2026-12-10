import { chromium } from "playwright-core";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { pathToFileURL } from "node:url";
import path from "node:path";

const args = {};
const argv = process.argv.slice(2);
for (let i = 0; i < argv.length; i++) {
  if (argv[i].startsWith("--")) args[argv[i].slice(2)] = argv[i + 1] && !argv[i + 1].startsWith("--") ? argv[++i] : "1";
}
const fps = Number(args.fps) || 30;
const scale = Number(args.scale) || 1;
const html = path.resolve(args.html);

const GL_ARGS = args.gpu
  ? ["--use-angle=d3d11", "--ignore-gpu-blocklist", "--enable-gpu-rasterization"]
  : ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"];
const browser = await chromium.launch({ headless: true, args: args.webgl ? GL_ARGS : [] });
try {
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: scale });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto(pathToFileURL(html).href + "#render");
  await page.waitForFunction(() => window.__ready === true, null, { timeout: 30000 });
  if (args.webgl) {
    const gpu = await page.evaluate(() => {
      const gl = document.createElement("canvas").getContext("webgl2");
      if (!gl || gl.isContextLost()) return null;
      const d = gl.getExtension("WEBGL_debug_renderer_info");
      return d ? gl.getParameter(d.UNMASKED_RENDERER_WEBGL) : "WebGL2";
    });
    if (!gpu) throw new Error("WebGL no esta disponible en este Chromium");
    console.log("WebGL:", gpu);
  }
  const total = await page.evaluate(() => window.__DURATION);
  const setTime = (t) => page.evaluate((x) => window.__setTime(x), t);

  if (args.stills) {
    for (const t of args.stills.split(",").map(Number)) {
      await setTime(t);
      const file = path.join(args.outdir, `fotograma_${String(t).replace(".", "_")}s.png`);
      await page.screenshot({ path: file });
      console.log("fotograma", t, "->", file);
    }
  } else {
    const frames = Math.round(total * fps);
    const ff = spawn(args.ffmpeg, ["-y", "-hide_banner", "-loglevel", "error", "-f", "image2pipe", "-framerate", String(fps), "-i", "-",
      "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2,scale=in_range=full:in_color_matrix=bt601:out_range=limited:out_color_matrix=bt709,format=yuv420p",
      "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
      "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
      "-movflags", "+faststart", args.out], { stdio: ["pipe", "inherit", "pipe"] });
    let ffErr = "";
    ff.stderr.on("data", (d) => (ffErr += d));
    const done = once(ff, "close");
    ff.stdin.on("error", () => {});
    console.log(`duracion ${total.toFixed(1)} s, ${frames} fotogramas a ${fps} fps, escala ${scale}`);
    const t0 = Date.now();
    for (let i = 0; i < frames; i++) {
      await setTime(i / fps);
      const buf = await page.screenshot({ type: "jpeg", quality: 92 });
      if (!ff.stdin.write(buf)) await once(ff.stdin, "drain");
      if ((i + 1) % 60 === 0 || i + 1 === frames) {
        const el = (Date.now() - t0) / 1000;
        console.log(`fotograma ${i + 1}/${frames}  (${((i + 1) / frames * 100).toFixed(0)} %, quedan ~${Math.round(el / (i + 1) * (frames - i - 1))} s)`);
      }
    }
    ff.stdin.end();
    const [code] = await done;
    if (code !== 0) throw new Error("ffmpeg fallo: " + ffErr.slice(-600));
    console.log("video listo:", args.out);
  }
  if (errors.length) console.log("avisos de la pagina:", errors.join(" | "));
} finally {
  await browser.close();
}
