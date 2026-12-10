"""Informe HTML autocontenido (sin JavaScript ni recursos externos) de un proyecto."""

from __future__ import annotations

import html
from typing import Any

from . import cabling, catalog, diagrams, reports, rules

CSS = """
*{box-sizing:border-box}body{margin:0;font:14px/1.5 "Segoe UI",Arial,sans-serif;color:#0f172a;background:#f1f5f9}
nav{position:fixed;top:0;left:0;bottom:0;width:230px;background:#0f172a;color:#cbd5e1;padding:18px 14px;overflow:auto}
nav h2{font-size:13px;color:#fff;margin:0 0 10px}nav a{display:block;color:#cbd5e1;text-decoration:none;padding:4px 8px;border-radius:4px;font-size:13px}
nav a:hover{background:#1e293b;color:#fff}
main{margin-left:230px;padding:26px 34px;max-width:1500px}
h1{margin:0 0 4px;font-size:26px}h2{margin:34px 0 10px;font-size:20px;border-bottom:2px solid #cbd5e1;padding-bottom:4px}
.sub{color:#475569;margin-bottom:18px}
.cards{display:flex;flex-wrap:wrap;gap:12px;margin:16px 0}.card{background:#fff;border-radius:8px;padding:12px 18px;min-width:130px;box-shadow:0 1px 3px #0002}
.card b{display:block;font-size:24px}.card span{color:#64748b;font-size:12px}
.err b{color:#b91c1c}.warn b{color:#b45309}.ok b{color:#15803d}
table{border-collapse:collapse;width:100%;background:#fff;box-shadow:0 1px 3px #0002;font-size:13px}
th{background:#1e293b;color:#fff;text-align:left;padding:6px 9px;position:sticky;top:0}td{padding:5px 9px;border-top:1px solid #e2e8f0;vertical-align:top}
tr:nth-child(even) td{background:#f8fafc}
.badge{display:inline-block;padding:1px 8px;border-radius:10px;font-size:11px;font-weight:700;color:#fff}
.b-OK{background:#16a34a}.b-AVISO{background:#d97706}.b-ERROR{background:#dc2626}
.b-verificado{background:#16a34a}.b-a_verificar{background:#d97706}.b-orientativo{background:#64748b}
.fig{background:#fff;border-radius:8px;box-shadow:0 1px 3px #0002;padding:10px;overflow:auto;max-height:900px}
.note{background:#fef3c7;border-left:4px solid #d97706;padding:8px 12px;margin:10px 0;font-size:13px}
ul.pend li{margin:3px 0}code{background:#e2e8f0;padding:0 4px;border-radius:3px}
@media print{nav{display:none}main{margin:0;padding:0}.fig{max-height:none}}
"""

SECTIONS = [("resumen", "Resumen"), ("hallazgos", "Hallazgos"), ("planta", "Planta del local"), ("bloques", "Diagrama de bloques"),
            ("senal", "Conexionado de senal"), ("red", "Red de audio"), ("potencia", "Distribucion electrica"), ("escenario", "Stage plot"),
            ("retardos", "Retardos"), ("altavoces", "Altavoces"), ("inputs", "Input list"), ("patch", "Patch list"),
            ("cables", "Lista de cables"), ("bom", "BOM"), ("catalogo", "Estado de los datos"), ("pendientes", "Pendientes")]

FULL_TITLES = {"resumen": "Resumen", "hallazgos": "Hallazgos", "planta": "Planta del local", "bloques": "Diagrama de bloques",
               "senal": "Conexionado de senal (cable y longitud por tramo)", "red": "Red de audio", "potencia": "Distribucion electrica",
               "escenario": "Stage plot", "retardos": "Retardos (alineacion de tiempo)", "altavoces": "Altavoces y amplificacion",
               "inputs": "Input list", "patch": "Patch list", "cables": "Lista de cables", "bom": "BOM (lista de material)",
               "catalogo": "Estado de los datos de los equipos", "pendientes": "Pendientes por confirmar"}

REF_CATEGORY = [("consola", "consolas"), ("stagebox", "stageboxes")]


def _e(x: Any) -> str:
    return html.escape("" if x is None else str(x))


def _table(headers: list[str], rows: list[list[Any]], raw_cols: tuple[int, ...] = ()) -> str:
    out = ["<table><thead><tr>" + "".join(f"<th>{_e(h)}</th>" for h in headers) + "</tr></thead><tbody>"]
    for r in rows:
        out.append("<tr>" + "".join(f"<td>{c if i in raw_cols else _e(c)}</td>" for i, c in enumerate(r)) + "</tr>")
    out.append("</tbody></table>")
    return "".join(out)


def _md_table(md: str) -> str:
    lines = [l for l in md.splitlines() if l.startswith("|")]
    if len(lines) < 2:
        return ""
    cells = lambda l: [c.strip() for c in l.strip().strip("|").split("|")]
    return _table(cells(lines[0]), [cells(l) for l in lines[2:]])


def _fig(svg: str, empty: str = "Sin datos suficientes para este diagrama.") -> str:
    return f'<div class="fig">{svg}</div>' if svg else f'<p class="note">{_e(empty)}</p>'


def _badge(level: str) -> str:
    return f'<span class="badge b-{_e(level)}">{_e(level)}</span>'


def _used_refs(p: dict[str, Any]) -> list[tuple[str, str]]:
    refs: list[tuple[str, str]] = []
    for key, cat in REF_CATEGORY:
        if isinstance(p.get(key), dict) and p[key].get("ref"):
            refs.append((cat, p[key]["ref"]))
    for key, cat in (("consolas_extra", "consolas"), ("stageboxes_extra", "stageboxes"), ("amplificadores", "amplificadores"),
                     ("altavoces", "altavoces"), ("ups", "energia")):
        refs += [(cat, x["ref"]) for x in p.get(key, []) if x.get("ref")]
    for e in p.get("entradas", []):
        if e.get("microfono_ref"):
            refs.append(("microfonos", e["microfono_ref"]))
        if e.get("di_ref"):
            refs.append(("di", e["di_ref"]))
    if (p.get("iem") or {}).get("amplificador_ref"):
        refs.append(("iem", p["iem"]["amplificador_ref"]))
    seen: set[tuple[str, str]] = set()
    return [r for r in refs if not (r in seen or seen.add(r))]


def _catalog_rows(p: dict[str, Any]) -> list[list[Any]]:
    rows = []
    order = {"a_verificar": 0, "orientativo": 1, "verificado": 2}
    for cat, iid in _used_refs(p):
        item = catalog.get(cat, iid)
        if not item:
            rows.append([cat, iid, "NO EXISTE", _badge("ERROR"), "", ""])
            continue
        st = catalog.status(item)
        src = item.get("fuente_url")
        link = f'<a href="{_e(src)}">{_e(src)}</a> ({_e(item.get("fecha_verificacion", ""))})' if src else ""
        fields = ", ".join(item.get("campos_verificados", [])) or ""
        rows.append([cat, iid, catalog.label(item) or item.get("modelo", ""), f'<span class="badge b-{st}">{st}</span>', link, fields])
    rows.sort(key=lambda r: (order.get(str(r[3]).split("b-")[-1].split('"')[0], 3), r[0]))
    return rows


def _cards(p: dict[str, Any], counts: dict[str, int]) -> str:
    speakers = sum(s.get("cantidad", 1) for s in p.get("altavoces", []))
    iem = p.get("iem") or {}
    data = [("", len(p.get("entradas", [])), "canales de entrada"), ("", speakers, "altavoces"),
            ("", iem.get("mezclas", 0), "mezclas de retorno"), ("ok", counts[rules.OK], "OK"),
            ("warn", counts[rules.WARN], "avisos"), ("err", counts[rules.ERROR], "errores")]
    return '<div class="cards">' + "".join(f'<div class="card {c}"><b>{n}</b><span>{_e(t)}</span></div>' for c, n, t in data) + "</div>"


def report_sections(p: dict[str, Any], idp: str = "", uid: str = "") -> list[tuple[str, str, str]]:
    """Secciones del informe como (id, titulo, html). `idp` prefija los ids y `uid` hace unicos los ids internos de los SVG."""
    findings = rules.analyze(p)
    counts = {lvl: sum(1 for f in findings if f.level == lvl) for lvl in (rules.OK, rules.WARN, rules.ERROR)}
    order = {rules.ERROR: 0, rules.WARN: 1, rules.OK: 2}
    shown = sorted(findings, key=lambda f: order[f.level])
    out: list[tuple[str, str, str]] = []
    u = (lambda name: uid + name) if uid else (lambda name: "")

    textos = p.get("textos") or {}

    def sec(sid: str, title: str, body: str) -> None:
        out.append((idp + sid, textos.get("informe." + sid, title), body))

    sec("resumen", "Resumen",
        _cards(p, counts) + (f'<p>{_e(p["recinto"].get("notas", ""))}</p>' if p.get("recinto", {}).get("notas") else ""))
    sec("hallazgos", "Hallazgos", _table(["Nivel", "Area", "Detalle"], [[_badge(f.level), f.area, f.message] for f in shown], raw_cols=(0,)))
    plan = diagrams.floor_plan_svg(p, uid=u("pl"))
    venue = reports.venue_rows(p)
    sec("planta", "Planta del local", _fig(plan, "Define recinto.ancho_m y recinto.fondo_m para ver la planta.") + (_table(["Elemento", "Medida y ubicacion"], venue) if venue else ""))
    sec("bloques", "Diagrama de bloques", _fig(diagrams.flow_svg(reports.block_diagram_mermaid(p), uid=u("bl"))))
    sec("senal", "Conexionado de senal (cable y longitud por tramo)", _fig(diagrams.flow_svg(cabling.signal_mermaid(p), uid=u("sn"))))
    sec("red", "Red de audio", _fig(diagrams.flow_svg(cabling.network_mermaid(p), "#0369a1", uid=u("rd"))))
    if p.get("energia") or any(c["vista"] == "potencia" for c in cabling.connections(p)):
        sec("potencia", "Distribucion electrica", _fig(diagrams.flow_svg(cabling.power_mermaid(p), "#b45309", uid=u("pw"))))
    sec("escenario", "Stage plot", f'<div class="fig">{reports.stage_plot_svg(p)}</div>')
    delays = rules.compute_delays(p)
    sec("retardos", "Retardos (alineacion de tiempo)",
        _table(["ID", "Rol", "Dist. m", "Delay ms", "Nota"], [[d["id"], d["rol"], d["distancia_m"], d["delay_ms"], d["nota"]] for d in delays])
        if delays else "<p>Ningun altavoz con distancia_a_principal_m.</p>")
    sec("altavoces", "Altavoces y amplificacion", _md_table(reports.speakers_md(p)))
    sec("inputs", "Input list", _md_table(reports.input_list_md(p)))
    sec("patch", "Patch list", _md_table(reports.patch_md(p)))
    sec("cables", "Lista de cables",
        '<p class="note">Las longitudes no indicadas en el proyecto usan valores por defecto: confirmar en sitio.</p>'
        + _md_table(cabling.cable_list_md(p)))
    sec("bom", "BOM (lista de material)", _table(["Categoria", "Descripcion", "Cantidad", "Unidad", "Notas"], cabling.bom_rows(p)))
    sec("catalogo", "Estado de los datos de los equipos",
        '<p class="note">Solo <b>verificado</b> indica que las cifras se contrastaron con la pagina oficial del fabricante (fuente y fecha). '
        '<b>a_verificar</b> y <b>orientativo</b> son cifras de referencia: confirmar con la hoja de datos antes de especificar.</p>'
        + _table(["Categoria", "Id", "Equipo", "Estado", "Fuente", "Campos verificados"], _catalog_rows(p), raw_cols=(3, 4)))
    if p.get("pendientes"):
        sec("pendientes", "Pendientes por confirmar", '<ul class="pend">' + "".join(f"<li>{_e(x)}</li>" for x in p["pendientes"]) + "</ul>")
    return out


def report_head(p: dict[str, Any]) -> str:
    meta = p["meta"]
    return (f'<h1>{_e(meta["nombre"])}</h1><div class="sub">Tipo: <b>{_e(meta["tipo"])}</b> &middot; Fecha: {_e(meta.get("fecha") or "-")} '
            f'&middot; Version: {_e(meta.get("version", "1.0"))} &middot; Informe generado automaticamente</div>')


def html_report(p: dict[str, Any]) -> str:
    meta = p["meta"]
    sections = report_sections(p)
    short = dict(SECTIONS)
    textos = p.get("textos") or {}
    nav = "".join(f'<a href="#{i}">{_e(textos.get("informe." + i) or short.get(i, t))}</a>' for i, t, _ in sections)
    body = "".join(f'<h2 id="{i}">{_e(t)}</h2>{b}' for i, t, b in sections)
    return (f'<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{_e(meta["nombre"])}</title><style>{CSS}</style></head><body><nav><h2>Contenido</h2>{nav}</nav>'
            f'<main>{report_head(p)}{body}</main></body></html>')
