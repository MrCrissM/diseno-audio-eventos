"""SVG autocontenido: diagramas de flujo (a partir del Mermaid que genera la herramienta) y planta del local."""

from __future__ import annotations

import html
import re
import textwrap
from typing import Any

from . import model

_NODE = re.compile(r'\s*([A-Za-z0-9_]+)(?:\["((?:[^"\\]|\\.)*)"\])?')
_EDGE = re.compile(r'\s*-->(?:\|"?([^|"]*)"?\|)?')
_IN_PORT = re.compile(r"^(.+) IN (\d+)$")

CHAR_W = 6.1
LINE_H = 14
FONT = "font-family:Segoe UI,Arial,sans-serif"


def _uniq(svg: str, uid: str, ids: tuple[str, ...]) -> str:
    """Hace unicos los ids de marcadores/clips: con varias vistas en un mismo HTML un id repetido deja sin flechas a las vistas ocultas."""
    if not uid:
        return svg
    for name in ids:
        svg = svg.replace(f'id="{name}"', f'id="{name}{uid}"').replace(f"url(#{name})", f"url(#{name}{uid})")
    return svg


def _esc(text: Any) -> str:
    return html.escape(str(text), quote=True)


def parse_flowchart(text: str) -> tuple[dict[str, str], list[tuple[str, str, str]]]:
    nodes: dict[str, str] = {}
    edges: list[tuple[str, str, str]] = []

    def register(m: re.Match[str]) -> str:
        nid, label = m.group(1), m.group(2)
        if label is not None:
            nodes[nid] = label.replace('\\"', '"')
        else:
            nodes.setdefault(nid, nid)
        return nid

    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith(("```", "flowchart", "graph")):
            continue
        m = _NODE.match(line)
        if not m:
            continue
        prev = register(m)
        pos = m.end()
        while True:
            e = _EDGE.match(line, pos)
            if not e:
                break
            n = _NODE.match(line, e.end())
            if not n:
                break
            cur = register(n)
            edges.append((prev, cur, (e.group(1) or "").strip()))
            prev, pos = cur, n.end()
    return nodes, edges


def collapse_ports(nodes: dict[str, str], edges: list[tuple[str, str, str]]) -> tuple[dict[str, str], list[tuple[str, str, str]]]:
    """Agrupa los nodos 'S32 IN 7' en el nodo de su stagebox para que el diagrama no tenga un nodo por canal."""
    remap: dict[str, tuple[str, str]] = {}
    for nid, label in nodes.items():
        m = _IN_PORT.match(label)
        if not m:
            continue
        prefix = m.group(1)
        target = next((t for t, tl in nodes.items() if not _IN_PORT.match(tl) and (tl == prefix or tl.startswith(prefix + " "))), None)
        if target:
            remap[nid] = (target, m.group(2))
    if not remap:
        return nodes, edges
    new_edges = []
    for s, d, lab in edges:
        if d in remap:
            target, port = remap[d]
            new_edges.append((s, target, f"{lab} > IN {port}" if lab else f"IN {port}"))
        elif s in remap:
            new_edges.append((remap[s][0], d, lab))
        else:
            new_edges.append((s, d, lab))
    new_nodes = {k: v for k, v in nodes.items() if k not in remap}
    return new_nodes, new_edges


def _overlap(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _wrap(label: str, width: int = 26, max_lines: int = 3) -> list[str]:
    lines = textwrap.wrap(label, width, break_long_words=True) or [label]
    if len(lines) > max_lines:
        lines = lines[: max_lines - 1] + [lines[max_lines - 1][: max(width - 3, 4)] + "..."]
    return lines


def _layers(nodes: dict[str, str], edges: list[tuple[str, str, str]]) -> dict[str, int]:
    succ: dict[str, list[str]] = {n: [] for n in nodes}
    for s, d, _ in edges:
        succ.setdefault(s, []).append(d)
    state: dict[str, int] = {}
    back: set[tuple[str, str]] = set()

    def dfs(u: str) -> None:
        state[u] = 1
        for v in succ.get(u, []):
            if state.get(v) == 1:
                back.add((u, v))
            elif v not in state:
                dfs(v)
        state[u] = 2

    for n in nodes:
        if n not in state:
            dfs(n)
    fwd = [(s, d) for s, d, _ in edges if (s, d) not in back and s != d]
    indeg = {n: 0 for n in nodes}
    for _, d in fwd:
        indeg[d] += 1
    layer = {n: 0 for n in nodes}
    queue = [n for n in nodes if indeg[n] == 0]
    while queue:
        u = queue.pop(0)
        for s, d in fwd:
            if s == u:
                layer[d] = max(layer[d], layer[u] + 1)
                indeg[d] -= 1
                if indeg[d] == 0:
                    queue.append(d)
    return layer


def flow_svg(text: str, edge_color: str = "#475569", uid: str = "", wrap: int = 26, max_lines: int = 3, min_gap: float = 70.0) -> str:
    nodes, edges = parse_flowchart(text)
    nodes, edges = collapse_ports(nodes, edges)
    if not nodes:
        return ""
    layer = _layers(nodes, edges)
    n_layers = max(layer.values()) + 1
    cols: list[list[str]] = [[] for _ in range(n_layers)]
    for n in nodes:
        cols[layer[n]].append(n)

    preds: dict[str, list[str]] = {n: [] for n in nodes}
    succs: dict[str, list[str]] = {n: [] for n in nodes}
    for s, d, _ in edges:
        if s in nodes and d in nodes:
            succs[s].append(d)
            preds[d].append(s)

    def reorder(col: list[str], ref: list[str], neigh: dict[str, list[str]]) -> None:
        idx = {n: i for i, n in enumerate(ref)}
        own = {n: i for i, n in enumerate(col)}

        def key(n: str) -> float:
            hits = [idx[m] for m in neigh[n] if m in idx]
            return sum(hits) / len(hits) if hits else float(own[n])

        col.sort(key=key)

    for _ in range(3):
        for li in range(1, n_layers):
            reorder(cols[li], cols[li - 1], preds)
        for li in range(n_layers - 2, -1, -1):
            reorder(cols[li], cols[li + 1], succs)

    size: dict[str, tuple[float, float, list[str]]] = {}
    for n, label in nodes.items():
        lines = _wrap(label, wrap, max_lines)
        w = max(70.0, max(len(x) for x in lines) * CHAR_W + 20)
        size[n] = (w, LINE_H * len(lines) + 12, lines)

    col_w = [max((size[n][0] for n in c), default=0) for c in cols]
    gaps = []
    for li in range(n_layers):
        labs = [len(lab) for s, d, lab in edges if s in layer and layer[s] == li and lab]
        gaps.append(max(min_gap, (max(labs) * 5.3 + 40) if labs else min_gap))
    x0 = [0.0] * n_layers
    cur = 20.0
    for li in range(n_layers):
        x0[li] = cur
        cur += col_w[li] + gaps[li]
    width = cur - gaps[-1] + 20

    GAP_Y = 16.0
    y: dict[str, float] = {}
    for li in range(n_layers):
        top = 20.0
        for n in cols[li]:
            y[n] = top
            top += size[n][1] + GAP_Y

    def relax(order: list[int], neigh: dict[str, list[str]]) -> None:
        for li in order:
            floor = 20.0
            for n in cols[li]:
                ns = [m for m in neigh[n] if m in y]
                want = (sum(y[m] + size[m][1] / 2 for m in ns) / len(ns) - size[n][1] / 2) if ns else y[n]
                y[n] = max(want, floor)
                floor = y[n] + size[n][1] + GAP_Y

    for _ in range(3):
        relax(list(range(1, n_layers)), preds)
        relax(list(range(n_layers - 2, -1, -1)), succs)
    shift = min(y.values()) - 20.0
    for n in y:
        y[n] -= shift
    height = max((y[n] + size[n][1] for n in nodes), default=40) + 20

    has_in = {d for _, d, _ in edges}
    has_out = {s for s, _, _ in edges}
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.0f}" height="{height:.0f}" viewBox="0 0 {width:.0f} {height:.0f}" style="{FONT}">',
           '<defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
           f'<path d="M0,0 L10,5 L0,10 z" fill="{edge_color}"/></marker></defs>']
    labels = []
    placed_labels: list[tuple[float, float, float, float]] = []
    for ei, (s, d, lab) in enumerate(edges):
        if s not in layer or d not in layer:
            continue
        sx, sy = x0[layer[s]] + size[s][0], y[s] + size[s][1] / 2
        tx, ty = x0[layer[d]], y[d] + size[d][1] / 2
        if layer[d] <= layer[s]:
            continue
        dx = (tx - sx) * 0.5
        out.append(f'<path class="e" data-i="{ei}" data-l="{layer[d]}" pathLength="1" d="M{sx:.1f},{sy:.1f} C{sx + dx:.1f},{sy:.1f} {tx - dx:.1f},{ty:.1f} {tx:.1f},{ty:.1f}" fill="none" '
                   f'stroke="{edge_color}" stroke-width="1.1" marker-end="url(#arr)" opacity="0.8"/>')
        if lab:
            bx, by = (sx + tx) / 2, (sy + ty) / 2
            lw = len(lab) * 5.2 + 6
            by -= 3
            for _ in range(10):
                if any(_overlap((bx - lw / 2, by - 10, bx + lw / 2, by + 3), q) for q in placed_labels):
                    by += 12
                else:
                    break
            placed_labels.append((bx - lw / 2, by - 10, bx + lw / 2, by + 3))
            labels.append(f'<text class="el" data-i="{ei}" data-l="{layer[d]}" x="{bx:.1f}" y="{by:.1f}" font-size="9.5" fill="#334155" text-anchor="middle" '
                          f'style="paint-order:stroke;stroke:#fff;stroke-width:3px">{_esc(lab)}</text>')
    for n, label in nodes.items():
        w, h, lines = size[n]
        x = x0[layer[n]]
        if n not in has_in and n in has_out:
            fill, stroke = "#dbeafe", "#3b82f6"
        elif n in has_in and n not in has_out:
            fill, stroke = "#dcfce7", "#16a34a"
        else:
            fill, stroke = "#f1f5f9", "#64748b"
        out.append(f'<g class="n" data-l="{layer[n]}" data-n="{_esc(label)}"><rect x="{x:.1f}" y="{y[n]:.1f}" width="{w:.1f}" height="{h:.1f}" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>')
        for i, line in enumerate(lines):
            out.append(f'<text x="{x + w / 2:.1f}" y="{y[n] + 6 + LINE_H * (i + 1) - 3:.1f}" font-size="11" text-anchor="middle" fill="#0f172a">{_esc(line)}</text>')
        out.append("</g>")
    out += labels
    out.append("</svg>")
    return _uniq("\n".join(out), uid, ("arr",))


ROLE_STYLE = {"main": ("#dc2626", "Main"), "sub": ("#1e293b", "Sub"), "out_fill": ("#ea580c", "Out fill"),
              "side_fill": ("#ea580c", "Side fill"), "front_fill": ("#ca8a04", "Front fill"),
              "delay": ("#ea580c", "Delay"), "monitor": ("#7c3aed", "Monitor"), "linea_70v": ("#64748b", "Linea 70 V")}

GROUP_COLORS = ["#2563eb", "#7c3aed", "#0891b2", "#16a34a", "#ca8a04", "#ea580c", "#db2777", "#475569", "#0d9488"]
HALO = 'style="paint-order:stroke;stroke:{c};stroke-width:3px"'


def stage_groups(p: dict[str, Any]) -> list[dict[str, Any]]:
    """Agrupa los canales por entradas[].grupo (excluye Oradores): [{nombre, canales, color}]."""
    order: list[str] = []
    count: dict[str, int] = {}
    for e in sorted(p.get("entradas", []), key=lambda x: x["ch"]):
        g = e.get("grupo")
        if not g or g.lower().startswith("orador"):
            continue
        if g not in count:
            order.append(g)
            count[g] = 0
        count[g] += 1
    return [{"nombre": g, "canales": count[g], "color": GROUP_COLORS[i % len(GROUP_COLORS)]} for i, g in enumerate(order)]


def near_stage_m(r: dict[str, Any]) -> float:
    """Distancia horizontal al centro del escenario hasta la que una caja se considera 'junto al escenario' (el resto son cajas de los extremos)."""
    w = r.get("ancho_m")
    return min(20.0, 0.35 * float(w)) if w else 20.0


def _plan_svg(p: dict[str, Any], region: tuple[float, float, float, float], scale: float, uid: str, detail: bool) -> str:
    r = p.get("recinto", {})
    w_m, d_m = r.get("ancho_m"), r.get("fondo_m")
    if not w_m or not d_m:
        return ""
    rx0, rx1, ry0, ry1 = region
    k = 1.0 if not detail else 1.5
    ml, mt, mr, mb = (60.0, 60.0, 30.0, 84.0) if not detail else (28.0, 24.0, 28.0, 84.0)
    W, H = (rx1 - rx0) * scale + ml + mr, (ry1 - ry0) * scale + mt + mb

    def X(m: float) -> float:
        return ml + (m - rx0) * scale

    def Y(m: float) -> float:
        return mt + (m - ry0) * scale

    px0, py0, px1, py1 = X(rx0), Y(ry0), X(rx1), Y(ry1)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.0f}" height="{H:.0f}" viewBox="0 0 {W:.0f} {H:.0f}" data-scale="{scale:g}" data-ox="{ml - rx0 * scale:.3f}" data-oy="{mt - ry0 * scale:.3f}" style="{FONT}">',
         f'<defs><clipPath id="plot"><rect x="{px0:.1f}" y="{py0:.1f}" width="{px1 - px0:.1f}" height="{py1 - py0:.1f}"/></clipPath>'
         '<marker id="a2" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">'
         '<path d="M0,0 L10,5 L0,10 z" fill="#475569"/></marker></defs>',
         '<g class="plotroom" clip-path="url(#plot)">',
         f'<rect class="room" x="{X(0):.1f}" y="{Y(0):.1f}" width="{w_m * scale:.1f}" height="{d_m * scale:.1f}" fill="#f8fafc" stroke="#0f172a" stroke-width="2"/>']

    st = r.get("escenario")
    pul = r.get("pulpito_m")
    foh = r.get("foh_m")
    cmp_ = r.get("compact_m")
    mz = r.get("zona_musicos")
    sbx = model.stagebox_pos(r)
    aud_top = model.audience_front_m(r)
    o.append(f'<rect class="aud" x="{X(0) + 1:.1f}" y="{Y(aud_top):.1f}" width="{w_m * scale - 2:.1f}" height="{(d_m - aud_top) * scale - 1:.1f}" fill="#e0f2fe" opacity="0.5"/>')

    boxes: list[tuple[float, float, float, float]] = []
    if pul and not detail:
        for ring in (10, 20, 30):
            o.append(f'<circle class="ring" cx="{X(pul[0]):.1f}" cy="{Y(pul[1]):.1f}" r="{ring * scale:.1f}" fill="none" stroke="#94a3b8" stroke-width="1" stroke-dasharray="4 4"/>')
    o.append("</g>")
    if pul and not detail:
        import math
        for ring in (10, 20, 30):
            ang = math.radians(38)
            tx, ty = X(pul[0]) - ring * scale * math.sin(ang), Y(pul[1]) + ring * scale * math.cos(ang)
            if ry0 <= pul[1] + ring * math.cos(ang) <= ry1 - 0.6:
                o.append(f'<text class="ringlbl" x="{tx:.1f}" y="{ty:.1f}" font-size="10" fill="#64748b" text-anchor="middle" {HALO.format(c="#e8f4fc")}>{ring} m</text>')
                boxes.append((tx - 14, ty - 11, tx + 14, ty + 3))

    if st:
        sx, sy, sw, sh = X(st["x_m"]), Y(0), st["ancho_m"] * scale, st["fondo_m"] * scale
        o.append(f'<rect class="stage" data-k="escenario" x="{sx:.1f}" y="{sy:.1f}" width="{sw:.1f}" height="{sh:.1f}" fill="#fde68a" stroke="#b45309" stroke-width="1.5" stroke-dasharray="6 3"/>')
        boxes.append((sx, sy, sx + sw, sy + sh))
        if detail:
            o.append(f'<text class="zlbl" x="{sx + sw / 2:.1f}" y="{sy + sh + 16:.1f}" font-size="12" fill="#92400e" text-anchor="middle" font-weight="700">Escenario ({st["ancho_m"]:g} x {st["fondo_m"]:g} m)</text>')
    if mz:
        zx, zy, zw, zh = X(mz["x_m"]), Y(mz["y_m"]), mz["ancho_m"] * scale, mz["fondo_m"] * scale
        o.append(f'<rect class="zone" data-k="musicos" x="{zx:.1f}" y="{zy:.1f}" width="{zw:.1f}" height="{zh:.1f}" fill="#bbf7d0" stroke="#16a34a" stroke-dasharray="3 3" opacity="0.95"/>')
        if detail:
            o.append(f'<text class="zlbl" x="{zx + 8:.1f}" y="{zy + 16:.1f}" font-size="12" fill="#166534" font-weight="700">Zona de musicos (en el piso)</text>')
            for i, g in enumerate(stage_groups(p)):
                yy = zy + 33 + i * 14.5
                if yy > zy + zh - 4:
                    break
                o.append(f'<g class="chip" data-i="{i}"><circle cx="{zx + 14:.1f}" cy="{yy - 3.5:.1f}" r="4.6" fill="{g["color"]}"/>'
                         f'<text x="{zx + 24:.1f}" y="{yy:.1f}" font-size="11" fill="#0f172a">{_esc(g["nombre"])} - {g["canales"]} CH</text></g>')
    if sbx and (st or mz):
        bw, bh = max(0.9 * scale, 15.0), max(0.55 * scale, 10.0)
        o.append(f'<rect class="stagebox" data-k="stagebox" x="{X(sbx[0]) - bw / 2:.1f}" y="{Y(sbx[1]) - bh / 2:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="2" fill="#6366f1" stroke="#312e81" stroke-width="1.2"/>')
        names = " + ".join([p.get("stagebox", {}).get("nombre") or "Stagebox"] + [b.get("modelo", "").split(" (")[0] for b in p.get("stageboxes_extra", [])])
        o.append(f'<text class="zlbl" data-k="stagebox" x="{X(sbx[0]):.1f}" y="{Y(sbx[1]) + bh / 2 + 12:.1f}" font-size="10" fill="#312e81" text-anchor="middle" font-weight="700" {HALO.format(c="#f8fafc")}>{_esc(names)}</text>')
        boxes.append((X(sbx[0]) - bw / 2, Y(sbx[1]) - bh / 2, X(sbx[0]) + bw / 2, Y(sbx[1]) + bh / 2 + 14))
    pw, pd = r.get("pulpito_ancho_m"), r.get("pulpito_fondo_m")
    if pul:
        hw, hd = ((pw * scale) / 2, (pd * scale) / 2) if pw and pd else (7 * k, 7 * k)
        o.append(f'<rect class="pulpit" data-k="pulpito" x="{X(pul[0]) - hw:.1f}" y="{Y(pul[1]) - hd:.1f}" width="{2 * hw:.1f}" height="{2 * hd:.1f}" fill="#7c2d12"/>')
        boxes.append((X(pul[0]) - hw - 1, Y(pul[1]) - hd - 1, X(pul[0]) + hw + 1, Y(pul[1]) + hd + 1))
        if detail:
            size = f" ({pw:g} x {pd:g} m)" if pw and pd else ""
            o.append(f'<text class="zlbl" x="{X(pul[0]) + hw + 8:.1f}" y="{Y(pul[1]) + 4:.1f}" font-size="12" fill="#7c2d12" font-weight="700">Pulpito{size}</text>')
            o.append(f'<text class="zlbl" x="{X(pul[0]) + hw + 8:.1f}" y="{Y(pul[1]) + 19:.1f}" font-size="10.5" fill="#7c2d12">oradores: 2 micros inalambricos</text>')

    pos = {s["id"]: (X(s["pos_m"][0]), Y(s["pos_m"][1])) for s in p.get("altavoces", []) if s.get("pos_m")}
    inside = {sid: (px0 - 1 <= x <= px1 + 1 and py0 - 1 <= y <= py1 + 1) for sid, (x, y) in pos.items()}
    for s in p.get("altavoces", []):
        prev = s.get("alimentado_desde")
        if prev not in pos or s["id"] not in pos:
            continue
        (x1, y1), (x2, y2) = pos[prev], pos[s["id"]]
        dist = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5 or 1.0
        cut = 11 * k
        if dist <= 2 * cut + 4:
            continue
        ux, uy = (x2 - x1) / dist, (y2 - y1) / dist
        a, b = (x1 + ux * cut, y1 + uy * cut), (x2 - ux * cut, y2 - uy * cut)
        o.append(f'<line class="chain" data-from="{_esc(prev)}" data-to="{_esc(s["id"])}" x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" '
                 'stroke="#ea580c" stroke-width="1.8" stroke-dasharray="5 3" marker-end="url(#a2)" clip-path="url(#plot)"/>')
    for sid, (x, y_) in pos.items():
        if inside[sid]:
            boxes.append((x - 10 * k, y_ - 10 * k, x + 10 * k, y_ + 10 * k))
    if foh:
        boxes.append((X(foh[0]) - 70, Y(foh[1]) - 11, X(foh[0]) + 16, Y(foh[1]) + 11))
    if cmp_:
        boxes.append((X(cmp_[0]) - 14, Y(cmp_[1]) - 9, X(cmp_[0]) + 150, Y(cmp_[1]) + 9))

    fs = 9.5 * (1.15 if detail else 1.0)
    labels: list[str] = []
    for s in p.get("altavoces", []):
        sid = s["id"]
        if sid not in pos:
            continue
        x, y_ = pos[sid]
        color = ROLE_STYLE.get(s["rol"], ("#334155", s["rol"]))[0]
        if inside[sid]:
            o.append(f'<g class="sp" data-id="{_esc(sid)}" style="cursor:pointer"><circle cx="{x:.1f}" cy="{y_:.1f}" r="{15 * k:.0f}" fill="#000" fill-opacity="0"/>')
            if s["rol"] == "sub":
                o.append(f'<rect x="{x - 8 * k:.1f}" y="{y_ - 8 * k:.1f}" width="{16 * k:.0f}" height="{16 * k:.0f}" fill="{color}" stroke="#fff"/>')
            else:
                o.append(f'<polygon points="{x - 9 * k:.1f},{y_ + 8 * k:.1f} {x + 9 * k:.1f},{y_ + 8 * k:.1f} {x:.1f},{y_ - 9 * k:.1f}" fill="{color}" stroke="#fff"/>')
            w = len(sid) * fs * 0.62 + 6
            cands = [(0.0, 16 * k + fs, "middle"), (0.0, -(14 * k), "middle"), (-(13 * k), fs * 0.35, "end"), (13 * k, fs * 0.35, "start"),
                     (0.0, 16 * k + fs + 13, "middle"), (0.0, -(14 * k) - 13, "middle")]
            chosen = cands[0]
            for dx, dy, anc in cands:
                tx, ty = x + dx, y_ + dy
                bx0 = tx - w / 2 if anc == "middle" else (tx - w if anc == "end" else tx)
                box = (bx0, ty - fs, bx0 + w, ty + 3)
                if not any(_overlap(box, b) for b in boxes) and px0 <= bx0 and bx0 + w <= px1:
                    chosen = (dx, dy, anc)
                    boxes.append(box)
                    break
            else:
                tx, ty = x + chosen[0], y_ + chosen[1]
                boxes.append((tx - w / 2, ty - fs, tx + w / 2, ty + 3))
            o.append(f'<text x="{x + chosen[0]:.1f}" y="{y_ + chosen[1]:.1f}" font-size="{fs:.1f}" text-anchor="{chosen[2]}" fill="#0f172a" font-weight="600" '
                     f'{HALO.format(c="#ffffff")}>{_esc(sid)}</text></g>')
        elif detail:
            side_left = x < px0
            ex = px0 + 8 if side_left else px1 - 8
            ty = max(py0 + 14, min(py1 - 6, y_)) - 17 * k
            txt = f"{'&#9664; ' if side_left else ''}{_esc(sid)} a {s['pos_m'][0]:g} m{'' if side_left else ' &#9654;'}"
            o.append(f'<g class="sp off" data-id="{_esc(sid)}"><text x="{ex:.1f}" y="{ty + 4:.1f}" font-size="10.5" font-weight="700" fill="{color}" '
                     f'text-anchor="{"start" if side_left else "end"}">{txt}</text></g>')
    o += labels

    if foh and not detail:
        o.append(f'<rect class="foh" data-k="foh" x="{X(foh[0]) - 14:.1f}" y="{Y(foh[1]) - 9:.1f}" width="28" height="18" rx="3" fill="#0ea5e9" stroke="#075985" stroke-width="1.5"/>')
        o.append(f'<text class="foh" data-k="foh" x="{X(foh[0]):.1f}" y="{Y(foh[1]) + 4:.1f}" font-size="10" fill="#fff" text-anchor="middle" font-weight="700">FOH</text>')
        o.append(f'<text class="foh" data-k="foh" x="{X(foh[0]) - 20:.1f}" y="{Y(foh[1]) + 4:.1f}" font-size="10" fill="#075985" text-anchor="end">X32 FOH</text>')
    if cmp_ and not detail:
        cx_, cy_ = X(cmp_[0]), Y(cmp_[1])
        if foh:
            o.append(f'<line class="cmpline" x1="{X(foh[0]) + 10:.1f}" y1="{Y(foh[1]) + 6:.1f}" x2="{cx_ - 6:.1f}" y2="{cy_ - 5:.1f}" stroke="#0369a1" stroke-width="1.2" stroke-dasharray="3 2"/>')
        o.append(f'<rect class="foh" data-k="compact" x="{cx_ - 12:.1f}" y="{cy_ - 7:.1f}" width="24" height="14" rx="3" fill="#7dd3fc" stroke="#075985" stroke-width="1.5"/>')
        o.append(f'<text class="foh" data-k="compact" x="{cx_ + 17:.1f}" y="{cy_ + 4:.1f}" font-size="10" fill="#075985">X32 Compact (transmision)</text>')
    if foh and pul:
        dist = ((foh[0] - pul[0]) ** 2 + (foh[1] - pul[1]) ** 2) ** 0.5
        if not detail:
            o.append(f'<line class="fohline" x1="{X(pul[0]):.1f}" y1="{Y(pul[1]) + hd + 3:.1f}" x2="{X(foh[0]):.1f}" y2="{Y(foh[1]) - 10:.1f}" stroke="#0369a1" stroke-width="1.2" marker-start="url(#a2)" marker-end="url(#a2)"/>')
            o.append(f'<text class="fohline" x="{X(foh[0]) + 8:.1f}" y="{(Y(pul[1]) + Y(foh[1])) / 2:.1f}" font-size="11" fill="#0369a1" font-weight="700" {HALO.format(c="#eaf4fc")}>{dist:.0f} m</text>')
        else:
            o.append(f'<line class="fohline" x1="{X(pul[0]):.1f}" y1="{Y(pul[1]) + hd + 4:.1f}" x2="{X(pul[0]):.1f}" y2="{py1 - 4:.1f}" stroke="#0369a1" stroke-width="1.4" stroke-dasharray="2 3" marker-end="url(#a2)"/>')
            o.append(f'<text class="fohline" x="{X(pul[0]) + 8:.1f}" y="{py1 - 8:.1f}" font-size="11" fill="#0369a1" font-weight="700">FOH a {dist:.0f} m del pulpito (X32 FOH + Compact)</text>')

    if not detail:
        o.append(f'<line x1="{X(0):.1f}" y1="{Y(0) - 22:.1f}" x2="{X(w_m):.1f}" y2="{Y(0) - 22:.1f}" stroke="#475569" marker-start="url(#a2)" marker-end="url(#a2)"/>')
        o.append(f'<text x="{X(w_m / 2):.1f}" y="{Y(0) - 28:.1f}" font-size="11" text-anchor="middle" fill="#334155">{w_m:g} m (aprox.)</text>')
        o.append(f'<line x1="{X(0) - 22:.1f}" y1="{Y(0):.1f}" x2="{X(0) - 22:.1f}" y2="{Y(d_m):.1f}" stroke="#475569" marker-start="url(#a2)" marker-end="url(#a2)"/>')
        o.append(f'<text x="{X(0) - 28:.1f}" y="{Y(d_m / 2):.1f}" font-size="11" text-anchor="middle" fill="#334155" transform="rotate(-90 {X(0) - 28:.1f} {Y(d_m / 2):.1f})">{d_m:g} m (aprox.)</text>')
        o.append(f'<text class="audlbl" x="{X(0) + 12:.1f}" y="{Y(aud_top) + 34:.1f}" font-size="13" fill="#0369a1" font-weight="700" {HALO.format(c="#e8f4fc")}>Audiencia ({r.get("audiencia", "?")} personas)</text>')
    else:
        bar = 5 * scale
        o.append(f'<line x1="{px0 + 12:.1f}" y1="{py1 - 14:.1f}" x2="{px0 + 12 + bar:.1f}" y2="{py1 - 14:.1f}" stroke="#334155" stroke-width="2"/>')
        o.append(f'<text x="{px0 + 12 + bar / 2:.1f}" y="{py1 - 20:.1f}" font-size="10" text-anchor="middle" fill="#334155">5 m</text>')

    ly = H - 52
    lx = X(rx0) if not detail else ml
    legend: list[tuple[str, str]] = []
    if not detail:
        legend = [("<rect x=\"{x}\" y=\"{y}\" width=\"12\" height=\"10\" fill=\"#fde68a\" stroke=\"#b45309\" stroke-dasharray=\"3 2\"/>", "Escenario"),
                  ("<rect x=\"{x}\" y=\"{y}\" width=\"12\" height=\"10\" fill=\"#bbf7d0\" stroke=\"#16a34a\" stroke-dasharray=\"3 2\"/>", "Musicos (en el piso)"),
                  ("<rect x=\"{x}\" y=\"{y}\" width=\"10\" height=\"10\" fill=\"#7c2d12\"/>", "Pulpito"),
                  ("<rect x=\"{x}\" y=\"{y}\" width=\"12\" height=\"8\" rx=\"2\" fill=\"#6366f1\"/>", "Stagebox")]
    for key in ("main", "out_fill", "sub"):
        color, name = ROLE_STYLE[key]
        legend.append((f"<rect x=\"{{x}}\" y=\"{{y}}\" width=\"11\" height=\"11\" fill=\"{color}\"/>" if key == "sub"
                       else f"<polygon points=\"{{x}},{{y2}} {{x2}},{{y2}} {{xm}},{{y}}\" fill=\"{color}\"/>", name))
    for svg_shape, name in legend:
        xx = lx
        o.append(svg_shape.format(x=f"{xx:.1f}", y=f"{ly - 6:.1f}", y2=f"{ly + 5:.1f}", x2=f"{xx + 12:.1f}", xm=f"{xx + 6:.1f}")
                 + f'<text x="{xx + 17:.1f}" y="{ly + 4:.1f}" font-size="10" fill="#334155">{name}</text>')
        lx += 22 + len(name) * 6 + 14
    o.append(f'<line x1="{lx:.1f}" y1="{ly:.1f}" x2="{lx + 26:.1f}" y2="{ly:.1f}" stroke="#ea580c" stroke-width="1.5" stroke-dasharray="5 3" marker-end="url(#a2)"/>')
    o.append(f'<text x="{lx + 32:.1f}" y="{ly + 4:.1f}" font-size="10" fill="#334155">cadena THRU</text>')
    o.append(f'<text x="{(X(rx0) if not detail else ml):.1f}" y="{H - 24:.1f}" font-size="10" fill="#b45309">Vista desde FOH mirando al escenario. Posiciones ESTIMADAS a partir de lo descrito, no medidas: confirmar en sitio.</text>')
    ce = model.ceiling(r)
    if ce and not detail:
        txt = f"{ce[0]:g} m" if ce[0] == ce[1] else f"{ce[0]:g} m al centro y {ce[1]:g} m en los extremos (frente y fondo)"
        o.append(f'<text class="ceil" x="{X(rx0):.1f}" y="{H - 9:.1f}" font-size="10" fill="#334155">Altura del techo: {txt}</text>')
    o.append("</svg>")
    return _uniq("\n".join(o), uid, ("a2", "plot"))


def plan_scale(r: dict[str, Any]) -> float:
    """Escala de la planta (px por metro): 11 para locales grandes; los chicos se dibujan mas grandes para que se lean las etiquetas."""
    return min(24.0, max(11.0, 780.0 / float(r["ancho_m"]))) if r.get("ancho_m") else 11.0


def floor_plan_svg(p: dict[str, Any], scale: float | None = None, uid: str = "") -> str:
    r = p.get("recinto", {})
    if not r.get("ancho_m") or not r.get("fondo_m"):
        return ""
    scale = plan_scale(r) if scale is None else scale
    return _plan_svg(p, (0.0, float(r["ancho_m"]), 0.0, float(r["fondo_m"])), scale, uid, False)


def stage_detail_svg(p: dict[str, Any], scale: float = 34.0, uid: str = "") -> str:
    """Escenario ampliado: zona de musicos, pulpito y las cajas cercanas. Las lejanas aparecen como flechas en el borde."""
    r = p.get("recinto", {})
    st = r.get("escenario")
    if not r.get("ancho_m") or not r.get("fondo_m") or not st:
        return ""
    near_sp = [s for s in p.get("altavoces", []) if s.get("pos_m") and abs(s["pos_m"][0] - (st["x_m"] + st["ancho_m"] / 2)) <= near_stage_m(r)]
    near = [s["pos_m"][0] for s in near_sp]
    mz = r.get("zona_musicos")
    xs = [st["x_m"], st["x_m"] + st["ancho_m"]] + near + ([mz["x_m"], mz["x_m"] + mz["ancho_m"]] if mz else [])
    lo, hi = min(xs) - 2.5, max(xs) + 2.5
    front = max([st["fondo_m"]] + [s["pos_m"][1] for s in near_sp] + ([mz["y_m"] + mz["fondo_m"]] if mz else []))
    y1 = min(float(r["fondo_m"]), front + max(3.5, r.get("distancia_min_audiencia_m", 2) + 2.5))
    return _plan_svg(p, (max(0.0, lo), min(float(r["ancho_m"]), hi), 0.0, y1), scale, uid, True)
