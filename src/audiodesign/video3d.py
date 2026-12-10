"""Video 3D: geometria de la sala y guion de camara a partir del proyecto. El dibujo lo hace assets/scene3d.js (three.js)."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Callable

import hashlib
import html
import shutil
import subprocess

from . import catalog, diagrams, model, narration, rules, video, video3d_script

ASSETS = Path(__file__).resolve().parent / "assets"
TOOLS = video.TOOLS
HEIGHT_DEFAULT = {"main": 1.9, "out_fill": 1.9, "side_fill": 1.9, "front_fill": 0.5, "delay": 2.6, "sub": 0.0, "monitor": 0.0, "linea_70v": 3.0}
SIZE_FALLBACK = {"main": (0.45, 0.70, 0.40), "out_fill": (0.40, 0.55, 0.36), "sub": (0.65, 0.55, 0.60), "monitor": (0.60, 0.40, 0.42)}
ROOM_HEIGHT = 6.0
STAGE_HEIGHT = 0.8
CAM_BASE = 1.4


class Video3DError(Exception):
    pass


def _dims(item: dict[str, Any] | None) -> tuple[tuple[float, float, float] | None, bool]:
    """Alto x ancho x fondo en metros. El segundo valor indica si viene del fabricante (True) o es estimado."""
    raw = (item or {}).get("dimensiones_mm")
    if not raw:
        return None, False
    nums = [float(x) for x in str(raw).replace(",", ".").lower().replace("x", " ").split() if x.replace(".", "", 1).isdigit()]
    if len(nums) < 3:
        return None, False
    return (nums[0] / 1000, nums[1] / 1000, nums[2] / 1000), True


def build_geometry(p: dict[str, Any]) -> dict[str, Any]:
    r = p.get("recinto", {})
    if not r.get("ancho_m") or not r.get("fondo_m"):
        raise Video3DError("El video 3D necesita recinto.ancho_m y recinto.fondo_m.")
    st = r.get("escenario") or {}
    speakers = []
    for s in p.get("altavoces", []):
        if not s.get("pos_m"):
            continue
        item = catalog.get("altavoces", s["ref"]) if s.get("ref") else None
        dim, real = _dims(item)
        rol = s["rol"]
        h, w, d = dim or SIZE_FALLBACK.get(rol, SIZE_FALLBACK["main"])
        on_stage = model.on_stage(r, s["pos_m"][0], s["pos_m"][1])
        speakers.append({"id": s["id"], "rol": rol, "modelo": s.get("modelo", ""), "x": s["pos_m"][0], "z": s["pos_m"][1],
                         "alto": h, "ancho": w, "fondo": d, "dim_real": real, "elev": HEIGHT_DEFAULT.get(rol, 1.5) + (STAGE_HEIGHT if on_stage else 0.0),
                         "cadena": s.get("alimentado_desde"), "estado": catalog.status(item) if item else "", "spl": s.get("spl_max_db"),
                         "rms": s.get("potencia_rms_w"), "autoamp": bool(s.get("autoamplificado"))})
    groups = []
    ceil = model.ceiling(r)
    sbp = model.stagebox_pos(r)
    z = r.get("zona_musicos")
    for g in __import__("audiodesign.diagrams", fromlist=["stage_groups"]).stage_groups(p):
        groups.append(g)
    return {
        "sala": {"ancho": r["ancho_m"], "fondo": r["fondo_m"], "alto": ceil[0] if ceil else ROOM_HEIGHT, "alto_extremos": ceil[1] if ceil else ROOM_HEIGHT,
                 "alto_estimado": not ceil},
        "escenario": {"x": st.get("x_m", 0), "ancho": st.get("ancho_m", 0), "fondo": st.get("fondo_m", 0), "alto": STAGE_HEIGHT} if st else None,
        "zona_musicos": ({"x": z["x_m"], "z": z["y_m"], "ancho": z["ancho_m"], "fondo": z["fondo_m"],
                          "elev": STAGE_HEIGHT if model.on_stage(r, z["x_m"] + z["ancho_m"] / 2, z["y_m"] + z["fondo_m"] / 2) else 0.0} if z else None),
        "stagebox": ({"x": sbp[0], "z": sbp[1], "elev": STAGE_HEIGHT if model.on_stage(r, sbp[0], sbp[1]) else 0.0} if sbp else None),
        "audiencia_z0": model.audience_front_m(r),
        "pulpito": r.get("pulpito_m"), "pulpito_tam": [r["pulpito_ancho_m"], r["pulpito_fondo_m"]] if r.get("pulpito_ancho_m") and r.get("pulpito_fondo_m") else None,
        "foh": r.get("foh_m"), "compact": r.get("compact_m"), "audiencia": r.get("audiencia"),
        "distancia_min_audiencia": r.get("distancia_min_audiencia_m", 2),
        "altavoces": speakers, "grupos": groups,
        "stageboxes": [{"nombre": p.get("stagebox", {}).get("nombre", "Stagebox")}] + [{"nombre": b.get("modelo", "")} for b in p.get("stageboxes_extra", [])],
        "ups": sum(u.get("cantidad", 1) for u in p.get("ups", [])),
    }


def _speaker(g: dict[str, Any], sid: str) -> dict[str, Any] | None:
    return next((s for s in g["altavoces"] if s["id"] == sid), None)


def _center(items: list[dict[str, Any]]) -> tuple[float, float]:
    return (sum(i["x"] for i in items) / len(items), sum(i["z"] for i in items) / len(items)) if items else (0.0, 0.0)


def shot_plan(g: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Planos de camara por clave logica. Cada plano: posicion (pos), objetivo (look), campo de vision (fov) y que resaltar.

    Las camaras que miran al escenario se colocan SOBRE la audiencia (a mas de 9 m de altura) o entre el escenario y la
    primera fila, para que ninguna persona tape el equipo que se esta explicando.
    """
    W, D = g["sala"]["ancho"], g["sala"]["fondo"]
    st = g["escenario"] or {"x": W / 2 - 7, "ancho": 14, "fondo": 5}
    cx = st["x"] + st["ancho"] / 2
    pul = g["pulpito"] or [cx, st["fondo"] / 2]
    foh = g["foh"] or [cx, D * 0.75]
    mz = g["zona_musicos"]
    sf, sh = max(st["fondo"], (mz["z"] + mz["fondo"]) if mz else 0.0), STAGE_HEIGHT
    sbk = g.get("stagebox")
    ext = [s for s in g["altavoces"] if s["rol"] == "out_fill"]
    far = max(ext, key=lambda s: abs(s["x"] - cx)) if ext else None
    cmp_ = g.get("compact")
    zx, zz = (mz["x"] + mz["ancho"] / 2, mz["z"] + mz["fondo"] / 2) if mz else (cx - 4, sf / 2)
    return {
        "aerea": {"pos": [cx, D * 1.05, D * 1.55], "look": [cx, 0.0, D * 0.35], "fov": 52, "etq": ["foh", "pulpito"] + [s["id"] for s in ext if abs(s["x"] - cx) >= W * 0.4]},
        "escenario": {"pos": [cx + 2.5, 5.5, sf + 4.5], "look": [cx, sh + 0.6, st["fondo"] / 2], "fov": 44, "res": ["escenario", "pulpito"]},
        "musicos": {"pos": [zx + 8, 7.6, sf + 8.0], "look": [zx, (mz["elev"] if mz else 0.0) + 1.0, zz], "fov": 40, "res": ["musicos"]},
        "pulpito": {"pos": [pul[0] + 3.2, 4.2, sf + 3.2], "look": [pul[0], sh + 1.1, pul[1]], "fov": 40, "res": ["pulpito"]},
        "cadena_izq": {"pos": [cx - 14, 8.5, sf + 13], "look": [cx - 12, 1.8, 6.0], "fov": 55, "res": [s["id"] for s in g["altavoces"] if s["x"] < cx and s["rol"] != "sub"]},
        "cadena": {"pos": [cx, 16.0, D * 0.62], "look": [cx, 1.8, 6.0], "fov": 66, "res": [s["id"] for s in g["altavoces"]]},
        "cajas_escenario": {"pos": [cx, 9.5, sf + 12.5], "look": [cx, sh + 1.2, 5.5], "fov": 50,
                            "res": [s["id"] for s in g["altavoces"] if abs(s["x"] - cx) <= diagrams.near_stage_m({"ancho_m": W})]},
        "extremos": {"pos": [cx + (far["x"] - cx) * 0.45 if far else cx, 13.0, D * 0.68], "look": [far["x"] * 0.55 + cx * 0.45 if far else cx, 1.5, 6.0], "fov": 75, "res": [s["id"] for s in ext]},
        "foh": {"pos": [foh[0] - 3.2, 5.0, foh[1] + 4.5], "look": [(foh[0] + (cmp_[0] if cmp_ else foh[0])) / 2, 0.9, (foh[1] + (cmp_[1] if cmp_ else foh[1])) / 2], "fov": 44,
                "res": ["foh", "compact"] if cmp_ else ["foh"]},
        "foh_vista": {"pos": [foh[0], 4.2, foh[1] + 3.2], "look": [pul[0], sh + 1.0, pul[1]], "fov": 60, "res": ["foh", "pulpito"]},
        "red": {"pos": [foh[0] + 8, 13.0, foh[1] + 3.0], "look": [(foh[0] + (sbk["x"] if sbk else cx)) / 2, 1.0, (foh[1] + (sbk["z"] if sbk else sf)) / 2], "fov": 58, "res": ["foh", "stagebox"]},
        "energia": {"pos": [(sbk["x"] if sbk else st["x"]) + 4.0, 6.0, sf + 7.0], "look": [(sbk["x"] if sbk else st["x"] + st["ancho"]) - 1.6, 0.7, 0.8], "fov": 46, "res": ["ups", "stagebox"]},
        "capacidad": {"pos": [cx, 24.0, D * 1.05], "look": [cx, 0.0, D * 0.4], "fov": 58, "res": [], "etq": ["foh"]},
        "final": {"pos": [cx + 8, 17.0, D * 1.35], "look": [cx, 0.0, D * 0.35], "fov": 54, "res": [], "etq": ["foh", "pulpito"]},
    }


def _e(x: Any) -> str:
    return html.escape("" if x is None else str(x))


def build_story3d(p: dict[str, Any], clip_durations: dict[str, list[float]] | None = None) -> dict[str, Any]:
    """Escenas con sus pasos retemporizados segun la voz, la pista de camara y el guion hablado."""
    g = build_geometry(p)
    shots = shot_plan(g)
    script = video3d_script.build_script(g, p)
    timing = video3d_script.retime(script, clip_durations)
    scenes, track, spoken = [], [], []
    t = 0.0
    for sc in script:
        tm = timing[sc["id"]]
        steps = sc["steps"]
        starts = tm["starts"]
        scenes.append({"id": sc["id"], "kind": "title" if sc["id"] == "portada" else "tour", "title": sc["title"], "t0": round(t, 3), "dur": round(tm["dur"], 3),
                       "captions": [[round(st, 3), x["text"]] for st, x in zip(starts, steps)]})
        for i, (st, x) in enumerate(zip(starts, steps)):
            end = starts[i + 1] if i + 1 < len(starts) else tm["dur"]
            track.append({"t": round(t + st, 3), "shot": x["shot"], "dur": round(max(0.5, end - st), 3)})
            spoken.append({"id": f"{sc['id']}_{i}", "scene": sc["id"], "i": i, "start": round(t + st, 3), "text": x["text"], "say": narration.speakable(x["say"])})
        t += tm["dur"]
    if track:
        track[0]["t"] = 0.0
        for a, b in zip(track, track[1:]):
            a["dur"] = round(max(0.5, b["t"] - a["t"]), 3)
        track[-1]["dur"] = round(max(0.5, t - track[-1]["t"]), 3)
    first = next((x["shot"] for x in track), "aerea")
    track.insert(0, {"t": 0.0, "shot": first, "dur": 0.0}) if track and track[0]["t"] > 0 else None
    chain_start = next((x["t"] for x in track if x["shot"] in ("cadena", "extremos")), 1e9)
    link_start = next((x["t"] for x in track if x["shot"] == "red"), 1e9)
    return {"geo": g, "shots": shots, "scenes": scenes, "track": track, "script": spoken, "duration": round(t, 3),
            "chainStart": chain_start, "linkStart": link_start, "nombre": video._acc(p["meta"]["nombre"])}


def page3d(p: dict[str, Any], story: dict[str, Any] | None = None, bundle: str | None = None) -> str:
    st = story or build_story3d(p)
    r = p.get("recinto", {})
    chips = []
    if r.get("audiencia"):
        chips.append(f"{r['audiencia']} personas")
    chips.append(f"local {r['ancho_m']:g} x {r['fondo_m']:g} m (aprox.)")
    chips.append(f"{len(p.get('entradas', []))} canales de entrada")
    chips.append(f"{sum(s.get('cantidad', 1) for s in p.get('altavoces', []))} altavoces")
    css = (ASSETS / "scene3d.css").read_text(encoding="utf-8")
    code = bundle if bundle is not None else build_bundle(log=lambda m: None).read_text(encoding="utf-8")
    data = json.dumps({k: st[k] for k in ("geo", "shots", "scenes", "track", "duration", "chainStart", "linkStart")}, ensure_ascii=False).replace("</", "<\\/")
    return (f'<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><title>Recorrido 3D - {_e(st["nombre"])}</title><style>{css}</style></head><body>'
            '<div id="wrap"><div id="stage"><div id="gl"></div><div id="labels"></div><div id="shade"></div>'
            '<div id="hdr"><div id="ttl"></div><div id="step"></div></div><div id="cap"></div>'
            '<div id="foot">Recorrido 3D con formas simples: posiciones y tamanos estimados salvo los que indica el fabricante. Confirmar en sitio.</div>'
            f'<div id="cover"><h1>{_e(st["nombre"])}</h1><h2>Recorrido 3D del sistema de sonido</h2>'
            f'<div class="chips">{"".join(f"<span class=chip>{_e(c)}</span>" for c in chips)}</div>'
            '<div class="warn">Borrador de diseno: posiciones estimadas y parte de los datos de los equipos por verificar</div></div>'
            '<div id="prog"><i></i></div></div></div>'
            '<div id="ui"><button id="play">Reproducir</button><input id="slider" type="range" min="0" max="1000" value="0"><span id="tl"></span></div>'
            f'<script type="application/json" id="data">{data}</script><script>{code.replace("</script", "<\\/script")}</script></body></html>')


def build_bundle(force: bool = False, log: Callable[[str], None] = print, entry: str = "scene3d.js", name: str = "scene3d.bundle.js") -> Path:
    """Empaqueta un punto de entrada de assets/ con three.js en tools/video/dist (solo si cambio algun .js)."""
    node = shutil.which("node")
    if not node:
        raise Video3DError("No se encontro Node.js (node).")
    if not (TOOLS / "node_modules" / "three").exists() or not (TOOLS / "node_modules" / "esbuild").exists():
        raise Video3DError(f"Faltan three o esbuild. Ejecuta:  cd {TOOLS}  &&  npm install")
    out = TOOLS / "dist" / name
    cmd = [node, str(TOOLS / "bundle.mjs"), "--entry", str(ASSETS / entry), "--out", str(out)] + (["--force", "1"] if force else [])
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(TOOLS))
    if res.returncode != 0:
        raise Video3DError(f"No se pudo empaquetar la escena 3D: {(res.stderr or res.stdout).strip()[-300:]}")
    log(res.stdout.strip())
    return out


def _clip_key(voice: dict[str, str], say: str, rate: float) -> str:
    return video._clip_id(voice, say, rate)


def narrate3d(p: dict[str, Any], out: Path, voice_name: str | None, rate: float | None, log: Callable[[str], None], engine: str | None
              ) -> tuple[dict[str, Any], list[tuple[Path, float]], dict[str, str]]:
    base = build_story3d(p)
    voice = narration.pick_voice(narration.list_voices(engine), voice_name, engine)
    rate = narration.default_rate(voice.get("engine")) if rate is None else rate
    log(f"Narración con la voz {voice['name']} (motor {voice.get('engine', 'windows')}), ritmo {rate:g}")
    items = {_clip_key(voice, c["say"], rate): c["say"] for c in base["script"]}
    paths = narration.synthesize(list(items.items()), voice, out / "narracion", rate=rate, log=log)
    durs: dict[str, list[float]] = {}
    for c in base["script"]:
        durs.setdefault(c["scene"], []).append(narration.clip_seconds(paths[_clip_key(voice, c["say"], rate)]))
    story = build_story3d(p, durs)
    placements = [(paths[_clip_key(voice, c["say"], rate)], c["start"]) for c in story["script"]]
    return story, placements, voice


def script_text3d(story: dict[str, Any]) -> str:
    titles = {s["id"]: s["title"] or "Portada" for s in story["scenes"]}
    lines = ["Guion de la narración del recorrido 3D (lo que se dice y cuándo)", ""]
    for c in story["script"]:
        lines.append(f"[{narration.fmt(c['start'])}] {titles.get(c['scene'], c['scene'])}: {c['say']}")
    return "\n".join(lines) + "\n"


def render_video3d(p: dict[str, Any], out_dir: str | Path, fps: int = 30, scale: float = 1.5, stills: list[float] | None = None,
                   narrate: bool = True, voice: str | None = None, rate: float | None = None, engine: str | None = None,
                   gpu: bool = False, log: Callable[[str], None] = print) -> Path:
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    try:
        node, ff = video.check_tools()
    except video.VideoError as exc:
        raise Video3DError(str(exc)) from exc
    build_geometry(p)
    build_bundle(log=log)
    story, placements = build_story3d(p), None
    if narrate:
        try:
            story, placements, _ = narrate3d(p, out, voice, rate, log, engine)
        except narration.NarrationError as exc:
            if voice or engine:
                raise Video3DError(str(exc)) from exc
            log(f"Aviso: el video se genera sin narración ({exc})")
    page = out / "video_3d.html"
    page.write_text(page3d(p, story), encoding="utf-8")
    target = out / "video_3d.mp4"
    silent = out / "video_3d_sin_audio.mp4" if placements else target
    cmd = [node, str(TOOLS / "render.mjs"), "--html", str(page), "--scale", str(scale), "--fps", str(fps), "--ffmpeg", ff, "--webgl", "1"]
    if gpu:
        cmd += ["--gpu", "1"]
    cmd += ["--stills", ",".join(f"{t:g}" for t in stills), "--outdir", str(out)] if stills else ["--out", str(silent)]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", cwd=str(TOOLS))
    assert proc.stdout is not None
    for line in proc.stdout:
        log(line.rstrip())
    if proc.wait() != 0:
        raise Video3DError("El render 3D falló (ver mensajes anteriores).")
    if stills:
        return out
    if placements:
        try:
            wav = narration.build_track(placements, story["duration"], out / "narracion_3d.wav")
            narration.mux(ff, silent, wav, target)
        except narration.NarrationError as exc:
            raise Video3DError(str(exc)) from exc
        silent.unlink(missing_ok=True)
        (out / "guion_narracion_3d.txt").write_text(script_text3d(story), encoding="utf-8")
    return target
