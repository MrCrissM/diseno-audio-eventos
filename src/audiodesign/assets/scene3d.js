"use strict";
import * as THREE from "three";

const D = JSON.parse(document.getElementById("data").textContent);
const G = D.geo;
const W = 1280, H = 720;
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const seg = (t, a, b) => (b <= a ? (t >= b ? 1 : 0) : clamp((t - a) / (b - a), 0, 1));
const ease = (x) => { x = clamp(x, 0, 1); return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; };
const smooth = (x) => { x = clamp(x, 0, 1); return x * x * (3 - 2 * x); };
const lerp = (a, b, t) => a + (b - a) * t;
const lerp3 = (a, b, t) => [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)];

const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setSize(W, H);
renderer.setPixelRatio(1);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
document.getElementById("gl").appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x0a1020);
scene.fog = new THREE.Fog(0x0a1020, 60, 150);
scene.add(new THREE.HemisphereLight(0xc4d6ff, 0x141b2e, 0.85));
const sun = new THREE.DirectionalLight(0xffffff, 1.25);
sun.position.set(G.sala.ancho * 0.2, 48, G.sala.fondo * 1.2);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, { left: -55, right: 55, top: 40, bottom: -40, near: 1, far: 160 });
sun.target.position.set(G.sala.ancho / 2, 0, G.sala.fondo / 2);
scene.add(sun, sun.target);

const mat = (c, o = {}) => new THREE.MeshStandardMaterial({ color: c, roughness: 0.75, metalness: 0.05, ...o });
const mesh = (geo, m, x, y, z) => { const o = new THREE.Mesh(geo, m); o.position.set(x, y, z); o.castShadow = o.receiveShadow = true; scene.add(o); return o; };
const nodes = {};
const label = (key, text, sub, color = "#e2e8f0") => {
  const el = document.createElement("div");
  el.className = "tag"; el.style.borderColor = color;
  el.innerHTML = `<b>${text}</b>${sub ? `<span>${sub}</span>` : ""}`;
  document.getElementById("labels").appendChild(el);
  return el;
};

// --- sala -------------------------------------------------------------------------------------------------------
const room = G.sala;
mesh(new THREE.PlaneGeometry(room.ancho, room.fondo), mat(0x1e293b, { roughness: 0.95 }), room.ancho / 2, 0, room.fondo / 2).rotation.x = -Math.PI / 2;
const grid = new THREE.GridHelper(Math.max(room.ancho, room.fondo), Math.max(room.ancho, room.fondo) / 5, 0x334155, 0x273449);
grid.position.set(room.ancho / 2, 0.01, room.fondo / 2); grid.scale.set(room.ancho / Math.max(room.ancho, room.fondo), 1, room.fondo / Math.max(room.ancho, room.fondo));
scene.add(grid);
const wallMat = mat(0x16203a, { transparent: true, opacity: 0.55, side: THREE.DoubleSide });
const wall = (w, h, x, y, z, ry) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), wallMat); m.position.set(x, y, z); m.rotation.y = ry; scene.add(m); };
wall(room.ancho, room.alto, room.ancho / 2, room.alto / 2, 0, 0);
wall(room.fondo, room.alto, 0, room.alto / 2, room.fondo / 2, Math.PI / 2);
wall(room.fondo, room.alto, room.ancho, room.alto / 2, room.fondo / 2, Math.PI / 2);
const edge = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(room.ancho, room.alto, room.fondo)), new THREE.LineBasicMaterial({ color: 0x475569 }));
edge.position.set(room.ancho / 2, room.alto / 2, room.fondo / 2); scene.add(edge);

// --- audiencia: puntos sobre el suelo, sin posiciones individuales --------------------------------------------------
if (G.audiencia) {
  const st = G.escenario ? G.escenario.fondo : 0;
  const z0 = st + G.distancia_min_audiencia, z1 = room.fondo - 1.5, n = Math.min(G.audiencia, 1000);
  const dots = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.2, 0.2, 0.18, 8), mat(0x38bdf8, { roughness: 0.9, emissive: 0x0c4a6e, emissiveIntensity: 0.6 }), n);
  const m4 = new THREE.Matrix4(); let k = 0;
  const cols = Math.ceil(Math.sqrt(n * (room.ancho - 4) / (z1 - z0))), rows = Math.ceil(n / cols);
  for (let r = 0; r < rows && k < n; r++) for (let c = 0; c < cols && k < n; c++, k++) {
    m4.setPosition(2 + (room.ancho - 4) * (c + 0.5) / cols, 0.09, z0 + (z1 - z0) * (r + 0.5) / rows); dots.setMatrixAt(k, m4);
  }
  dots.instanceMatrix.needsUpdate = true; dots.castShadow = false; scene.add(dots); nodes.audiencia = dots;
}

// --- escenario, pulpito, musicos ---------------------------------------------------------------------------------
if (G.escenario) {
  const s = G.escenario;
  nodes.escenario = mesh(new THREE.BoxGeometry(s.ancho, s.alto, s.fondo), mat(0xb45309), s.x + s.ancho / 2, s.alto / 2, s.fondo / 2);
  nodes.escenario.userData.base = 0xb45309;
}
if (G.zona_musicos) {
  const z = G.zona_musicos, top = G.escenario ? G.escenario.alto : 0;
  nodes.musicos = new THREE.Group(); scene.add(nodes.musicos);
  const zone = new THREE.Mesh(new THREE.PlaneGeometry(z.ancho, z.fondo), mat(0x16a34a, { transparent: true, opacity: 0.35 }));
  zone.rotation.x = -Math.PI / 2; zone.position.set(z.x + z.ancho / 2, top + 0.02, z.z + z.fondo / 2); nodes.musicos.add(zone);
  const people = G.grupos.reduce((a, g) => a + g.canales, 0);
  const cols = Math.ceil(Math.sqrt(people * z.ancho / z.fondo)), rows = Math.ceil(people / cols);
  let i = 0;
  G.grupos.forEach((g) => {
    for (let c = 0; c < g.canales; c++, i++) {
      const col = i % cols, row = Math.floor(i / cols);
      const body = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.26, 1.3, 10), mat(new THREE.Color(g.color))); body.castShadow = true;
      const head = new THREE.Mesh(new THREE.SphereGeometry(0.2, 12, 10), mat(0xf1d3b8)); head.castShadow = true;
      const px = z.x + z.ancho * (col + 0.5) / cols, pz = z.z + z.fondo * (row + 0.5) / rows;
      body.position.set(px, top + 0.65, pz); head.position.set(px, top + 1.5, pz);
      nodes.musicos.add(body, head);
    }
  });
}
if (G.pulpito) {
  const top = G.escenario ? G.escenario.alto : 0;
  nodes.pulpito = new THREE.Group(); scene.add(nodes.pulpito);
  const base = new THREE.Mesh(new THREE.BoxGeometry(0.9, 1.2, 0.6), mat(0x7c2d12)); base.position.set(G.pulpito[0], top + 0.6, G.pulpito[1]); base.castShadow = true;
  const mic = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.5, 6), mat(0x94a3b8)); mic.position.set(G.pulpito[0], top + 1.45, G.pulpito[1] - 0.05);
  nodes.pulpito.add(base, mic);
}

// --- FOH, stagebox, UPS --------------------------------------------------------------------------------------------
if (G.foh) {
  nodes.foh = new THREE.Group(); scene.add(nodes.foh);
  const desk = new THREE.Mesh(new THREE.BoxGeometry(2.4, 0.9, 1.0), mat(0x0ea5e9)); desk.position.set(G.foh[0], 0.45, G.foh[1]); desk.castShadow = true;
  const top = new THREE.Mesh(new THREE.BoxGeometry(2.2, 0.08, 0.8), mat(0x082f49)); top.position.set(G.foh[0], 0.95, G.foh[1]);
  const table = new THREE.Mesh(new THREE.BoxGeometry(3.4, 0.05, 1.4), mat(0x334155)); table.position.set(G.foh[0], 0.82, G.foh[1]);
  nodes.foh.add(desk, top, table);
}
if (G.escenario) {
  const s = G.escenario, top = s.alto;
  nodes.stagebox = new THREE.Group(); scene.add(nodes.stagebox);
  const sbx = s.x + s.ancho * 0.55, sbz = 0.8;
  const box = new THREE.Mesh(new THREE.BoxGeometry(0.9, 0.5, 0.55), mat(0x6366f1)); box.position.set(sbx, top + 0.25, sbz); box.castShadow = true; nodes.stagebox.add(box);
  if (G.stageboxes.length > 1) { const b2 = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.4, 0.45), mat(0x818cf8)); b2.position.set(sbx - 1.4, top + 0.2, sbz); b2.castShadow = true; nodes.stagebox.add(b2); }
  nodes.ups = new THREE.Group(); scene.add(nodes.ups);
  for (let i = 0; i < Math.max(1, G.ups); i++) {
    const u = new THREE.Mesh(new THREE.BoxGeometry(0.4, 0.55, 0.6), mat(0xca8a04)); u.position.set(s.x + s.ancho - 1.2 - i * 0.7, top + 0.28, 0.9); u.castShadow = true; nodes.ups.add(u);
  }
}

// --- altavoces ---------------------------------------------------------------------------------------------------------
const COLOR = { main: 0xdc2626, sub: 0x1e293b, out_fill: 0xea580c, side_fill: 0xea580c, front_fill: 0xca8a04, delay: 0xea580c, monitor: 0x7c3aed };
const spk = {};
G.altavoces.forEach((s) => {
  const col = COLOR[s.rol] || 0x64748b;
  const grp = new THREE.Group(); grp.position.set(s.x, 0, s.z); scene.add(grp);
  const body = new THREE.Mesh(new THREE.BoxGeometry(s.ancho, s.alto, s.fondo), mat(col)); body.position.y = s.elev + s.alto / 2; body.castShadow = true; body.receiveShadow = true;
  const cone = new THREE.Mesh(new THREE.CircleGeometry(Math.min(s.ancho, s.alto) * 0.34, 20), mat(0x0b1220, { side: THREE.DoubleSide }));
  cone.position.set(0, body.position.y - s.alto * 0.08, s.fondo / 2 + 0.01);
  grp.add(body, cone);
  if (s.elev > 0.9 + (G.escenario ? G.escenario.alto : 0) && s.rol !== "sub") {
    const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.025, s.elev - (G.escenario && s.z < G.escenario.fondo ? G.escenario.alto : 0), 6), mat(0x64748b));
    pole.position.y = (s.elev - (G.escenario && s.z < G.escenario.fondo ? G.escenario.alto : 0)) / 2 + (G.escenario && s.z < G.escenario.fondo ? G.escenario.alto : 0); grp.add(pole);
  }
  spk[s.id] = { grp, body, base: col, data: s, top: s.elev + s.alto };
});
// cadena THRU: lineas que se dibujan de una caja a la siguiente
const chain = [];
G.altavoces.forEach((s) => {
  if (!s.cadena || !spk[s.cadena]) return;
  const a = spk[s.cadena], b = spk[s.id];
  const pa = new THREE.Vector3(a.data.x, a.data.elev + a.data.alto * 0.5, a.data.z + a.data.fondo / 2);
  const pb = new THREE.Vector3(b.data.x, b.data.elev + b.data.alto * 0.5, b.data.z + b.data.fondo / 2);
  const mid = pa.clone().lerp(pb, 0.5); mid.y += 0.9 + pa.distanceTo(pb) * 0.04;
  const curve = new THREE.QuadraticBezierCurve3(pa, mid, pb);
  const tube = new THREE.Mesh(new THREE.TubeGeometry(curve, 48, 0.045, 6, false), new THREE.MeshBasicMaterial({ color: 0xfb923c }));
  tube.geometry.setDrawRange(0, 0); scene.add(tube);
  chain.push({ line: tube, from: s.cadena, to: s.id, n: tube.geometry.index.count });
});
// enlaces de red: FOH -> escenario
const links = [];
if (G.foh && G.escenario) {
  const a = new THREE.Vector3(G.foh[0], 0.9, G.foh[1]);
  const sb = G.escenario.x + G.escenario.ancho * 0.55;
  const b = new THREE.Vector3(sb, G.escenario.alto + 0.4, 0.8);
  const mid = a.clone().lerp(b, 0.5); mid.y += 0.7;
  const tube = new THREE.Mesh(new THREE.TubeGeometry(new THREE.QuadraticBezierCurve3(a, mid, b), 64, 0.06, 6, false), new THREE.MeshBasicMaterial({ color: 0x38bdf8 }));
  tube.geometry.setDrawRange(0, 0); scene.add(tube); links.push({ line: tube, n: tube.geometry.index.count });
}

// --- etiquetas -------------------------------------------------------------------------------------------------------------
const tags = [];
G.altavoces.forEach((s) => {
  const el = label(s.id, s.id, `${s.modelo.replace(/\s*\(.*?\)/, "").replace("Wharfedale Pro ", "")}${s.dim_real ? "" : " (tamano estimado)"}`);
  tags.push({ el, pos: new THREE.Vector3(s.x, s.elev + s.alto + (s.rol === "sub" ? 0.9 : 0.35), s.z), key: s.id, kind: "spk" });
});
if (G.foh) tags.push({ el: label("foh", "FOH", "X32 + X32 Compact", "#0ea5e9"), pos: new THREE.Vector3(G.foh[0], 1.5, G.foh[1]), key: "foh", kind: "misc" });
if (G.pulpito) tags.push({ el: label("pul", "Pulpito", "2 micros inalambricos", "#c2410c"), pos: new THREE.Vector3(G.pulpito[0], (G.escenario ? G.escenario.alto : 0) + 2.1, G.pulpito[1]), key: "pulpito", kind: "misc" });
if (G.zona_musicos) {
  const z = G.zona_musicos;
  tags.push({ el: label("mus", "Zona de musicos", `${G.grupos.reduce((a, g) => a + g.canales, 0)} canales`, "#16a34a"), pos: new THREE.Vector3(z.x + z.ancho / 2, (G.escenario ? G.escenario.alto : 0) + 2.6, z.z + z.fondo / 2), key: "musicos", kind: "misc" });
}
if (G.escenario) {
  const s = G.escenario;
  tags.push({ el: label("sb", G.stageboxes.map((b) => b.nombre).join(" + "), "cajas de escenario", "#6366f1"), pos: new THREE.Vector3(s.x + s.ancho * 0.55, s.alto + 1.1, 0.8), key: "stagebox", kind: "misc" });
  if (G.ups) tags.push({ el: label("ups", `${G.ups} UPS`, "alimentacion", "#ca8a04"), pos: new THREE.Vector3(s.x + s.ancho - 1.6, s.alto + 1.2, 0.9), key: "ups", kind: "misc" });
}

// --- camara -------------------------------------------------------------------------------------------------------------------
const cam = new THREE.PerspectiveCamera(50, W / H, 0.1, 400);
const SHOTS = D.shots;
const track = D.track; // [{t, shot, dur}] segmentos ordenados
const tmpV = new THREE.Vector3();

function camAt(t) {
  let i = 0; while (i + 1 < track.length && track[i + 1].t <= t) i++;
  const cur = track[i], nxt = track[i + 1] || cur;
  const a = SHOTS[cur.shot], b = SHOTS[nxt.shot];
  const move = Math.min(2.8, cur.dur * 0.55);
  const into = cur.t + cur.dur - move;
  const k = (nxt !== cur && t > into) ? smooth(seg(t, into, cur.t + cur.dur)) : 0;
  const drift = (t - cur.t) * 0.05; // deriva lenta para que el plano nunca quede congelado
  const pos = lerp3(a.pos, b.pos, k), look = lerp3(a.look, b.look, k);
  return { pos: [pos[0] + drift * 0.6, pos[1] + drift * 0.15, pos[2] - drift * 0.4], look, fov: lerp(a.fov, b.fov, k), cur, nxt, k, shot: k > 0.5 ? nxt : cur };
}

const hl = new Set();
function highlight(keys, t) {
  hl.clear(); keys.forEach((k) => hl.add(k));
  const pulse = 0.5 + 0.5 * Math.sin(t * 5);
  Object.values(spk).forEach((s) => {
    const on = hl.has(s.data.id);
    s.body.material.emissive = new THREE.Color(on ? s.base : 0x000000);
    s.body.material.emissiveIntensity = on ? 0.55 + 0.45 * pulse : 0;
    s.body.scale.setScalar(on ? 1.0 + 0.06 * pulse : 1.0);
  });
  ["escenario", "foh", "pulpito", "stagebox", "ups", "musicos"].forEach((k) => {
    const n = nodes[k]; if (!n) return;
    const on = hl.has(k);
    n.traverse && n.traverse((o) => { if (o.isMesh && o.material && o.material.emissive && o.material.color) { o.material.emissive.copy(on ? o.material.color : new THREE.Color(0x000000)); o.material.emissiveIntensity = on ? 0.3 + 0.25 * pulse : 0; } });
  });
}

function drawChains(t, shotKey) {
  const on = ["cadena", "cadena_izq", "cajas_escenario", "extremos"].includes(shotKey);
  const t0 = D.chainStart ?? 0;
  chain.forEach((c, i) => {
    const u = on ? ease(seg(t, t0 + i * 0.45, t0 + i * 0.45 + 1.1)) : (t > t0 + chain.length * 0.45 + 1.2 ? 1 : 0);
    c.line.geometry.setDrawRange(0, Math.floor(c.n * u / 3) * 3); c.line.visible = u > 0;
  });
}
function drawLinks(t) {
  links.forEach((l) => { const u = ease(seg(t, D.linkStart ?? 1e9, (D.linkStart ?? 1e9) + 1.6)); l.line.geometry.setDrawRange(0, Math.floor(l.n * u / 3) * 3); l.line.visible = u > 0; });
}

function placeTags(visibleKeys, t) {
  const rect = { w: W, h: H }; const placed = [];
  tags.forEach((tg) => {
    const show = visibleKeys.has(tg.key) || visibleKeys.has("*");
    tmpV.copy(tg.pos).project(cam);
    const behind = tmpV.z > 1 || tmpV.z < -1;
    const dist = cam.position.distanceTo(tg.pos);
    let x = (tmpV.x * 0.5 + 0.5) * rect.w, y = (-tmpV.y * 0.5 + 0.5) * rect.h;
    let ok = show && !behind && dist < 90 && x > 8 && x < rect.w - 8 && y > 70 && y < rect.h - 150;
    if (ok) { // evita que las etiquetas se pisen
      for (let n = 0; n < 8; n++) { if (placed.some((p) => Math.abs(p.x - x) < 112 && Math.abs(p.y - y) < 36)) y -= 38; else break; }
      placed.push({ x, y });
    }
    tg.el.style.opacity = ok ? "1" : "0";
    tg.el.style.transform = `translate(${x.toFixed(1)}px,${y.toFixed(1)}px) translate(-50%,-100%)`;
  });
}

const RENDER = /render/.test(location.hash);
if (RENDER) document.body.classList.add("render");
window.__DURATION = D.duration;
window.__setTime = (t) => {
  t = clamp(t, 0, D.duration - 1e-6);
  const c = camAt(t);
  cam.position.set(...c.pos); cam.fov = c.fov; cam.updateProjectionMatrix(); cam.lookAt(new THREE.Vector3(...c.look)); cam.updateMatrixWorld(true);
  const shot = SHOTS[c.shot.shot ?? c.shot] || SHOTS[c.cur.shot];
  const active = SHOTS[c.k > 0.5 ? c.nxt.shot : c.cur.shot];
  const keys = new Set(active.res || []);
  const nearKeys = new Set(keys.size ? keys : (active.etq || []));
  if (nearKeys.size === 0) nearKeys.add("*");
  highlight([...keys], t);
  drawChains(t, c.k > 0.5 ? c.nxt.shot : c.cur.shot);
  drawLinks(t);
  placeTags(nearKeys, t);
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
