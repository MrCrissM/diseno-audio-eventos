"use strict";
// Visor 3D interactivo del dashboard: camara libre, recorrido guiado con subtitulos, fichas de equipos y capas.
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { createWorld, createTags, placeTags, highlight, drawChains, drawLinks, setChains, setLinks, camAt, clamp, smooth, lerp3 } from "./world3d.js";

const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };
const fmt = (t) => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, "0")}`;
const LAYERS = [["etiquetas", "Etiquetas"], ["publico", "Público"], ["paredes", "Paredes"], ["cadena", "Cables THRU"], ["red", "Enlace de red"]];

function mount(root, D, opts = {}) {
  const G = D.geo;
  const info = D.info || {};
  root.textContent = "";
  root.classList.add("t3");

  // ---------- estructura -------------------------------------------------------------------------------------------
  const stage = el("div", "t3-stage"), gl = el("div", "t3-gl"), labelsEl = el("div", "t3-labels");
  const title = el("div", "t3-title"), cap = el("div", "t3-cap"), tip = el("div", "t3-tip"), card = el("div", "t3-card"), msg = el("div", "t3-msg");
  const hint = el("div", "t3-hint", "Arrastra para girar, rueda o pellizco para acercar, clic derecho para desplazar. Toca un equipo para ver sus datos.");
  const follow = el("button", "b t3-follow", "Volver a la cámara guiada");
  card.hidden = true; tip.hidden = true; msg.hidden = true; follow.hidden = true;
  stage.append(gl, labelsEl, title, cap, hint, follow, tip, card, msg);

  const bar = el("div", "t3-bar");
  const play = el("button", "b t3-play", "Iniciar recorrido guiado");
  const stop = el("button", "b t3-stop", "Salir del recorrido"); stop.hidden = true;
  const slider = el("input", "t3-slider"); slider.type = "range"; slider.min = "0"; slider.max = String(Math.round(D.duration * 100)); slider.value = "0";
  slider.setAttribute("aria-label", "Posición del recorrido");
  const time = el("span", "t3-time", `0:00 / ${fmt(D.duration)}`);
  const voice = el("button", "b t3-voice", "Leer en voz alta"); voice.setAttribute("aria-pressed", "false");
  if (!("speechSynthesis" in window)) voice.hidden = true;
  bar.append(play, stop, slider, time, voice);

  const side = el("div", "t3-side");
  const group = (name) => { const s = el("section", "t3-group"); s.append(el("h3", null, name)); side.append(s); return s; };
  const gViews = group("Vistas"), viewsBox = el("div", "t3-chips"); gViews.append(viewsBox);
  const gEq = group("Equipos"), eqBox = el("div", "t3-chips"); gEq.append(eqBox);
  const gLay = group("Capas"), layBox = el("div", "t3-layers"); gLay.append(layBox);
  const gCh = group("Capítulos"), chBox = el("ol", "t3-chapters"); gCh.append(chBox);
  root.append(stage, bar, side);

  const fail = (text) => { msg.textContent = text; msg.hidden = false; hint.hidden = true; bar.hidden = true; side.hidden = true; };

  // ---------- escena ---------------------------------------------------------------------------------------------------
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFShadowMap;
  } catch (e) {
    fail("Este navegador no puede mostrar la escena 3D (WebGL no disponible). La planta del local y los diagramas siguen disponibles en el menú.");
    return { activate() {}, deactivate() {} };
  }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  gl.appendChild(renderer.domElement);
  const world = createWorld(G, { shadowSize: window.innerWidth < 900 ? 1024 : 2048 });
  const tags = createTags(world, labelsEl);
  const cam = new THREE.PerspectiveCamera(50, 16 / 9, 0.1, 400);
  const controls = new OrbitControls(cam, renderer.domElement);
  controls.enableDamping = true; controls.dampingFactor = 0.08;
  controls.maxPolarAngle = Math.PI * 0.495; controls.minDistance = 1.5; controls.maxDistance = 140;
  const SHOTS = D.shots;
  const raycaster = new THREE.Raycaster(), ndc = new THREE.Vector2();

  // ---------- estado ----------------------------------------------------------------------------------------------------
  const st = { t: 0, playing: false, touring: false, follow: false, selected: null, hover: null, focus: [], tween: null, speak: false, lastSpoken: -1,
               layers: { etiquetas: true, publico: true, paredes: true, cadena: true, red: true }, size: { w: 0, h: 0 }, pointer: null };
  let curLook = [0, 0, 0], curFov = 50, running = false, raf = 0, last = 0, aspect = 16 / 9;

  const effFov = (fov) => { const base = 16 / 9; return aspect >= base ? fov : Math.min(110, 2 * Math.atan(Math.tan(fov * Math.PI / 360) * base / aspect) * 180 / Math.PI); };
  function applyPose(pos, look, fov) {
    cam.position.set(pos[0], pos[1], pos[2]);
    cam.fov = effFov(fov); cam.updateProjectionMatrix();
    cam.lookAt(look[0], look[1], look[2]); cam.updateMatrixWorld(true);
    curLook = look; curFov = fov;
  }
  const poseNow = () => ({ pos: cam.position.toArray(), look: curLook.slice(), fov: curFov });
  function moveTo(to, dur = 1.1) {
    const from = poseNow();
    st.tween = { from, to, t0: performance.now() / 1000, dur };
    st.follow = false; follow.hidden = !st.touring;
  }
  function shotPose(key) { const s = SHOTS[key]; return () => ({ pos: s.pos, look: s.look, fov: s.fov }); }
  function syncControls() { controls.target.set(curLook[0], curLook[1], curLook[2]); controls.update(); }

  controls.addEventListener("start", () => {
    st.tween = null;
    if (st.follow) { st.follow = false; follow.hidden = !st.touring; }
  });

  // ---------- panel lateral -----------------------------------------------------------------------------------------------
  (D.views || []).filter((v) => SHOTS[v.key]).forEach((v) => {
    const b = el("button", "t3-chip", v.label); b.type = "button";
    b.onclick = () => { st.focus = SHOTS[v.key].res || []; select(null); moveTo(shotPose(v.key), 1.2); };
    viewsBox.append(b);
  });
  Object.keys(info).forEach((k) => {
    const b = el("button", "t3-chip", info[k].corto || info[k].titulo); b.type = "button"; b.dataset.key = k;
    b.onclick = () => { select(k); focusOn(k); };
    eqBox.append(b);
  });
  LAYERS.forEach(([k, name]) => {
    const l = el("label", "t3-check"), c = el("input"); c.type = "checkbox"; c.checked = true;
    c.onchange = () => { st.layers[k] = c.checked; applyLayers(); };
    l.append(c, document.createTextNode(" " + name)); layBox.append(l);
  });
  const chapters = D.scenes.map((s, i) => ({ i, t0: s.t0, name: s.title || "Introducción" }));
  chapters.forEach((c) => {
    const li = el("li"), b = el("button", "t3-chap", c.name); b.type = "button";
    b.onclick = () => startTour(c.t0);
    li.append(b); chBox.append(li); c.btn = b;
  });

  function applyLayers() {
    const L = st.layers;
    labelsEl.style.display = L.etiquetas ? "" : "none";
    if (world.nodes.audiencia) world.nodes.audiencia.visible = L.publico;
    world.walls.forEach((w) => { w.visible = L.paredes; });
    if (!st.touring) { setChains(world, L.cadena ? 1 : 0); setLinks(world, L.red ? 1 : 0); }
  }

  // ---------- seleccion y fichas -------------------------------------------------------------------------------------------
  function select(key) {
    st.selected = key;
    eqBox.querySelectorAll(".t3-chip").forEach((b) => b.classList.toggle("on", b.dataset.key === key));
    card.textContent = "";
    if (!key || !info[key]) { card.hidden = true; return; }
    const d = info[key];
    const head = el("div", "t3-card-head");
    const close = el("button", "t3-x", "×"); close.type = "button"; close.setAttribute("aria-label", "Cerrar la ficha"); close.onclick = () => select(null);
    head.append(el("h4", null, d.titulo), close); card.append(head);
    if (d.subtitulo) card.append(el("p", "t3-sub", d.subtitulo));
    if (d.estado) card.append(el("span", `badge b-${d.estado}`, d.estado));
    const dl = el("dl");
    (d.filas || []).forEach(([k, v]) => { dl.append(el("dt", null, k), el("dd", null, v)); });
    card.append(dl);
    const acts = el("div", "t3-acts");
    const center = el("button", "b", "Centrar la cámara"); center.type = "button"; center.onclick = () => focusOn(key); acts.append(center);
    if (opts.onNavigate) { const go = el("button", "b", "Ver en la planta"); go.type = "button"; go.onclick = () => opts.onNavigate("planta", key); acts.append(go); }
    if (opts.onEdit) { const ed = el("button", "b pri", "Editar datos"); ed.type = "button"; ed.onclick = () => opts.onEdit(key); acts.append(ed); }
    card.append(acts);
    card.hidden = false;
  }
  function objectBox(key) {
    const box = new THREE.Box3();
    if (world.spk[key]) box.setFromObject(world.spk[key].body);
    else if (world.nodes[key]) box.setFromObject(world.nodes[key]);
    return box;
  }
  function focusOn(key) {
    const box = objectBox(key);
    if (box.isEmpty()) return;
    const c = box.getCenter(new THREE.Vector3()), size = box.getSize(new THREE.Vector3());
    const dist = key === "audiencia" ? 45 : clamp(size.length() * 1.7, 5, 40);
    const dir = new THREE.Vector3(0.35, 0.42, 1).normalize();
    st.focus = [];
    moveTo(() => ({ pos: [c.x + dir.x * dist, Math.max(1.5, c.y + dir.y * dist), c.z + dir.z * dist], look: [c.x, c.y, c.z], fov: 50 }), 1.1);
  }
  function pick(ev) {
    const r = renderer.domElement.getBoundingClientRect();
    ndc.set(((ev.clientX - r.left) / r.width) * 2 - 1, -((ev.clientY - r.top) / r.height) * 2 + 1);
    raycaster.setFromCamera(ndc, cam);
    const hits = raycaster.intersectObjects(world.pick, false).filter((h) => h.object.visible && !(h.object.userData.key === "audiencia" && !st.layers.publico));
    return hits.length ? hits[0].object.userData.key : null;
  }
  const dom = renderer.domElement;
  dom.addEventListener("pointerdown", (e) => { st.pointer = { x: e.clientX, y: e.clientY, t: performance.now() }; });
  dom.addEventListener("pointerup", (e) => {
    const p = st.pointer; st.pointer = null;
    if (!p || Math.hypot(e.clientX - p.x, e.clientY - p.y) > 5 || performance.now() - p.t > 600) return;
    const k = pick(e); st.focus = [];
    select(k && info[k] ? k : null);
  });
  let moveQueued = false;
  dom.addEventListener("pointermove", (e) => {
    if (e.buttons || moveQueued || e.pointerType === "touch") return;
    moveQueued = true;
    requestAnimationFrame(() => {
      moveQueued = false;
      const k = pick(e); st.hover = k && info[k] ? k : null;
      dom.style.cursor = st.hover ? "pointer" : "grab";
      tip.hidden = !st.hover;
      if (st.hover) {
        const r = stage.getBoundingClientRect();
        tip.textContent = info[st.hover].titulo;
        tip.style.transform = `translate(${Math.round(e.clientX - r.left + 14)}px,${Math.round(e.clientY - r.top + 14)}px)`;
      }
    });
  });
  dom.addEventListener("pointerleave", () => { st.hover = null; tip.hidden = true; });

  // ---------- recorrido guiado ------------------------------------------------------------------------------------------------
  const sceneIndex = (t) => { let i = 0; D.scenes.forEach((s, k) => { if (t >= s.t0) i = k; }); return i; };
  function startTour(t0) {
    st.touring = true; st.focus = []; select(null);
    if (t0 != null) { st.t = clamp(t0, 0, D.duration - 0.01); st.lastSpoken = -1; }
    st.playing = true; st.follow = true; follow.hidden = true; hint.hidden = true; stop.hidden = false;
    const to = () => { const c = camAt(D, st.t); return { pos: c.pos, look: c.look, fov: c.fov }; };
    st.tween = { from: poseNow(), to, t0: performance.now() / 1000, dur: 1.0 };
    if (window.speechSynthesis) window.speechSynthesis.cancel();
    refreshUi();
  }
  function endTour() {
    st.touring = false; st.playing = false; st.follow = false; st.t = 0; st.lastSpoken = -1;
    follow.hidden = true; stop.hidden = true; cap.textContent = ""; cap.classList.remove("on"); title.textContent = "";
    if (window.speechSynthesis) window.speechSynthesis.cancel();
    syncControls(); applyLayers(); refreshUi();
  }
  play.onclick = () => { if (!st.touring || st.t >= D.duration - 0.05) startTour(0); else { st.playing = !st.playing; if (!st.playing && window.speechSynthesis) window.speechSynthesis.cancel(); else st.lastSpoken = -1; refreshUi(); } };
  stop.onclick = endTour;
  follow.onclick = () => { st.follow = true; follow.hidden = true; const to = () => { const c = camAt(D, st.t); return { pos: c.pos, look: c.look, fov: c.fov }; }; st.tween = { from: poseNow(), to, t0: performance.now() / 1000, dur: 0.9 }; };
  slider.oninput = () => { const t = +slider.value / 100; if (!st.touring) { startTour(t); st.playing = false; } else { st.t = t; } st.lastSpoken = -1; refreshUi(); };
  voice.onclick = () => { st.speak = !st.speak; voice.setAttribute("aria-pressed", String(st.speak)); voice.classList.toggle("on", st.speak); st.lastSpoken = -1; if (!st.speak && window.speechSynthesis) window.speechSynthesis.cancel(); };

  function refreshUi() {
    play.textContent = !st.touring ? "Iniciar recorrido guiado" : st.t >= D.duration - 0.05 ? "Repetir el recorrido" : st.playing ? "Pausa" : "Continuar";
    play.classList.toggle("on", st.playing);
  }
  function speakStep() {
    if (!st.speak || !st.playing || !window.speechSynthesis) return;
    let idx = -1; (D.script || []).forEach((s, i) => { if (s.start <= st.t) idx = i; });
    if (idx < 0 || idx === st.lastSpoken) return;
    st.lastSpoken = idx;
    const u = new SpeechSynthesisUtterance(D.script[idx].say || D.script[idx].text);
    u.lang = "es-ES"; u.rate = 1.05;
    const v = (window.speechSynthesis.getVoices() || []).find((x) => /^es/i.test(x.lang));
    if (v) u.voice = v;
    window.speechSynthesis.cancel(); window.speechSynthesis.speak(u);
  }

  // ---------- bucle -----------------------------------------------------------------------------------------------------------
  function resize() {
    const w = stage.clientWidth, h = stage.clientHeight;
    if (!w || !h || (w === st.size.w && h === st.size.h)) return;
    st.size = { w, h }; aspect = w / h;
    renderer.setSize(w, h, false); renderer.domElement.style.width = "100%"; renderer.domElement.style.height = "100%";
    cam.aspect = aspect; cam.updateProjectionMatrix();
  }
  const ro = new ResizeObserver(resize); ro.observe(stage);

  function frame(ms) {
    raf = requestAnimationFrame(frame);
    const now = ms / 1000, dt = Math.min(0.1, now - last); last = now;
    resize();
    if (st.playing) { st.t += dt; if (st.t >= D.duration) { st.t = D.duration; st.playing = false; if (window.speechSynthesis) window.speechSynthesis.cancel(); refreshUi(); } }
    // camara
    if (st.tween) {
      const tw = st.tween, to = typeof tw.to === "function" ? tw.to() : tw.to;
      const k = smooth((now - tw.t0) / tw.dur);
      applyPose(lerp3(tw.from.pos, to.pos, k), lerp3(tw.from.look, to.look, k), tw.from.fov + (to.fov - tw.from.fov) * k);
      if (k >= 1) { st.tween = null; if (!st.follow) syncControls(); }
    } else if (st.follow) {
      const c = camAt(D, st.t); applyPose(c.pos, c.look, c.fov);
    } else {
      controls.update(); curLook = controls.target.toArray();
    }
    // contenido segun el modo
    const keys = new Set(), near = new Set();
    let shotKey = null;
    if (st.touring) {
      const c = camAt(D, st.t), active = SHOTS[c.k > 0.5 ? c.nxt.shot : c.cur.shot];
      shotKey = c.k > 0.5 ? c.nxt.shot : c.cur.shot;
      (active.res || []).forEach((k) => keys.add(k));
      (keys.size ? [...keys] : (active.etq || [])).forEach((k) => near.add(k));
      if (!near.size) near.add("*");
      drawChains(world, st.t, shotKey, D.chainStart); drawLinks(world, st.t, D.linkStart);
      if (!st.layers.cadena) setChains(world, 0);
      if (!st.layers.red) setLinks(world, 0);
      const si = sceneIndex(st.t), s = D.scenes[si];
      title.textContent = (s.title || "Introducción") + (si > 0 ? `  ${si} / ${D.scenes.length - 1}` : "");
      const lt = st.t - s.t0; let text = ""; (s.captions || []).forEach((x) => { if (x[0] <= lt) text = x[1]; });
      cap.textContent = text; cap.classList.toggle("on", !!text);
      chapters.forEach((c2) => c2.btn.classList.toggle("on", c2.i === si));
      slider.value = String(Math.round(st.t * 100)); time.textContent = `${fmt(st.t)} / ${fmt(D.duration)}`;
      speakStep();
    } else {
      near.add("*");
      (st.focus || []).forEach((k) => keys.add(k));
    }
    if (st.selected) keys.add(st.selected);
    if (st.hover) keys.add(st.hover);
    highlight(world, [...keys], now);
    placeTags(tags, st.layers.etiquetas ? near : new Set(), cam, { w: st.size.w, h: st.size.h }, { top: 24, bottom: 24, side: 8, far: 120 });
    renderer.render(world.scene, cam);
  }

  function activate() {
    if (running) return;
    running = true; last = performance.now() / 1000; st.size = { w: 0, h: 0 }; resize();
    raf = requestAnimationFrame(frame);
  }
  function deactivate() {
    running = false; cancelAnimationFrame(raf);
    if (st.playing) { st.playing = false; refreshUi(); }
    if (window.speechSynthesis) window.speechSynthesis.cancel();
  }

  // posicion inicial: vista general
  const first = SHOTS.aerea ? "aerea" : Object.keys(SHOTS)[0];
  applyPose(SHOTS[first].pos, SHOTS[first].look, SHOTS[first].fov);
  syncControls(); applyLayers(); refreshUi();
  root.addEventListener("keydown", (e) => {
    if (e.target.closest("button,input,label")) return;
    if (e.key === " " || e.key === "k") { e.preventDefault(); play.click(); }
    else if (e.key === "Escape") select(null);
  });
  stage.tabIndex = 0;
  return { activate, deactivate, select, focusOn, startTour };
}

window.AudioTour = { mount };
