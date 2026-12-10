"use strict";
import * as THREE from "three";

export const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
export const seg = (t, a, b) => (b <= a ? (t >= b ? 1 : 0) : clamp((t - a) / (b - a), 0, 1));
export const ease = (x) => { x = clamp(x, 0, 1); return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; };
export const smooth = (x) => { x = clamp(x, 0, 1); return x * x * (3 - 2 * x); };
export const lerp = (a, b, t) => a + (b - a) * t;
export const lerp3 = (a, b, t) => [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)];

const COLOR = { main: 0xdc2626, sub: 0x1e293b, out_fill: 0xea580c, side_fill: 0xea580c, front_fill: 0xca8a04, delay: 0xea580c, monitor: 0x7c3aed };
const CHAIN_SHOTS = ["cadena", "cadena_izq", "cajas_escenario", "extremos"];
const NODE_KEYS = ["escenario", "foh", "compact", "pulpito", "stagebox", "ups", "musicos"];

const mat = (c, o = {}) => new THREE.MeshStandardMaterial({ color: c, roughness: 0.75, metalness: 0.05, ...o });

// Construye toda la sala (suelo, paredes, audiencia, escenario, equipos, altavoces y cables) a partir de la geometria del proyecto.
export function createWorld(G, opts = {}) {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x0a1020);
  scene.fog = new THREE.Fog(0x0a1020, 60, 150);
  scene.add(new THREE.HemisphereLight(0xc4d6ff, 0x141b2e, 0.85));
  const sun = new THREE.DirectionalLight(0xffffff, 1.25);
  sun.position.set(G.sala.ancho * 0.2, 48, G.sala.fondo * 1.2);
  sun.castShadow = true;
  sun.shadow.mapSize.set(opts.shadowSize || 2048, opts.shadowSize || 2048);
  Object.assign(sun.shadow.camera, { left: -55, right: 55, top: 40, bottom: -40, near: 1, far: 160 });
  sun.target.position.set(G.sala.ancho / 2, 0, G.sala.fondo / 2);
  scene.add(sun, sun.target);

  const pick = [];
  const mesh = (geo, m, x, y, z) => { const o = new THREE.Mesh(geo, m); o.position.set(x, y, z); o.castShadow = o.receiveShadow = true; scene.add(o); return o; };
  const nodes = {};
  const walls = [];

  // --- sala ---------------------------------------------------------------------------------------------------
  const room = G.sala;
  mesh(new THREE.PlaneGeometry(room.ancho, room.fondo), mat(0x1e293b, { roughness: 0.95 }), room.ancho / 2, 0, room.fondo / 2).rotation.x = -Math.PI / 2;
  const grid = new THREE.GridHelper(Math.max(room.ancho, room.fondo), Math.max(room.ancho, room.fondo) / 5, 0x334155, 0x273449);
  grid.position.set(room.ancho / 2, 0.01, room.fondo / 2); grid.scale.set(room.ancho / Math.max(room.ancho, room.fondo), 1, room.fondo / Math.max(room.ancho, room.fondo));
  scene.add(grid);
  const wallMat = mat(0x16203a, { transparent: true, opacity: 0.55, side: THREE.DoubleSide });
  const wall = (w, h, x, y, z, ry) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), wallMat); m.position.set(x, y, z); m.rotation.y = ry; scene.add(m); walls.push(m); };
  // techo en pendiente: `alto` en el centro (a mitad del fondo) y `alto_extremos` en el frente y en la pared del fondo
  const hC = room.alto, hE = room.alto_extremos == null ? room.alto : room.alto_extremos, W = room.ancho, D = room.fondo;
  wall(W, hE, W / 2, hE / 2, 0, 0);
  const gable = new THREE.Shape(); gable.moveTo(-D / 2, 0); gable.lineTo(D / 2, 0); gable.lineTo(D / 2, hE); gable.lineTo(0, hC); gable.lineTo(-D / 2, hE); gable.closePath();
  [0, W].forEach((x) => { const m = new THREE.Mesh(new THREE.ShapeGeometry(gable), wallMat); m.position.set(x, 0, D / 2); m.rotation.y = Math.PI / 2; scene.add(m); walls.push(m); });
  if (hC !== hE) {
    const roofMat = mat(0x1e3a5f, { transparent: true, opacity: 0.2, side: THREE.DoubleSide, depthWrite: false });
    [[0, 1], [D, -1]].forEach(([z0]) => {
      const g = new THREE.BufferGeometry(), zr = D / 2;
      g.setAttribute("position", new THREE.Float32BufferAttribute([0, hE, z0, W, hE, z0, W, hC, zr, 0, hC, zr], 3)); g.setIndex([0, 1, 2, 0, 2, 3]); g.computeVertexNormals();
      const m = new THREE.Mesh(g, roofMat); scene.add(m); walls.push(m);
    });
  }
  const pts = [];
  const line = (a, b) => pts.push(...a, ...b);
  [[0, 0], [W, 0], [W, D], [0, D]].forEach(([x, z], i, c) => { const [x2, z2] = c[(i + 1) % 4]; line([x, 0, z], [x2, 0, z2]); line([x, 0, z], [x, hE, z]); });
  line([0, hE, 0], [W, hE, 0]); line([0, hE, D], [W, hE, D]);
  [0, W].forEach((x) => { line([x, hE, 0], [x, hC, D / 2]); line([x, hC, D / 2], [x, hE, D]); });
  if (hC !== hE) line([0, hC, D / 2], [W, hC, D / 2]);
  const edgeGeo = new THREE.BufferGeometry(); edgeGeo.setAttribute("position", new THREE.Float32BufferAttribute(pts, 3));
  const edge = new THREE.LineSegments(edgeGeo, new THREE.LineBasicMaterial({ color: 0x475569 })); scene.add(edge); walls.push(edge);

  // --- audiencia: puntos sobre el suelo, sin posiciones individuales ------------------------------------------------
  if (G.audiencia) {
    const st = G.escenario ? G.escenario.fondo : 0;
    const z0 = G.audiencia_z0 != null ? G.audiencia_z0 : st + G.distancia_min_audiencia, z1 = room.fondo - 1.5, n = Math.min(G.audiencia, 1000);
    const dots = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.2, 0.2, 0.18, 8), mat(0x38bdf8, { roughness: 0.9, emissive: 0x0c4a6e, emissiveIntensity: 0.6 }), n);
    const m4 = new THREE.Matrix4(); let k = 0;
    const cols = Math.ceil(Math.sqrt(n * (room.ancho - 4) / (z1 - z0))), rows = Math.ceil(n / cols);
    for (let r = 0; r < rows && k < n; r++) for (let c = 0; c < cols && k < n; c++, k++) {
      m4.setPosition(2 + (room.ancho - 4) * (c + 0.5) / cols, 0.09, z0 + (z1 - z0) * (r + 0.5) / rows); dots.setMatrixAt(k, m4);
    }
    dots.instanceMatrix.needsUpdate = true; dots.castShadow = false; scene.add(dots); nodes.audiencia = dots;
    dots.userData.key = "audiencia"; pick.push(dots);
  }

  // --- escenario, pulpito, musicos -----------------------------------------------------------------------------------
  if (G.escenario) {
    const s = G.escenario;
    nodes.escenario = mesh(new THREE.BoxGeometry(s.ancho, s.alto, s.fondo), mat(0xb45309), s.x + s.ancho / 2, s.alto / 2, s.fondo / 2);
    nodes.escenario.userData.base = 0xb45309;
  }
  if (G.zona_musicos) {
    const z = G.zona_musicos, top = z.elev || 0;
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
    const tam = G.pulpito_tam, lift = tam ? 0.3 : 0;
    if (tam) { const deck = new THREE.Mesh(new THREE.BoxGeometry(tam[0], lift, tam[1]), mat(0x9a3412)); deck.position.set(G.pulpito[0], top + lift / 2, G.pulpito[1]); deck.castShadow = deck.receiveShadow = true; nodes.pulpito.add(deck); }
    const base = new THREE.Mesh(new THREE.BoxGeometry(0.9, 1.2, 0.6), mat(0x7c2d12)); base.position.set(G.pulpito[0], top + lift + 0.6, G.pulpito[1] + (tam ? tam[1] * 0.2 : 0)); base.castShadow = true;
    const mic = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.5, 6), mat(0x94a3b8)); mic.position.set(G.pulpito[0], top + lift + 1.45, base.position.z - 0.05);
    nodes.pulpito.add(base, mic);
  }

  // --- FOH, stagebox, UPS ----------------------------------------------------------------------------------------------
  if (G.foh) {
    nodes.foh = new THREE.Group(); scene.add(nodes.foh);
    const desk = new THREE.Mesh(new THREE.BoxGeometry(2.4, 0.9, 1.0), mat(0x0ea5e9)); desk.position.set(G.foh[0], 0.45, G.foh[1]); desk.castShadow = true;
    const top = new THREE.Mesh(new THREE.BoxGeometry(2.2, 0.08, 0.8), mat(0x082f49)); top.position.set(G.foh[0], 0.95, G.foh[1]);
    const table = new THREE.Mesh(new THREE.BoxGeometry(3.4, 0.05, 1.4), mat(0x334155)); table.position.set(G.foh[0], 0.82, G.foh[1]);
    nodes.foh.add(desk, top, table);
  }
  if (G.compact) {
    nodes.compact = new THREE.Group(); scene.add(nodes.compact);
    const cd = new THREE.Mesh(new THREE.BoxGeometry(1.1, 0.9, 0.7), mat(0x38bdf8)); cd.position.set(G.compact[0], 0.45, G.compact[1]); cd.castShadow = true;
    const ct = new THREE.Mesh(new THREE.BoxGeometry(1.0, 0.07, 0.6), mat(0x082f49)); ct.position.set(G.compact[0], 0.94, G.compact[1]);
    nodes.compact.add(cd, ct);
  }
  // el stagebox va junto a los musicos (en el piso o sobre la tarima, segun donde esten); los UPS al lado
  const sbp = G.stagebox || (G.escenario ? { x: G.escenario.x + G.escenario.ancho * 0.55, z: 0.8, elev: G.escenario.alto } : null);
  if (sbp) {
    const top = sbp.elev || 0, sbx = sbp.x, sbz = sbp.z;
    nodes.stagebox = new THREE.Group(); scene.add(nodes.stagebox);
    const box = new THREE.Mesh(new THREE.BoxGeometry(0.9, 0.5, 0.55), mat(0x6366f1)); box.position.set(sbx, top + 0.25, sbz); box.castShadow = true; nodes.stagebox.add(box);
    if (G.stageboxes.length > 1) { const b2 = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.4, 0.45), mat(0x818cf8)); b2.position.set(sbx - 1.4, top + 0.2, sbz); b2.castShadow = true; nodes.stagebox.add(b2); }
    nodes.ups = new THREE.Group(); scene.add(nodes.ups);
    for (let i = 0; i < Math.max(1, G.ups); i++) {
      const u = new THREE.Mesh(new THREE.BoxGeometry(0.4, 0.55, 0.6), mat(0xca8a04)); u.position.set(sbx - 2.4 - i * 0.6, top + 0.28, sbz + 0.1); u.castShadow = true; nodes.ups.add(u);
    }
  }
  NODE_KEYS.forEach((k) => {
    const n = nodes[k]; if (!n) return;
    n.traverse((o) => { if (o.isMesh) { o.userData.key = k; pick.push(o); } });
  });

  // --- altavoces ---------------------------------------------------------------------------------------------------------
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
    body.userData.key = s.id; cone.userData.key = s.id; pick.push(body, cone);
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
  if (G.foh && sbp) {
    const a = new THREE.Vector3(G.foh[0], 0.9, G.foh[1]);
    const b = new THREE.Vector3(sbp.x, (sbp.elev || 0) + 0.4, sbp.z);
    const mid = a.clone().lerp(b, 0.5); mid.y += 0.7;
    const tube = new THREE.Mesh(new THREE.TubeGeometry(new THREE.QuadraticBezierCurve3(a, mid, b), 64, 0.06, 6, false), new THREE.MeshBasicMaterial({ color: 0x38bdf8 }));
    tube.geometry.setDrawRange(0, 0); scene.add(tube); links.push({ line: tube, n: tube.geometry.index.count });
  }
  if (G.foh && G.compact) {
    const a = new THREE.Vector3(G.foh[0], 0.9, G.foh[1]), b = new THREE.Vector3(G.compact[0], 0.9, G.compact[1]);
    const mid = a.clone().lerp(b, 0.5); mid.y += 0.35;
    const tube = new THREE.Mesh(new THREE.TubeGeometry(new THREE.QuadraticBezierCurve3(a, mid, b), 24, 0.05, 6, false), new THREE.MeshBasicMaterial({ color: 0x7dd3fc }));
    tube.geometry.setDrawRange(0, 0); scene.add(tube); links.push({ line: tube, n: tube.geometry.index.count });
  }
  return { scene, nodes, spk, chain, links, walls, pick, G };
}

// --- etiquetas -------------------------------------------------------------------------------------------------------------
export function createTags(world, labelsEl) {
  const { G } = world;
  const tags = [];
  const label = (text, sub, color = "#e2e8f0") => {
    const el = document.createElement("div");
    el.className = "tag"; el.style.borderColor = color;
    el.innerHTML = `<b>${text}</b>${sub ? `<span>${sub}</span>` : ""}`;
    labelsEl.appendChild(el);
    return el;
  };
  G.altavoces.forEach((s) => {
    const el = label(s.id, `${s.modelo.replace(/\s*\(.*?\)/, "").replace("Wharfedale Pro ", "")}${s.dim_real ? "" : " (tamano estimado)"}`);
    tags.push({ el, pos: new THREE.Vector3(s.x, s.elev + s.alto + (s.rol === "sub" ? 0.9 : 0.35), s.z), key: s.id, kind: "spk" });
  });
  if (G.foh) tags.push({ el: label("FOH", "X32", "#0ea5e9"), pos: new THREE.Vector3(G.foh[0] - 0.4, 1.5, G.foh[1]), key: "foh", kind: "misc" });
  if (G.compact) tags.push({ el: label("X32 Compact", "transmision en vivo", "#38bdf8"), pos: new THREE.Vector3(G.compact[0] + 0.4, 1.5, G.compact[1]), key: "compact", kind: "misc" });
  if (G.pulpito) tags.push({ el: label("Pulpito", "2 micros inalambricos", "#c2410c"), pos: new THREE.Vector3(G.pulpito[0], (G.escenario ? G.escenario.alto : 0) + 2.1, G.pulpito[1]), key: "pulpito", kind: "misc" });
  if (G.zona_musicos) {
    const z = G.zona_musicos;
    tags.push({ el: label("Zona de musicos", `${G.grupos.reduce((a, g) => a + g.canales, 0)} canales`, "#16a34a"), pos: new THREE.Vector3(z.x + z.ancho / 2, (z.elev || 0) + 2.6, z.z + z.fondo / 2), key: "musicos", kind: "misc" });
  }
  const sbt = G.stagebox || (G.escenario ? { x: G.escenario.x + G.escenario.ancho * 0.55, z: 0.8, elev: G.escenario.alto } : null);
  if (sbt) {
    tags.push({ el: label(G.stageboxes.map((b) => b.nombre).join(" + "), "cajas de escenario", "#6366f1"), pos: new THREE.Vector3(sbt.x, (sbt.elev || 0) + 1.1, sbt.z), key: "stagebox", kind: "misc" });
    if (G.ups) tags.push({ el: label(`${G.ups} UPS`, "alimentacion", "#ca8a04"), pos: new THREE.Vector3(sbt.x - 2.4, (sbt.elev || 0) + 1.2, sbt.z + 0.1), key: "ups", kind: "misc" });
  }
  return tags;
}

const tmpV = new THREE.Vector3();
// Coloca las etiquetas sobre la imagen; `rect` es el tamano del lienzo y `lim` el margen libre de cada borde.
export function placeTags(tags, visibleKeys, cam, rect, lim = { top: 70, bottom: 150, side: 8, far: 90 }) {
  const placed = [];
  tags.forEach((tg) => {
    const show = visibleKeys.has(tg.key) || visibleKeys.has("*");
    tmpV.copy(tg.pos).project(cam);
    const behind = tmpV.z > 1 || tmpV.z < -1;
    const dist = cam.position.distanceTo(tg.pos);
    let x = (tmpV.x * 0.5 + 0.5) * rect.w, y = (-tmpV.y * 0.5 + 0.5) * rect.h;
    let ok = show && !behind && dist < lim.far && x > lim.side && x < rect.w - lim.side && y > lim.top && y < rect.h - lim.bottom;
    if (ok) { // evita que las etiquetas se pisen
      for (let n = 0; n < 8; n++) { if (placed.some((p) => Math.abs(p.x - x) < 112 && Math.abs(p.y - y) < 36)) y -= 38; else break; }
      placed.push({ x, y });
    }
    tg.el.style.opacity = ok ? "1" : "0";
    tg.el.style.transform = `translate(${x.toFixed(1)}px,${y.toFixed(1)}px) translate(-50%,-100%)`;
  });
}

// --- resaltado y cables ------------------------------------------------------------------------------------------------------
export function highlight(world, keys, t) {
  const hl = new Set(keys);
  const pulse = 0.5 + 0.5 * Math.sin(t * 5);
  Object.values(world.spk).forEach((s) => {
    const on = hl.has(s.data.id);
    s.body.material.emissive = new THREE.Color(on ? s.base : 0x000000);
    s.body.material.emissiveIntensity = on ? 0.55 + 0.45 * pulse : 0;
    s.body.scale.setScalar(on ? 1.0 + 0.06 * pulse : 1.0);
  });
  NODE_KEYS.forEach((k) => {
    const n = world.nodes[k]; if (!n) return;
    const on = hl.has(k);
    n.traverse && n.traverse((o) => { if (o.isMesh && o.material && o.material.emissive && o.material.color) { o.material.emissive.copy(on ? o.material.color : new THREE.Color(0x000000)); o.material.emissiveIntensity = on ? 0.3 + 0.25 * pulse : 0; } });
  });
}

const setDraw = (line, n, u) => { line.geometry.setDrawRange(0, Math.floor(n * u / 3) * 3); line.visible = u > 0; };

export function drawChains(world, t, shotKey, chainStart) {
  const on = CHAIN_SHOTS.includes(shotKey);
  const t0 = chainStart ?? 0;
  world.chain.forEach((c, i) => {
    const u = on ? ease(seg(t, t0 + i * 0.45, t0 + i * 0.45 + 1.1)) : (t > t0 + world.chain.length * 0.45 + 1.2 ? 1 : 0);
    setDraw(c.line, c.n, u);
  });
}
export function drawLinks(world, t, linkStart) {
  world.links.forEach((l) => { const u = ease(seg(t, linkStart ?? 1e9, (linkStart ?? 1e9) + 1.6)); setDraw(l.line, l.n, u); });
}
export function setChains(world, u) { world.chain.forEach((c) => setDraw(c.line, c.n, u)); }
export function setLinks(world, u) { world.links.forEach((l) => setDraw(l.line, l.n, u)); }

// --- camara guiada -------------------------------------------------------------------------------------------------------------
export function camAt(D, t) {
  const track = D.track, SHOTS = D.shots;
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
