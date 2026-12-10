"""Dashboard HTML interactivo y autocontenido (sin internet): vistas, zoom/pan, filtros, busqueda y estado de datos."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

from . import cabling, catalog, diagrams, html_report, reports, rules

ASSETS = Path(__file__).resolve().parent / "assets"

TITLES = {"resumen": "Resumen", "hallazgos": "Hallazgos", "planta": "Planta del local", "detalle": "Escenario (detalle)", "bloques": "Diagrama de bloques",
          "senal": "Conexionado de senal", "red": "Red de audio", "potencia": "Distribucion electrica", "escenario": "Stage plot",
          "tablas": "Tablas", "equipos": "Equipos y estado de datos", "pendientes": "Pendientes"}


def _e(x: Any) -> str:
    return html.escape("" if x is None else str(x))


def _json_for_html(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False).replace("</", "<\\/").replace("<!--", "<\\!--")


def _speaker_info(p: dict[str, Any]) -> dict[str, dict[str, str]]:
    out = {}
    for s in p.get("altavoces", []):
        item = catalog.get("altavoces", s["ref"]) if s.get("ref") else None
        bits = [f"RMS {s['potencia_rms_w']:g} W"] if s.get("potencia_rms_w") else []
        if s.get("spl_max_db"):
            bits.append(f"SPL max {s['spl_max_db']:g} dB")
        if s.get("peso_kg"):
            bits.append(f"{s['peso_kg']:g} kg")
        if s.get("pos_m"):
            bits.append(f"pos ({s['pos_m'][0]:g}, {s['pos_m'][1]:g}) m")
        if s.get("alimentado_desde"):
            bits.append(f"recibe de {s['alimentado_desde']}")
        out[s["id"]] = {"modelo": s.get("modelo", ""), "rol": s["rol"], "estado": catalog.status(item) if item else "",
                        "detalle": " | ".join(bits)}
    return out


def _tables(p: dict[str, Any]) -> dict[str, dict[str, Any]]:
    sb = p.get("stagebox", {}).get("nombre", "Stagebox")
    ent = sorted(p.get("entradas", []), key=lambda x: x["ch"])
    cons = p.get("consola", {}).get("modelo", "Consola")
    delays = rules.compute_delays(p)
    return {
        "inputs": {"head": ["CH", "Fuente", "Mic / DI", "Tipo", "48 V", "Stagebox", "Entrada", "Notas"],
                   "rows": [[e["ch"], e.get("fuente", ""), e.get("microfono") or e.get("di") or "-", e.get("tipo", ""),
                             "+48" if e.get("phantom") else "", e.get("stagebox") or sb, e.get("stagebox_in", e["ch"]), e.get("notas", "")]
                            for e in ent]},
        "patch": {"head": ["CH", "Stagebox", "Entrada", "Fuente", "Consola"],
                  "rows": [[e["ch"], e.get("stagebox") or sb, e.get("stagebox_in", e["ch"]), e.get("fuente", ""), f"{cons} CH{e['ch']}"] for e in ent]},
        "speakers": {"head": ["ID", "Rol", "Modelo", "Cant.", "SPL max dB", "RMS W", "Alimentado desde", "Estado datos"],
                     "rows": [[s["id"], s["rol"], s.get("modelo", ""), s.get("cantidad", 1), s.get("spl_max_db", ""), s.get("potencia_rms_w", ""),
                               s.get("alimentado_desde") or s.get("amplificador") or "-",
                               catalog.status(catalog.get("altavoces", s["ref"])) if s.get("ref") and catalog.get("altavoces", s["ref"]) else ""]
                              for s in p.get("altavoces", [])]},
        "delays": {"head": ["ID", "Rol", "Dist. m", "Delay ms", "Nota"],
                   "rows": [[d["id"], d["rol"], d["distancia_m"], d["delay_ms"], d["nota"]] for d in delays]},
        "cables": {"head": ["Vista", "Origen", "Destino", "Cable", "Conector A", "Conector B", "Long. m", "Uds", "Notas"],
                   "rows": [[c["vista"], c["origen"], c["destino"], c["cable_modelo"], cabling._conn_label(c["conector_a"]),
                             cabling._conn_label(c["conector_b"]), c["longitud_m"], c["uds"], c["notas"]]
                            for c in cabling.connections(p) if c["fisico"]]},
        "bom": {"head": ["Categoria", "Descripcion", "Cantidad", "Unidad", "Notas"], "rows": cabling.bom_rows(p)},
        "catalog": {"head": ["Categoria", "Id", "Equipo", "Estado", "Fuente", "Fecha", "Campos verificados"], "rows": _catalog_rows(p)},
    }


def _catalog_rows(p: dict[str, Any]) -> list[list[Any]]:
    order = {"a_verificar": 0, "orientativo": 1, "verificado": 2}
    rows = []
    for cat, iid in html_report._used_refs(p):
        item = catalog.get(cat, iid)
        if not item:
            rows.append([cat, iid, "NO EXISTE", "ERROR", "", "", ""])
            continue
        rows.append([cat, iid, catalog.label(item) or item.get("modelo", ""), catalog.status(item), item.get("fuente_url", ""),
                     item.get("fecha_verificacion", ""), ", ".join(item.get("campos_verificados", []))])
    rows.sort(key=lambda r: (order.get(r[3], 3), r[0]))
    return rows


def _bar(label: str, used: int, cap: int, extra: str = "") -> str:
    pct = min(100, round(100 * used / cap)) if cap else 0
    cls = "full" if used > cap else ("hi" if pct >= 85 else "")
    return (f'<div><b>{_e(label)}</b>: {used} de {cap} ({pct} %){_e(extra)}<div class="bar"><i class="{cls}" style="width:{pct}%"></i></div></div>')


def _capacity_panel(p: dict[str, Any]) -> str:
    parts = []
    u = rules.stagebox_output_usage(p)
    if u:
        parts.append(_bar(f"Salidas de {u['name']}", u["used"], u["cap"],
                          f" - {u['heads']} cadenas de cajas, {u['passive']} a amplis, {u['mixes']} mezclas IEM"))
    iem = rules.iem_capacity(p)
    if iem and iem["cap"]:
        parts.append(_bar("Mezclas de retorno (IEM)", iem["mixes"], iem["cap"]))
    if (p.get("red_audio", {}).get("protocolo") or "").lower() == "aes50":
        total = sum(b.get("entradas", 0) for b in [p.get("stagebox", {})] + list(p.get("stageboxes_extra", [])))
        parts.append(_bar("Canales AES50 en cascada", total, 48))
    cons = p.get("consola", {}).get("entradas")
    if cons:
        parts.append(_bar("Canales de la consola", len(p.get("entradas", [])), cons))
    return '<div class="panel"><h3>Capacidad</h3>' + ("".join(parts) or "<p>Sin datos de capacidad.</p>") + "</div>"


def _viewer(vid: str, body: str, extra: str = "") -> str:
    tools = '<div class="tools"><button class="b" data-z="out">-</button><button class="b" data-z="in">+</button>' \
            '<button class="b" data-z="fit">Ajustar</button><button class="b" data-z="1">100 %</button></div>'
    return (f'<div class="viewer" id="{vid}">{tools}{extra}<div class="inner">{body}</div>'
            '<div class="hint">rueda: zoom &middot; arrastrar: mover</div></div>')


def _states(p: dict[str, Any]) -> dict[str, int]:
    st = {"verificado": 0, "a_verificar": 0, "orientativo": 0}
    for cat, iid in html_report._used_refs(p):
        item = catalog.get(cat, iid)
        if item:
            st[catalog.status(item)] += 1
    return st


def _table_block(tid: str, title: str) -> str:
    return (f'<div class="panel"><h3>{_e(title)} <small id="{tid}-n" style="color:var(--mut);font-weight:400"></small></h3>'
            f'<input class="q" data-t="{tid}" placeholder="Buscar en {_e(title.lower())}..." style="margin-bottom:8px;width:280px">'
            f'<div id="{tid}" style="overflow:auto"></div></div>')


def dashboard_html(p: dict[str, Any]) -> str:
    meta = p["meta"]
    findings = rules.analyze(p)
    counts = {lvl: sum(1 for f in findings if f.level == lvl) for lvl in (rules.OK, rules.WARN, rules.ERROR)}
    order = {rules.ERROR: 0, rules.WARN: 1, rules.OK: 2}
    findings = sorted(findings, key=lambda f: order[f.level])
    states = _states(p)
    iem = p.get("iem") or {}
    cards = [("", len(p.get("entradas", [])), "canales de entrada"), ("", sum(s.get("cantidad", 1) for s in p.get("altavoces", [])), "altavoces"),
             ("", iem.get("mezclas", 0), "mezclas de retorno"), ("ok", counts[rules.OK], "comprobaciones OK"),
             ("warn", counts[rules.WARN], "avisos"), ("err", counts[rules.ERROR], "errores"),
             ("ok", states["verificado"], "equipos verificados"), ("warn", states["a_verificar"] + states["orientativo"], "equipos sin verificar")]
    cards_html = '<div class="cards">' + "".join(f'<div class="card {c}"><b>{n}</b><span>{_e(t)}</span></div>' for c, n, t in cards) + "</div>"
    top = [f for f in findings if f.level != rules.OK][:6]
    top_html = ('<div class="panel"><h3>Lo mas importante</h3>' + ("<ul class='pend'>" + "".join(f"<li><span class='badge b-{f.level}'>{f.level}</span> {_e(f.area)}: {_e(f.message)}</li>" for f in top) + "</ul>"
                if top else "<p>Sin avisos.</p>") + "</div>")

    views: dict[str, str] = {}
    plan = diagrams.floor_plan_svg(p, uid="pl")
    views["planta"] = _viewer("v-planta", plan, '<div class="info" id="plan-info" hidden></div>') if plan else \
        '<p class="note">Define recinto.ancho_m y recinto.fondo_m para ver la planta.</p>'
    detail = diagrams.stage_detail_svg(p, uid="dt")
    if detail:
        views["detalle"] = _viewer("v-detalle", detail)
    views["bloques"] = _viewer("v-bloques", diagrams.flow_svg(reports.block_diagram_mermaid(p), uid="bl"))
    views["senal"] = _viewer("v-senal", diagrams.flow_svg(cabling.signal_mermaid(p), uid="sn"))
    views["red"] = _viewer("v-red", diagrams.flow_svg(cabling.network_mermaid(p), "#0369a1", uid="rd"))
    has_power = any(c["vista"] == "potencia" for c in cabling.connections(p))
    if has_power:
        views["potencia"] = _viewer("v-potencia", diagrams.flow_svg(cabling.power_mermaid(p), "#b45309", uid="pw"))
    views["escenario"] = _viewer("v-escenario", reports.stage_plot_svg(p))

    pend = p.get("pendientes", [])
    sections = {
        "resumen": cards_html + '<div class="grid2">' + _capacity_panel(p) + top_html + "</div>"
                   + (f'<div class="panel"><h3>Descripcion</h3><p>{_e(p["recinto"].get("notas", ""))}</p></div>' if p.get("recinto", {}).get("notas") else ""),
        "hallazgos": '<div class="chips" style="margin-bottom:10px">' + "".join(
            f'<span class="chip{" on" if l == "TODOS" else ""}" data-l="{l}">{l.capitalize() if l == "TODOS" else l}</span>' for l in ("TODOS", "ERROR", "AVISO", "OK"))
            + '<small id="find-n" style="margin-left:8px;color:var(--mut)"></small></div>'
            + '<input class="q" data-t="t-find" placeholder="Buscar en hallazgos..." style="margin-bottom:8px;width:280px"><div class="panel" id="t-find" style="overflow:auto"></div>',
        "tablas": _table_block("t-inputs", "Input list") + _table_block("t-patch", "Patch list") + _table_block("t-spk", "Altavoces")
                  + _table_block("t-delays", "Retardos") + _table_block("t-cables", "Lista de cables") + _table_block("t-bom", "BOM"),
        "equipos": '<p class="note">Solo <b>verificado</b> indica cifras contrastadas con la pagina oficial del fabricante (fuente y fecha). '
                   '<b>a_verificar</b> y <b>orientativo</b> son cifras de referencia: confirmar con la hoja de datos.</p>' + _table_block("t-cat", "Equipos del proyecto"),
        "pendientes": '<div class="panel"><ul class="pend">' + "".join(f"<li>{_e(x)}</li>" for x in pend) + "</ul></div>",
    }
    for k, v in views.items():
        sections[k] = v
    nav_order = ["resumen", "hallazgos", "planta", "detalle", "bloques", "senal", "red", "potencia", "escenario", "tablas", "equipos", "pendientes"]
    present = [k for k in nav_order if k in sections and (k != "pendientes" or pend)]
    badges = {"hallazgos": counts[rules.WARN] + counts[rules.ERROR], "pendientes": len(pend)}
    nav = "".join(f'<button class="nav" data-v="{k}"><span>{_e(TITLES[k])}</span>' + (f'<span class="cnt">{badges[k]}</span>' if badges.get(k) else "") + "</button>" for k in present)
    body = "".join(f'<section class="view" id="s-{k}">{sections[k]}</section>' for k in present)
    data = {"titles": {k: TITLES[k] for k in present}, "findings": [{"level": f.level, "area": f.area, "message": f.message} for f in findings],
            "tables": _tables(p), "speakers": _speaker_info(p)}
    css = (ASSETS / "dashboard.css").read_text(encoding="utf-8")
    js = (ASSETS / "dashboard.js").read_text(encoding="utf-8").replace("</script", "<\\/script")
    return (f'<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>Dashboard - {_e(meta["nombre"])}</title><style>{css}</style></head><body>'
            f'<aside><h1>{_e(meta["nombre"])}</h1><div class="ev">{_e(meta["tipo"])} &middot; v{_e(meta.get("version", "1.0"))}</div>{nav}'
            f'<div class="foot">Generado automaticamente</div></aside>'
            f'<main><header class="top"><h2 id="title"></h2><button class="b" id="dark">Modo oscuro</button><button class="b" id="print">Imprimir</button></header>{body}</main>'
            f'<script type="application/json" id="data">{_json_for_html(data)}</script><script>{js}</script></body></html>')
