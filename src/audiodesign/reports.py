"""Generacion de documentos: input list, patch, diagrama de bloques (Mermaid), stage plot (SVG), informe."""

from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Any

from . import cabling, model, rules


def _table(headers: list[str], rows: list[list[Any]]) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    for r in rows:
        out.append("| " + " | ".join("" if c is None else str(c) for c in r) + " |")
    return "\n".join(out)


def input_list_md(p: dict[str, Any]) -> str:
    rows = [[e["ch"], e.get("fuente"), e.get("microfono") or e.get("di") or "-", e.get("tipo"),
             "+48" if e.get("phantom") else "", e.get("stand", ""), e.get("posicion", ""), e.get("notas", "")]
            for e in sorted(p.get("entradas", []), key=lambda x: x["ch"])]
    return _table(["CH", "Fuente", "Mic/DI", "Tipo", "48V", "Soporte", "Posicion", "Notas"], rows)


def patch_md(p: dict[str, Any]) -> str:
    sb = p.get("stagebox", {}).get("nombre", "STAGEBOX")
    rows = [[e["ch"], f"{e.get('stagebox') or sb} IN {e.get('stagebox_in', e['ch'])}", e.get("fuente"),
             f"{p.get('consola', {}).get('modelo', 'Consola')} CH{e['ch']}"]
            for e in sorted(p.get("entradas", []), key=lambda x: x["ch"])]
    return _table(["CH", "Stagebox", "Fuente", "Consola"], rows)


def speakers_md(p: dict[str, Any]) -> str:
    rows = [[s["id"], s["rol"], s.get("modelo", ""), s.get("cantidad", 1), s["sensibilidad_db"],
             s["potencia_rms_w"], s.get("impedancia_ohm", 8), s.get("amplificador", "-")]
            for s in p.get("altavoces", [])]
    return _table(["ID", "Rol", "Modelo", "Cant.", "Sens. dB", "RMS W", "Ohm", "Ampli"], rows)


def _nid(text: str) -> str:
    return re.sub(r"\W", "_", str(text))


def block_diagram_mermaid(p: dict[str, Any]) -> str:
    lines = ["flowchart LR"]
    cons = p.get("consola", {}).get("modelo", "Consola FOH")
    stage = p.get("stagebox", {}).get("nombre", "Stagebox")
    red = p.get("red_audio", {}).get("protocolo") or "analogico"
    extra_boxes = p.get("stageboxes_extra", [])
    entradas = p.get("entradas", [])
    main_in = [e for e in entradas if not e.get("stagebox")]
    lines.append(f'    SRC["Fuentes ({len(main_in) if extra_boxes else len(entradas)} CH)"] --> SB["{stage}"]')
    for i, box in enumerate(extra_boxes):
        n = len([e for e in entradas if e.get("stagebox") and e["stagebox"] in str(box.get("modelo", ""))])
        label = f'Fuentes {box.get("modelo", "")} ({n} CH)' if n else f'Fuentes {box.get("modelo", "")}'
        lines.append(f'    SRCX{i}["{label}"] --> SBX{i}["{box.get("modelo", box.get("ref", "Stagebox"))}"]')
        lines.append(f'    SBX{i} -->|{red}| SB')
    lines.append(f'    SB -->|{red}| FOH["{cons}"]')
    for i, c in enumerate(p.get("consolas_extra", [])):
        lines.append(f'    FOH -->|{red}| CX{i}["{c.get("modelo", c.get("ref", "Consola"))}"]')
    has_dsp = p.get("dsp", True)
    if has_dsp:
        lines.append('    FOH --> DSP["Procesador de sistema / DSP"]')
        source = "DSP"
    else:
        source = "SB"
    amps = {a["id"]: _nid(a["id"]) for a in p.get("amplificadores", [])}
    for a in p.get("amplificadores", []):
        lines.append(f'    {source} -->|XLR| {amps[a["id"]]}["{a.get("modelo", a["id"])}"]')
    nodes = {s["id"]: _nid(s["id"]) for s in p.get("altavoces", [])}
    for s in p.get("altavoces", []):
        sid = nodes[s["id"]]
        label = f'{s["id"]}: {s.get("modelo", s["rol"])} x{s.get("cantidad", 1)}'
        prev = s.get("alimentado_desde")
        if prev and prev in nodes:
            lines.append(f'    {nodes[prev]} -->|THRU XLR| {sid}["{label}"]')
        elif s.get("amplificador") in amps:
            lines.append(f'    {amps[s["amplificador"]]} -->|Speakon| {sid}["{label}"]')
        else:
            lines.append(f'    {source} -->|XLR| {sid}["{label}"]')
    iem = p.get("iem") or {}
    if iem.get("tipo") == "cableado":
        indiv = int(iem.get("amplificadores_individuales", 0))
        main_mix = int(iem.get("mezclas", 0)) - indiv
        lines.append(f'    {source} -->|{main_mix} mezclas| IEMAMP["{iem.get("amplificador", "Amplificador de auriculares")}"]'
                     f' --> IEM["IEM cableado"]')
        if indiv:
            lines.append(f'    {source} -->|{indiv} mezclas| IEMIND["{indiv} amplificadores individuales"] --> IEM')
    elif iem:
        lines.append(f'    FOH --> MON["Consola de monitores"] --> IEM["IEM RF x{iem.get("canales_rf", 0)}"]')
    return "```mermaid\n" + "\n".join(lines) + "\n```"


def _grouped_stage_plot(p: dict[str, Any]) -> str:
    """Sin posiciones definidas: agrupa los canales por stagebox en cuadriculas. No representa la ubicacion real."""
    colors = {"mic": "#1f77b4", "mic_condensador": "#0891b2", "di": "#16a34a"}
    groups: dict[str, list[dict[str, Any]]] = {}
    for e in sorted(p.get("entradas", []), key=lambda x: x["ch"]):
        groups.setdefault(e.get("stagebox") or p.get("stagebox", {}).get("nombre", "Stagebox"), []).append(e)
    cols, cw, rh, pad = 5, 120, 62, 14
    width = sum(cols * cw + 2 * pad + 16 for _ in groups) + 16
    rows = max((-(-len(v) // cols) for v in groups.values()), default=1)
    height = rows * rh + 110
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
           'style="font-family:Segoe UI,Arial,sans-serif">']
    x0 = 16
    for name, items in groups.items():
        gw = cols * cw + 2 * pad
        out.append(f'<rect x="{x0}" y="30" width="{gw}" height="{rows * rh + 28}" rx="8" fill="#f8fafc" stroke="#64748b"/>')
        out.append(f'<text x="{x0 + gw / 2}" y="22" text-anchor="middle" font-size="13" font-weight="600" fill="#0f172a">{html.escape(name)} ({len(items)} CH)</text>')
        for i, e in enumerate(items):
            cx = x0 + pad + (i % cols) * cw + cw / 2
            cy = 62 + (i // cols) * rh
            out.append(f'<circle cx="{cx:.0f}" cy="{cy}" r="13" fill="{colors.get(e.get("tipo"), "#64748b")}"/>')
            out.append(f'<text x="{cx:.0f}" y="{cy + 4}" text-anchor="middle" font-size="11" fill="#fff" font-weight="700">{e["ch"]}</text>')
            label = html.escape(str(e.get("fuente", "")))[:20]
            out.append(f'<text x="{cx:.0f}" y="{cy + 27}" text-anchor="middle" font-size="10" fill="#0f172a">{label}</text>')
        x0 += gw + 16
    out.append(f'<text x="16" y="{height - 40}" font-size="11" fill="#b45309">Sin posiciones definidas (pos_escenario): canales agrupados por stagebox, '
               'no representa la ubicacion real de los musicos (que estan en el piso, fuera del escenario).</text>')
    out.append(f'<text x="16" y="{height - 22}" font-size="11" fill="#475569">Azul: micro dinamico/inalambrico. Turquesa: condensador (+48 V). Verde: caja directa.</text>')
    out.append("</svg>")
    return "\n".join(out)


def stage_plot_svg(p: dict[str, Any], width: int = 800, height: int = 500) -> str:
    """Stage plot esquematico. posicion_escenario: x,y en 0..1 (y=0 fondo, y=1 frente)."""
    if p.get("entradas") and not any(e.get("pos_escenario") for e in p["entradas"]):
        return _grouped_stage_plot(p)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
             f'<rect x="10" y="10" width="{width-20}" height="{height-60}" fill="#fafafa" stroke="#333"/>',
             f'<text x="{width/2}" y="{height-20}" text-anchor="middle" font-family="sans-serif" font-size="14">PUBLICO</text>']
    colors = {"mic": "#1f77b4", "mic_condensador": "#1f77b4", "di": "#2ca02c", "monitor": "#d62728", "linea": "#9467bd"}
    for e in p.get("entradas", []):
        pos = e.get("pos_escenario")
        if not pos:
            continue
        x = 20 + pos[0] * (width - 40)
        y = 20 + pos[1] * (height - 80)
        c = colors.get(e.get("tipo"), "#7f7f7f")
        parts.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="12" fill="{c}"/>')
        parts.append(f'<text x="{x:.0f}" y="{y+4:.0f}" text-anchor="middle" font-size="10" fill="#fff" font-family="sans-serif">{e["ch"]}</text>')
        parts.append(f'<text x="{x:.0f}" y="{y+26:.0f}" text-anchor="middle" font-size="10" font-family="sans-serif">{e.get("fuente", "")}</text>')
    for s in p.get("altavoces", []):
        pos = s.get("pos_escenario")
        if not pos:
            continue
        x = 20 + pos[0] * (width - 40)
        y = 20 + pos[1] * (height - 80)
        parts.append(f'<polygon points="{x-14:.0f},{y+10:.0f} {x+14:.0f},{y+10:.0f} {x:.0f},{y-10:.0f}" fill="#d62728"/>')
        parts.append(f'<text x="{x:.0f}" y="{y+24:.0f}" text-anchor="middle" font-size="10" font-family="sans-serif">{s["id"]}</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def venue_rows(p: dict[str, Any]) -> list[list[str]]:
    """Medidas y ubicaciones del local como filas [concepto, valor]. Origen: esquina de la pared del escenario; x de izquierda a derecha vista desde la consola."""
    r = p.get("recinto", {})
    g = lambda v: f"{v:g}"
    rows: list[list[str]] = []
    if r.get("ancho_m") and r.get("fondo_m"):
        rows.append(["Local", f"{g(r['ancho_m'])} x {g(r['fondo_m'])} m (aproximado)"])
    ce = model.ceiling(r)
    if ce:
        rows.append(["Altura del techo", f"{g(ce[0])} m" if ce[0] == ce[1] else f"{g(ce[0])} m en el centro, bajando hasta {g(ce[1])} m en los extremos (frente y fondo)"])
        vol = model.room_volume(r)
        if vol:
            rows.append(["Volumen aproximado", f"{vol:.0f} m3"])
    st = r.get("escenario")
    if st:
        rows.append(["Escenario", f"{g(st['ancho_m'])} x {g(st['fondo_m'])} m, al centro (desde x = {g(st['x_m'])} m); solo lo ocupa el pulpito"])
    pul = r.get("pulpito_m")
    if pul:
        size = f", {g(r['pulpito_ancho_m'])} x {g(r['pulpito_fondo_m'])} m" if r.get("pulpito_ancho_m") and r.get("pulpito_fondo_m") else ""
        rows.append(["Pulpito", f"x = {g(pul[0])} m, y = {g(pul[1])} m, sobre el escenario{size}"])
    z = r.get("zona_musicos")
    if z:
        side = ""
        if st:
            left = z["x_m"] + z["ancho_m"] / 2 < st["x_m"] + st["ancho_m"] / 2
            gap = max(st["x_m"] - (z["x_m"] + z["ancho_m"]), z["x_m"] - (st["x_m"] + st["ancho_m"]))
            side = f", {'a la izquierda' if left else 'a la derecha'} del escenario vista desde la FOH, fuera de el y separada {g(round(max(gap, 0), 1))} m"
        rows.append(["Zona de musicos", f"{g(z['ancho_m'])} x {g(z['fondo_m'])} m en el piso (x = {g(z['x_m'])} m, y = {g(z['y_m'])} m){side}"])
    sbp = model.stagebox_pos(r)
    if sbp and (z or st):
        rows.append(["Stagebox", f"x = {g(sbp[0])} m, y = {g(sbp[1])} m, junto a los musicos"])
    foh, cmp_ = r.get("foh_m"), r.get("compact_m")
    if foh:
        d = f", a {((foh[0] - pul[0]) ** 2 + (foh[1] - pul[1]) ** 2) ** 0.5:.0f} m del pulpito hacia el fondo" if pul else ""
        rows.append(["X32 FOH", f"x = {g(foh[0])} m, y = {g(foh[1])} m{d}"])
    if cmp_:
        d = f", a {((foh[0] - cmp_[0]) ** 2 + (foh[1] - cmp_[1]) ** 2) ** 0.5:.1f} m de la FOH (por detras y a la derecha, junto a la entrada central)" if foh else ""
        rows.append(["X32 Compact (transmision)", f"x = {g(cmp_[0])} m, y = {g(cmp_[1])} m{d}"])
    if r.get("audiencia"):
        near = f", a {g(r['distancia_min_audiencia_m'])} m o mas de musicos y altavoces" if r.get("distancia_min_audiencia_m") else ""
        rows.append(["Audiencia", f"{r['audiencia']} personas{near}"])
    return rows


def report_md(p: dict[str, Any]) -> str:
    meta = p["meta"]
    findings = rules.analyze(p)
    counts = {lvl: sum(1 for f in findings if f.level == lvl) for lvl in (rules.OK, rules.WARN, rules.ERROR)}
    out = [f"# {meta['nombre']}",
           f"Tipo: **{meta['tipo']}** | Fecha: {meta.get('fecha', '-')} | Version: {meta.get('version', '1.0')}",
           "",
           f"## Resumen de validacion\nOK: {counts[rules.OK]} | AVISOS: {counts[rules.WARN]} | ERRORES: {counts[rules.ERROR]}",
           "",
           "## Hallazgos"]
    order = {rules.ERROR: 0, rules.WARN: 1, rules.OK: 2}
    out += [f"- {f}" for f in sorted(findings, key=lambda f: order[f.level])]
    venue = venue_rows(p)
    if venue:
        out += ["", "## Medidas y ubicaciones del local", _table(["Elemento", "Medida y ubicacion"], venue)]
    out += ["", "## Diagrama de bloques", block_diagram_mermaid(p), "", "## Altavoces y amplificacion", speakers_md(p)]
    delays = rules.compute_delays(p)
    if delays:
        out += ["", "## Retardos (alineacion de tiempo)",
                _table(["ID", "Rol", "Dist. m", "Delay ms", "Nota"],
                       [[d["id"], d["rol"], d["distancia_m"], d["delay_ms"], d["nota"]] for d in delays])]
    out += ["", "## Input list", input_list_md(p), "", "## Patch list", patch_md(p)]
    out += ["", "## Cableado de senal", cabling.signal_mermaid(p), "", "## Red de audio", cabling.network_mermaid(p)]
    if p.get("energia"):
        out += ["", "## Distribucion electrica", cabling.power_mermaid(p)]
    out += ["", "## Lista de cables", cabling.cable_list_md(p)]
    if p.get("pendientes"):
        out += ["", "## Pendientes por confirmar"] + [f"- {x}" for x in p["pendientes"]]
    return "\n".join(out) + "\n"


def write_all(p: dict[str, Any], outdir: str | Path) -> list[Path]:
    from . import dashboard, html_report

    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    files = {
        "informe.md": report_md(p),
        "input_list.md": input_list_md(p) + "\n",
        "patch_list.md": patch_md(p) + "\n",
        "diagrama_bloques.md": block_diagram_mermaid(p) + "\n",
        "stage_plot.svg": stage_plot_svg(p),
        "cableado_senal.md": cabling.signal_mermaid(p) + "\n",
        "cableado_red.md": cabling.network_mermaid(p) + "\n",
        "cableado_potencia.md": cabling.power_mermaid(p) + "\n",
        "lista_cables.md": cabling.cable_list_md(p) + "\n",
        "bom.csv": cabling.bom_csv(p),
        "informe.html": html_report.html_report(p),
    }
    written = []
    for name, content in files.items():
        path = out / name
        path.write_text(content, encoding="utf-8")
        written.append(path)
    path = out / "dashboard.html"
    path.write_text(dashboard.dashboard_html(p, tour3d=True, media=dashboard.detect_media(out)), encoding="utf-8")
    written.append(path)
    return written
