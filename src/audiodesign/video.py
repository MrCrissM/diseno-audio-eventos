"""Video explicativo del proyecto: guion HTML animado (funcion pura del tiempo), narracion local y render cuadro a cuadro a MP4."""

from __future__ import annotations

import glob
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable

from . import cabling, catalog, diagrams, html_report, model, narration, reports, rules

ASSETS = Path(__file__).resolve().parent / "assets"
TOOLS = Path(__file__).resolve().parents[2] / "tools" / "video"
DURATIONS = {"title": 4.0, "plan": 10.0, "detail": 11.5, "flow": 12.5, "dual": 9.0, "bars": 8.0, "summary": 9.0}
VIDEO_FLOW = {"wrap": 17, "max_lines": 4, "min_gap": 56.0}

ACCENTS = {
    "senal": "señal", "senales": "señales", "musicos": "músicos", "pulpito": "púlpito", "diseno": "diseño", "bateria": "batería",
    "transmision": "transmisión", "percusion": "percusión", "alimentacion": "alimentación", "electrica": "eléctrica", "electrico": "eléctrico",
    "distribucion": "distribución", "electroacustica": "electroacústica", "inalambrico": "inalámbrico", "inalambricos": "inalámbricos",
    "maximo": "máximo", "ademas": "además", "estan": "están", "dejaria": "dejaría", "continuan": "continúan",
    "informacion": "información", "configuracion": "configuración", "pagina": "página", "analogico": "analógico", "tecnico": "técnico",
    "tambien": "también",
}


class VideoError(Exception):
    pass


def _e(x: Any) -> str:
    return html.escape("" if x is None else str(x))


def _cut(text: str, n: int) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[: n - 3].rstrip() + "..."


def _acc(text: str) -> str:
    """Restituye tildes en palabras conocidas de los datos del proyecto (que se escriben sin ellas)."""
    def sub(m: re.Match[str]) -> str:
        w = m.group(0)
        r = ACCENTS.get(w.lower())
        if not r:
            return w
        return r.upper() if w.isupper() and len(w) > 1 else (r[0].upper() + r[1:] if w[0].isupper() else r)

    return re.sub(r"[A-Za-z]+", sub, str(text))


def _base(name: str) -> str:
    return re.sub(r"\s*\(.*?\)", "", name).strip()


def _paren(name: str) -> str:
    m = re.search(r"\((.*?)\)", name)
    return _acc(m.group(1)) if m else ""


def _counts(p: dict[str, Any]) -> dict[str, int]:
    out = {"verificado": 0, "a_verificar": 0, "orientativo": 0}
    for cat, iid in html_report._used_refs(p):
        item = catalog.get(cat, iid)
        if item:
            out[catalog.status(item)] += 1
    return out


def _bars(p: dict[str, Any]) -> list[dict[str, Any]]:
    bars = []
    u = rules.stagebox_output_usage(p)
    if u:
        bars.append({"label": f"Salidas de {u['name']}", "used": u["used"], "cap": u["cap"],
                     "det": f"{u['heads']} cadenas de cajas, {u['passive']} a amplificadores y {u['mixes']} mezclas de retorno"})
    iem = rules.iem_capacity(p)
    if iem and iem["cap"]:
        bars.append({"label": "Mezclas de retorno (IEM)", "used": iem["mixes"], "cap": iem["cap"], "det": "capacidad de los amplificadores de auriculares"})
    if (p.get("red_audio", {}).get("protocolo") or "").lower() == "aes50":
        total = sum(b.get("entradas", 0) for b in [p.get("stagebox", {})] + list(p.get("stageboxes_extra", [])))
        bars.append({"label": "Canales AES50 en cascada", "used": total, "cap": 48, "det": "límite de un enlace AES50 a 48 kHz"})
    cons = p.get("consola", {}).get("entradas")
    if cons:
        bars.append({"label": "Canales de la consola", "used": len(p.get("entradas", [])), "cap": cons, "det": p["consola"].get("modelo", "")})
    return bars


def _speaker_split(p: dict[str, Any]) -> tuple[int, int]:
    st = p.get("recinto", {}).get("escenario")
    pts = [s["pos_m"][0] for s in p.get("altavoces", []) if s.get("pos_m")]
    if not st or not pts:
        return len(pts), 0
    cx = st["x_m"] + st["ancho_m"] / 2
    near = sum(1 for x in pts if abs(x - cx) <= diagrams.near_stage_m(p.get("recinto", {})))
    return near, len(pts) - near


def _flow_timing(svg: str, dur: float) -> tuple[dict[int, float], list[tuple[int, str]]]:
    """Instante en que video.js muestra cada capa del diagrama y el texto de sus nodos (misma formula que layerTime)."""
    nodes = [(int(m.group(1)), " ".join(re.sub(r"<[^>]+>", " ", m.group(2)).split())) for m in re.finditer(r'<g class="n" data-l="(\d+)">(.*?)</g>', svg, flags=re.S)]
    max_l = max((lv for lv, _ in nodes), default=0)
    span = max(1.0, dur - 3.4)
    times = {lv: 0.4 + (0 if max_l <= 0 else lv * span / max_l) for lv in range(max_l + 1)}
    return times, nodes


def _when(times: dict[int, float], nodes: list[tuple[int, str]], needle: str, default: float) -> float:
    levels = [lv for lv, txt in nodes if needle and needle in txt]
    return max(0.3, times[min(levels)] - 0.2) if levels else default


def _captions(p: dict[str, Any], findings: list[Any], flow_svg: str = "") -> dict[str, list[list[Any]]]:
    """Subtitulos por escena: [instante, texto en pantalla, texto hablado opcional]. Los instantes son los de la animacion base."""
    r = p.get("recinto", {})
    ent = p.get("entradas", [])
    groups = diagrams.stage_groups(p)
    music_ch = sum(g["canales"] for g in groups)
    speakers = p.get("altavoces", [])
    chain = any(s.get("alimentado_desde") for s in speakers)
    subs = [s for s in speakers if s.get("rol") == "sub"]
    cons = p.get("consola", {}).get("modelo", "la consola")
    box = p.get("stagebox", {}).get("nombre") or p.get("stagebox", {}).get("modelo", "la stagebox")
    extra_boxes = [b.get("modelo", "") for b in p.get("stageboxes_extra", [])]
    extra_cons = [c.get("modelo", "") for c in p.get("consolas_extra", [])]
    proto = p.get("red_audio", {}).get("protocolo")
    iem = p.get("iem") or {}
    caps: dict[str, list[list[Any]]] = {}

    plan: list[list[Any]] = []
    if r.get("ancho_m") and r.get("fondo_m"):
        aud = f" y recibe a {r['audiencia']} personas" if r.get("audiencia") else ""
        ce = model.ceiling(r)
        roof = f", con techo de {ce[1]:g} a {ce[0]:g} m de altura" if ce and ce[0] != ce[1] else (f", con techo de {ce[0]:g} m de altura" if ce else "")
        plan.append([0.4, f"El local mide unos {r['ancho_m']:g} x {r['fondo_m']:g} m (aproximado){roof}{aud}."])
    if r.get("escenario"):
        e = r["escenario"]
        plan.append([2.0, f"El escenario, de {e['ancho_m']:g} x {e['fondo_m']:g} m, está al centro del local y solo lo ocupa el púlpito."])
    z, pul = r.get("zona_musicos"), r.get("pulpito_m")
    if z and pul:
        side = "izquierda" if z["x_m"] + z["ancho_m"] / 2 < pul[0] else "derecha"
        plan.append([2.7, f"Los músicos están en el piso, fuera del escenario, a la {side} vistos desde la consola."])
    if speakers:
        plan.append([3.8, "Las cajas activas se conectan en serie por el THRU: cada una pasa la señal a la siguiente." if chain
                     else f"Las {len(speakers)} cajas se reparten por el local.",
                     "Las cajas activas se conectan en serie por la salida de paso: cada una pasa la señal a la siguiente." if chain else None])
    if r.get("foh_m") and pul:
        dist = ((r["foh_m"][0] - pul[0]) ** 2 + (r["foh_m"][1] - pul[1]) ** 2) ** 0.5
        cmp_ = r.get("compact_m")
        cd = ((r["foh_m"][0] - cmp_[0]) ** 2 + (r["foh_m"][1] - cmp_[1]) ** 2) ** 0.5 if cmp_ else None
        plan.append([7.3, f"La consola de FOH queda a {dist:.0f} m del púlpito, hacia el fondo." + (f" La X32 Compact, a {cd:.0f} m de ella, junto a la entrada." if cd else ""),
                     f"La consola principal queda a {dist:.0f} metros del púlpito, hacia el fondo." + (f" La X32 Compact, a {cd:.0f} metros de ella, junto a la entrada." if cd else "")])
    plan.append([8.9, "Posiciones estimadas: se confirman con medidas en el sitio."])
    caps["plan"] = plan

    near, far = _speaker_split(p)
    det: list[list[Any]] = [[0.5, "Detalle del escenario y de la zona de músicos."]]
    if groups:
        orad = [e for e in ent if str(e.get("grupo", "")).lower().startswith("orador")]
        extra = f" Los oradores usan {len(orad)} micrófonos inalámbricos en el púlpito." if orad else ""
        det.append([2.0, f"Zona de músicos: {len(groups)} grupos y {music_ch} canales.{extra}"])
    if near:
        det.append([6.6, f"{near} cajas junto al escenario, con los subs a cada lado del escenario." if subs else f"{near} cajas junto al escenario.",
                    f"{near} cajas junto al escenario, con los altavoces de graves a cada lado del escenario." if subs else None])
    if far:
        det.append([9.2, f"Las {far} cajas de los extremos continúan la cadena fuera de esta vista."])
    caps["detail"] = det

    times, fnodes = _flow_timing(flow_svg, DURATIONS["flow"]) if flow_svg else ({}, [])
    cons_d = _acc(cons)
    boxes = [_acc(x) for x in [box] + extra_boxes]
    boxes_say = f"la {_base(box)}" + "".join(f" y a la {_base(b)}{', ' + _paren(b) + ',' if _paren(b) else ''}" for b in extra_boxes)
    flow: list[list[Any]] = [[0.4, f"{len(ent)} canales de entrada llegan a {' y '.join(boxes)}.", f"{len(ent)} canales de entrada llegan a {boxes_say}."]]
    flow.append([_when(times, fnodes, cons, 3.2), f"La señal viaja por {proto} hasta {cons_d}." if proto else f"La señal llega a {cons_d}.",
                 f"La señal viaja por la red {proto} hasta la {_base(cons)} principal." if proto else None])
    if extra_cons:
        ec = extra_cons[0]
        tag = _paren(ec)
        flow.append([_when(times, fnodes, ec, 5.2), f"{_acc(ec)} recibe la señal de {cons_d}.",
                     f"La {_base(ec)}{', ' + tag + ',' if tag else ''} recibe la señal de la {_base(cons)} principal."])
    outs, outs_say = [], []
    if chain:
        outs.append("las cajas activas salen por XLR y se encadenan por THRU")
        outs_say.append("las cajas activas salen por cable XLR y se encadenan por la salida de paso")
    if any(s.get("amplificador") for s in speakers):
        outs.append("los subs van por amplificador")
        outs_say.append("los altavoces de graves van por un amplificador")
    if outs:
        first = speakers[0]["id"] if speakers else ""
        flow.append([_when(times, fnodes, f"{first}:", 7.0), "Salidas del stagebox: " + "; ".join(outs) + ".", "En el stagebox, " + "; ".join(outs_say) + "."])
    if iem.get("tipo") == "cableado" and iem.get("mezclas"):
        indiv = int(iem.get("amplificadores_individuales", 0))
        main_mix = int(iem["mezclas"]) - indiv
        amp = _acc(iem.get("amplificador", "un amplificador de auriculares"))
        amp_say = re.sub(r"\s+[A-Z]{1,4}\d+\b", "", amp)
        flow.append([_when(times, fnodes, str(iem.get("amplificador", "")), 9.0),
                     f"Retornos: {iem['mezclas']} mezclas ({main_mix} por {amp}" + (f" y {indiv} por amplificadores individuales)." if indiv else ")."),
                     f"Los retornos son {iem['mezclas']} mezclas: {main_mix} por el amplificador de auriculares {amp_say}" + (f" y {indiv} por amplificadores individuales." if indiv else ".")])
    last = -1.0
    for c in flow:
        c[0] = round(max(c[0], last + 1.2), 2)
        last = c[0]
    caps["flow"] = flow

    dual = [[0.4, f"Red de audio {proto}: enlaces entre stageboxes y consolas." if proto else "Red de audio.",
             f"Red de audio {proto}: enlaces entre las cajas de escenario y las consolas." if proto else None]]
    ups = p.get("ups", [])
    n_ups = sum(u.get("cantidad", 1) for u in ups)
    dual.append([4.7, f"Alimentación: {n_ups} UPS protegen la consola y la stagebox." if ups else "Distribución eléctrica del sistema.",
                 f"Alimentación: {n_ups} {'sistema' if n_ups == 1 else 'sistemas'} de alimentación ininterrumpida "
                 f"{'protege' if n_ups == 1 else 'protegen'} la consola y la caja de escenario." if ups else None])
    caps["dual"] = dual

    bars = [[0.3, "Capacidad del sistema frente a lo que ofrece cada equipo."]]
    u = rules.stagebox_output_usage(p)
    if u:
        free = u["cap"] - u["used"]
        move = len(rules._chained_fills(p))
        msg = f"Quedan {free} salidas libres en {_acc(u['name'])}."
        if move:
            left = free - move
            msg += (f" Dar salida propia con retardo a {move} cajas de los extremos dejaría {left} libres." if left >= 0
                    else f" Dar salida propia con retardo a {move} cajas de los extremos requiere {-left} salidas más.")
        bars.append([4.6, msg, msg.replace(f"libres en {_acc(u['name'])}", f"libres en la {_acc(u['name'])}")])
    caps["bars"] = bars
    caps["summary"] = [[0.3, "Lo que hay que resolver antes de cerrar el diseño."]]
    return caps


def build_story(p: dict[str, Any], clip_durations: dict[str, list[float]] | None = None) -> dict[str, Any]:
    """Escenas, HTML y guion. Con clip_durations (segundos de cada frase por escena) las escenas se ajustan a la voz."""
    findings = rules.analyze(p)
    flow_svg = diagrams.flow_svg(reports.block_diagram_mermaid(p), uid="vb", **VIDEO_FLOW)
    caps = _captions(p, findings, flow_svg)
    order = {rules.ERROR: 0, rules.WARN: 1, rules.OK: 2}
    open_items = sorted([f for f in findings if f.level != rules.OK], key=lambda f: order[f.level])
    counts = _counts(p)
    meta, r = p["meta"], p.get("recinto", {})
    sc: list[dict[str, Any]] = []
    body: list[str] = []
    front: list[str] = []

    def add(sid: str, kind: str, title: str, content: str, captions: list[list[Any]] | None = None) -> None:
        norm = [[c[0], c[1], c[2] if len(c) > 2 else None] for c in (captions or [])]
        sc.append({"id": sid, "kind": kind, "bdur": DURATIONS[kind], "title": title, "caps": norm})
        cls = "full" if kind == "title" else "sc"
        (front if kind == "title" else body).append(f'<section class="{cls}" id="sc-{sid}" data-kind="{kind}">{content}</section>')

    chips = []
    if r.get("audiencia"):
        chips.append(f"{r['audiencia']} personas")
    if r.get("ancho_m") and r.get("fondo_m"):
        chips.append(f"local {r['ancho_m']:g} x {r['fondo_m']:g} m (aprox.)")
    chips.append(f"{len(p.get('entradas', []))} canales de entrada")
    chips.append(f"{sum(s.get('cantidad', 1) for s in p.get('altavoces', []))} altavoces")
    add("title", "title", "",
        f'<h1 class="r">{_e(_acc(meta["nombre"]))}</h1><h2 class="r">Diseño de sonido: escenario, conexionado y distribución de equipos</h2>'
        f'<div class="chips r">{"".join(f"<span class=chip>{_e(c)}</span>" for c in chips)}</div>'
        '<div class="warn r">Borrador de diseño: las posiciones son estimadas y parte de los datos de los equipos está por verificar</div>')

    plan = diagrams.floor_plan_svg(p, uid="vp")
    if plan:
        add("plan", "plan", "Planta del local", plan, caps["plan"])
    detail = diagrams.stage_detail_svg(p, uid="vd")
    if detail:
        add("detail", "detail", "Escenario en detalle", detail, caps["detail"])
    add("flow", "flow", "Conexionado de señal", flow_svg, caps["flow"])

    halves = [("Red de audio", diagrams.flow_svg(cabling.network_mermaid(p), "#0369a1", uid="vn", **VIDEO_FLOW))]
    if any(c["vista"] == "potencia" for c in cabling.connections(p)):
        halves.append(("Alimentación eléctrica", diagrams.flow_svg(cabling.power_mermaid(p), "#b45309", uid="vw", **VIDEO_FLOW)))
    top = ["0", "50%"]
    add("dual", "dual", "Red de audio y alimentación",
        "".join(f'<div class="half" style="top:{top[i] if len(halves) > 1 else "0"};{"height:100%" if len(halves) == 1 else ""}"><h3>{_e(t)}</h3>{s}</div>'
                for i, (t, s) in enumerate(halves)), caps["dual"])

    bars = _bars(p)
    if bars:
        def bar(b: dict[str, Any]) -> str:
            pct = b["used"] / b["cap"] if b["cap"] else 0
            cls = "full" if b["used"] > b["cap"] else ("hi" if pct >= 0.85 else "")
            return (f'<div class="bar" data-used="{b["used"]}" data-cap="{b["cap"]}"><div class="lbl"><span>{_e(b["label"])}</span><b class="cnt"></b></div>'
                    f'<div class="track"><div class="fill {cls}"></div></div><div class="det">{_e(b["det"])}</div></div>')
        add("bars", "bars", "Capacidad del sistema", f'<div class="bars">{"".join(bar(b) for b in bars)}</div>', caps["bars"])

    left = "".join(f'<div class="li {f.level}">{_e(_acc(_cut(f"{f.area}: {f.message}", 175)))}</div>' for f in open_items[:5]) or '<div class="li">Sin avisos.</div>'
    pend = p.get("pendientes", [])
    right = "".join(f'<div class="li p">{_e(_acc(_cut(x, 150)))}</div>' for x in pend[:4])
    if len(pend) > 4:
        right += f'<div class="more">y {len(pend) - 4} pendientes más en el informe</div>'
    state = (f'<div class="state"><b>Datos de equipos:</b> {counts["verificado"]} verificados, {counts["a_verificar"]} por verificar y '
             f'{counts["orientativo"]} orientativos. Solo los verificados se contrastaron con la página oficial del fabricante.</div>')
    add("summary", "summary", "Resumen y pendientes",
        f'<div class="sum"><div><h3>Hallazgos abiertos ({len(open_items)})</h3>{left}</div><div><h3>Pendientes ({len(pend)})</h3>{right}</div>{state}</div>',
        caps["summary"])

    timing = narration.plan_timing([{"id": s["id"], "bdur": s["bdur"], "captions": s["caps"]} for s in sc], clip_durations) if clip_durations else {}
    t = 0.0
    script: list[dict[str, Any]] = []
    for s in sc:
        tm = timing.get(s["id"])
        starts = tm["starts"] if tm else [c[0] for c in s["caps"]]
        s["t0"], s["dur"], s["k"] = round(t, 3), round(tm["dur"] if tm else s["bdur"], 3), round(tm["k"] if tm else 1.0, 4)
        s["captions"] = [[round(st, 3), c[1]] for st, c in zip(starts, s["caps"])]
        for i, (st, c) in enumerate(zip(starts, s["caps"])):
            script.append({"id": f"{s['id']}_{i}", "scene": s["id"], "i": i, "start": round(t + st, 3), "text": c[1], "say": narration.speakable(c[2] or c[1])})
        t += s["dur"]
        del s["caps"]

    return {"scenes": sc, "script": script, "front": "".join(front), "body": "".join(body), "duration": round(t, 3), "nombre": _acc(meta["nombre"])}


def video_html(p: dict[str, Any], story: dict[str, Any] | None = None) -> str:
    st = story or build_story(p)
    css = (ASSETS / "video.css").read_text(encoding="utf-8")
    js = (ASSETS / "video.js").read_text(encoding="utf-8").replace("</script", "<\\/script")
    data = json.dumps({"scenes": st["scenes"], "duration": st["duration"]}, ensure_ascii=False).replace("</", "<\\/")
    return (f'<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><title>Video - {_e(st["nombre"])}</title><style>{css}</style></head><body>'
            '<div id="wrap"><div id="stage"><div id="hdr"><div id="ttl"></div><div id="step"></div></div>'
            f'<div id="card">{st["body"]}</div>{st["front"]}<div id="cap"></div>'
            '<div id="foot">Posiciones estimadas a partir de lo descrito; no son medidas. Confirmar en sitio.</div><div id="prog"><i></i></div></div></div>'
            '<div id="ui"><button id="play">Reproducir</button><input id="slider" type="range" min="0" max="1000" value="0"><span id="tl"></span></div>'
            f'<script type="application/json" id="data">{data}</script><script>{js}</script></body></html>')


def script_text(story: dict[str, Any]) -> str:
    titles = {s["id"]: s["title"] for s in story["scenes"]}
    lines = ["Guion de la narración (lo que se dice y cuándo)", ""]
    for c in story["script"]:
        lines.append(f"[{narration.fmt(c['start'])}] {titles.get(c['scene'], c['scene'])}: {c['say']}")
    return "\n".join(lines) + "\n"


def find_ffmpeg() -> str | None:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    for pat in ("~/AppData/Local/Microsoft/WinGet/Packages/Gyan.FFmpeg*/**/bin/ffmpeg.exe", "C:/ffmpeg/bin/ffmpeg.exe", "C:/Program Files/ffmpeg/bin/ffmpeg.exe"):
        hits = glob.glob(os.path.expanduser(pat), recursive=True)
        if hits:
            return hits[0]
    return None


def check_tools() -> tuple[str, str]:
    node = shutil.which("node")
    if not node:
        raise VideoError("No se encontro Node.js (node). Instalalo para renderizar el video.")
    if not (TOOLS / "node_modules" / "playwright-core").exists():
        raise VideoError(f"Falta playwright-core. Ejecuta:  cd {TOOLS}  &&  npm install")
    ff = find_ffmpeg()
    if not ff:
        raise VideoError("No se encontro ffmpeg. Instalalo (winget install Gyan.FFmpeg) o ponlo en el PATH.")
    return node, ff


def _clip_id(voice: dict[str, str], say: str, rate: float = 1.0) -> str:
    key = f"{voice.get('engine', 'windows')}|{voice['name']}|{rate:g}|{say}"
    return "c" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]


def narrate_story(p: dict[str, Any], out: Path, voice_name: str | None = None, rate: float | None = None, log: Callable[[str], None] = print,
                  engine: str | None = None
                  ) -> tuple[dict[str, Any], list[tuple[Path, float]], dict[str, str]]:
    """Sintetiza la voz y devuelve la historia ajustada a su duracion, los clips con su instante y la voz usada."""
    base = build_story(p)
    voice = narration.pick_voice(narration.list_voices(engine), voice_name, engine)
    rate = narration.default_rate(voice.get("engine")) if rate is None else rate
    log(f"Narración con la voz {voice['name']} (motor {voice.get('engine', 'windows')}, {voice['lang']}), ritmo {rate:g}")
    items = {_clip_id(voice, c["say"], rate): c["say"] for c in base["script"]}
    paths = narration.synthesize(list(items.items()), voice, out / "narracion", rate=rate, log=log)
    durs: dict[str, list[float]] = {}
    for c in base["script"]:
        durs.setdefault(c["scene"], []).append(narration.clip_seconds(paths[_clip_id(voice, c["say"], rate)]))
    story = build_story(p, durs)
    placements = [(paths[_clip_id(voice, c["say"], rate)], c["start"]) for c in story["script"]]
    return story, placements, voice


def render_video(p: dict[str, Any], out_dir: str | Path, fps: int = 30, scale: float = 1.5, stills: list[float] | None = None,
                 narrate: bool = True, voice: str | None = None, rate: float | None = None, log: Callable[[str], None] = print,
                 engine: str | None = None) -> Path:
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    node, ff = check_tools()
    story, placements = build_story(p), None
    if narrate:
        try:
            story, placements, _ = narrate_story(p, out, voice, rate, log, engine)
        except narration.NarrationError as exc:
            if voice or engine:
                raise VideoError(str(exc)) from exc
            log(f"Aviso: el video se genera sin narración ({exc})")
    page = out / "video.html"
    page.write_text(video_html(p, story), encoding="utf-8")
    target = out / "video.mp4"
    silent = out / "video_sin_audio.mp4" if placements else target
    cmd = [node, str(TOOLS / "render.mjs"), "--html", str(page), "--scale", str(scale), "--fps", str(fps), "--ffmpeg", ff]
    if stills:
        cmd += ["--stills", ",".join(f"{t:g}" for t in stills), "--outdir", str(out)]
    else:
        cmd += ["--out", str(silent)]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", cwd=str(TOOLS))
    assert proc.stdout is not None
    for line in proc.stdout:
        log(line.rstrip())
    if proc.wait() != 0:
        raise VideoError("El render falló (ver mensajes anteriores).")
    if stills:
        return out
    if placements:
        try:
            wav = narration.build_track(placements, story["duration"], out / "narracion.wav")
            narration.mux(ff, silent, wav, target)
        except narration.NarrationError as exc:
            raise VideoError(str(exc)) from exc
        silent.unlink(missing_ok=True)
        (out / "guion_narracion.txt").write_text(script_text(story), encoding="utf-8")
    return target
