"use strict";
import * as THREE from "three";
import { createWorld, createTags, highlight, drawChains, drawLinks, placeTags, camAt, clamp, seg, ease } from "./world3d.js";

const D = JSON.parse(document.getElementById("data").textContent);
const G = D.geo;
const W = 1280, H = 720;

const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setSize(W, H);
renderer.setPixelRatio(1);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
document.getElementById("gl").appendChild(renderer.domElement);

const world = createWorld(G);
const scene = world.scene;
const tags = createTags(world, document.getElementById("labels"));
const cam = new THREE.PerspectiveCamera(50, W / H, 0.1, 400);
const SHOTS = D.shots;

const RENDER = /render/.test(location.hash);
if (RENDER) document.body.classList.add("render");
window.__DURATION = D.duration;
window.__setTime = (t) => {
  t = clamp(t, 0, D.duration - 1e-6);
  const c = camAt(D, t);
  cam.position.set(...c.pos); cam.fov = c.fov; cam.updateProjectionMatrix(); cam.lookAt(new THREE.Vector3(...c.look)); cam.updateMatrixWorld(true);
  const shot = SHOTS[c.shot.shot ?? c.shot] || SHOTS[c.cur.shot];
  const active = SHOTS[c.k > 0.5 ? c.nxt.shot : c.cur.shot];
  const keys = new Set(active.res || []);
  const nearKeys = new Set(keys.size ? keys : (active.etq || []));
  if (nearKeys.size === 0) nearKeys.add("*");
  highlight(world, [...keys], t);
  drawChains(world, t, c.k > 0.5 ? c.nxt.shot : c.cur.shot, D.chainStart);
  drawLinks(world, t, D.linkStart);
  placeTags(tags, nearKeys, cam, { w: W, h: H });
  // fundido de cada plano para que no haya saltos
  const sceneIdx = D.scenes.findIndex((s, i) => t >= s.t0 && (i === D.scenes.length - 1 || t < D.scenes[i + 1].t0));
  const s = D.scenes[sceneIdx];
  document.getElementById("ttl").textContent = s.title || "";
  document.getElementById("step").textContent = s.kind === "title" ? "" : `${sceneIdx} / ${D.scenes.length - 1}`;
  document.getElementById("stage").classList.toggle("title", s.kind === "title");
  const lt = t - s.t0;
  const caps = s.captions || []; let cp = null; caps.forEach((x) => { if (x[0] <= lt) cp = x; });
  const cap = document.getElementById("cap");
  cap.textContent = cp ? cp[1] : ""; cap.style.opacity = cp ? String(ease(seg(lt - cp[0], 0, 0.35))) : "0";
  document.querySelector("#prog i").style.width = (100 * t / D.duration).toFixed(2) + "%";
  const gl = document.getElementById("gl"); const afterCover = sceneIdx > 0 && D.scenes[sceneIdx - 1].kind === "title"; gl.style.opacity = s.kind === "title" ? "0" : String(afterCover ? seg(lt, 0, 0.8) : 1);
  document.getElementById("tl") && (document.getElementById("tl").textContent = `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, "0")} / ${Math.floor(D.duration / 60)}:${String(Math.floor(D.duration % 60)).padStart(2, "0")}`);
  renderer.render(scene, cam);
};
window.__ready = true;
if (!RENDER) {
  const sl = document.getElementById("slider"), btn = document.getElementById("play");
  const fit = () => { document.getElementById("stage").style.transform = `scale(${Math.min(innerWidth / 1280, (innerHeight - 46) / 720)})`; }; addEventListener("resize", fit); fit();
  sl.max = String(Math.round(D.duration * 100)); let cur = 0, playing = false, last = null;
  const tick = (ts) => { if (playing) { if (last != null) cur += (ts - last) / 1000; last = ts; if (cur >= D.duration) { cur = D.duration - 0.001; playing = false; btn.textContent = "Reproducir"; } window.__setTime(cur); } else last = null; requestAnimationFrame(tick); };
  btn.onclick = () => { if (cur >= D.duration - 0.01) cur = 0; playing = !playing; btn.textContent = playing ? "Pausa" : "Reproducir"; };
  sl.oninput = () => { cur = +sl.value / 100; window.__setTime(cur); };
  requestAnimationFrame(tick);
}
window.__setTime(0);
