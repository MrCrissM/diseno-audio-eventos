"""Cableado y BOM: deriva conexiones de un proyecto usando el catalogo (cables, conectores, redes, stands)."""

from __future__ import annotations

import csv
import io
import math
import re
from collections import defaultdict
from typing import Any

from . import acoustics as ac
from . import catalog

PROTO_CABLE = {
    "dante": "cat6-ethercon", "avb": "cat6-ethercon", "milan": "cat6-ethercon", "aes50": "cat5e-rj45",
    "madi": "madi-coax-bnc", "optocore": "fibra-opticalcon-duo", "gigaace": "cat6-ethercon",
    "dx": "cat6-ethercon", "twinlane": "cat6-ethercon", "analogico": "snake-multipar-socapex",
}
SWITCHED = {"dante", "avb", "milan"}
STAND_ALIAS = {"corto": "pie-corto", "clip": "clip-aro", "recto": "pie-recto", "sobremesa": "pie-sobremesa"}
SPEAKON_CHANNELS = {"speakon-nl2": 1, "speakon-nl4": 2, "speakon-nl8": 4}
DEFAULT_LEN = {"mic": 10.0, "instrumento": 2.0, "dsp": 5.0, "red": 50.0, "ampli": 5.0, "potencia": 10.0}


def _id(text: str) -> str:
    return re.sub(r"\W", "_", text)


def _cable(cable_id: str) -> dict[str, Any]:
    return catalog.get("cables", cable_id) or {"id": cable_id, "modelo": cable_id}


def _conn_label(connector_id: str | None) -> str:
    c = catalog.get("conectores", connector_id) if connector_id else None
    return c["modelo"] if c else (connector_id or "")


def _fill_link(c: dict[str, Any]) -> dict[str, Any]:
    """Completa los datos del cable (modelo, conectores) y la nota final (nota base + aviso de longitud + nota del proyecto)."""
    cab = _cable(c["cable"])
    max_len = cab.get("longitud_max_recomendada_m")
    warn = f"supera {max_len} m recomendados" if max_len and c["longitud_m"] > max_len else ""
    c.update({"cable": cab["id"], "cable_modelo": cab.get("modelo", cab["id"]), "conector_a": cab.get("conector_a"), "conector_b": cab.get("conector_b")})
    c["notas"] = "; ".join(n for n in (c["nota_base"], warn, c.get("ov", {}).get("notas", "")) if n)
    return c


def _link(view: str, src: str, dst: str, cable_id: str, length: float, note: str = "", uds: int = 1,
          fisico: bool = True, edit: list[Any] | None = None, key: str = "") -> dict[str, Any]:
    return _fill_link({"vista": view, "origen": src, "destino": dst, "cable": cable_id, "longitud_m": length,
                       "uds": uds, "fisico": fisico, "nota_base": note, "edit": edit, "key": key, "ov": {}})


def _apply_adjustments(p: dict[str, Any], links: list[dict[str, Any]]) -> None:
    """Ajustes del proyecto sobre las conexiones generadas (`ajustes_conexiones`, por clave estable): tipo de cable, longitud,
    unidades, nota adicional y ocultar. La longitud solo se toma del ajuste si la conexion no sale de un campo propio."""
    adj = p.get("ajustes_conexiones") or {}
    for c in links:
        ov = adj.get(c["key"]) if c["key"] else None
        if not isinstance(ov, dict) or not ov:
            continue
        c["ov"] = dict(ov)
        if ov.get("cable"):
            c["cable"] = ov["cable"]
        if ov.get("longitud_m") is not None and not c["edit"]:
            c["longitud_m"] = float(ov["longitud_m"])
        if ov.get("uds") is not None:
            c["uds"] = int(ov["uds"])
        if ov.get("omitir") is not None:
            c["fisico"] = not ov["omitir"]
        _fill_link(c)


def _speaker_cable(speaker: dict[str, Any]) -> tuple[str, int]:
    """Elige cable de altavoz por canales usados y seccion pedida; devuelve (id, conexiones)."""
    used = max(1, int(speaker.get("canales_usados", 1)))
    conn = "speakon-nl2" if used == 1 else ("speakon-nl4" if used <= 2 else "speakon-nl8")
    want = float(speaker.get("cable_mm2") or 2.5)
    cands = [c for c in catalog.load("cables").values() if c.get("tipo") == "altavoz" and c.get("conector_a") == conn]
    if not cands:
        return "altavoz-4x2.5-nl4", math.ceil(used / 2)
    best = min(cands, key=lambda c: (c.get("seccion_mm2", 0) < want, abs(c.get("seccion_mm2", 0) - want)))
    return best["id"], math.ceil(used / SPEAKON_CHANNELS[conn])


def connections(p: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    cons = p.get("consola", {}).get("modelo", "Consola FOH")
    sb = p.get("stagebox", {}).get("nombre") or p.get("stagebox", {}).get("modelo", "Stagebox")
    proto = (p.get("red_audio", {}).get("protocolo") or "analogico").lower()
    has_dsp = p.get("dsp", True)
    source = "Procesador / DSP" if has_dsp else f"{sb} (salidas)"
    pos = {id(e): i for i, e in enumerate(p.get("entradas", []))}
    for e in sorted(p.get("entradas", []), key=lambda x: x["ch"]):
        src = f"CH{e['ch']} {e.get('fuente', '')}".strip()
        sb_in = f"{e.get('stagebox') or sb} IN {e.get('stagebox_in', e['ch'])}"
        if e.get("tipo") == "di":
            di = f"{e.get('di') or 'DI'} (CH{e['ch']})"
            out.append(_link("senal", src, di, "instrumento-ts", e.get("cable_instrumento_m", DEFAULT_LEN["instrumento"]),
                             edit=["entradas", pos[id(e)], "cable_instrumento_m"], key=f"in:{e['ch']}:instr"))
            out.append(_link("senal", di, sb_in, "mic-xlr-balanceado", e.get("cable_m", DEFAULT_LEN["mic"]), edit=["entradas", pos[id(e)], "cable_m"],
                             key=f"in:{e['ch']}:xlr"))
        else:
            note = "+48 V" if e.get("phantom") else ""
            out.append(_link("senal", src, sb_in, "mic-xlr-balanceado", e.get("cable_m", DEFAULT_LEN["mic"]), note, edit=["entradas", pos[id(e)], "cable_m"],
                             key=f"in:{e['ch']}"))
    net_cable = PROTO_CABLE.get(proto, "cat6-ethercon")
    net_len = float(p.get("red_audio", {}).get("longitud_m", DEFAULT_LEN["red"]))
    if proto in SWITCHED:
        out.append(_link("senal", sb, cons, net_cable, net_len, f"{proto} via switch", fisico=False, key="net:sig"))
        out.append(_link("red", sb, "Switch de red", net_cable, 5.0, key="net:sw1"))
        out.append(_link("red", "Switch de red", cons, net_cable, net_len, edit=["red_audio", "longitud_m"], key="net:sw2"))
    else:
        out.append(_link("senal", sb, cons, net_cable, net_len, proto, edit=["red_audio", "longitud_m"], key="net"))
        out.append(_link("red", sb, cons, net_cable, net_len, proto, fisico=False, key="net:red"))
    if has_dsp:
        out.append(_link("senal", cons, "Procesador / DSP", "aes-ebu-xlr", DEFAULT_LEN["dsp"], "AES/EBU", key="dsp"))
    for a in p.get("amplificadores", []):
        amp_label = a["id"]
        out.append(_link("senal", source, amp_label, "mic-xlr-balanceado", DEFAULT_LEN["ampli"],
                         f"{a.get('canales', 2)} canal(es)", uds=a.get("canales", 2), key=f"amp:{a['id']}"))
    labels = {s["id"]: f"{s['id']} ({s.get('modelo', s['rol'])})" for s in p.get("altavoces", [])}
    for si, s in enumerate(p.get("altavoces", [])):
        if s.get("autoamplificado") or s.get("rol") == "linea_70v":
            dst = labels[s["id"]]
            prev = s.get("alimentado_desde")
            origin = labels.get(prev, source) if prev else source
            note = "autoamplificado" if s.get("autoamplificado") else "linea 70/100 V"
            if prev:
                note += "; XLR THRU en serie"
            out.append(_link("senal", origin, dst, "mic-xlr-balanceado", s.get("cable_m", DEFAULT_LEN["mic"]), note, edit=["altavoces", si, "cable_m"],
                             key=f"spk:{s['id']}"))
            continue
        cable_id, runs = _speaker_cable(s)
        amp = s.get("amplificador") or "DSP"
        out.append(_link("senal", amp, f"{s['id']} ({s.get('modelo', s['rol'])})", cable_id,
                         float(s.get("cable_m", 15)), f"{s.get('canales_usados', 1)} canal(es)", uds=runs, edit=["altavoces", si, "cable_m"],
                         key=f"spk:{s['id']}"))
    e_ = p.get("energia")
    if e_:
        breaker = e_.get("breaker_a", 16)
        feed = "potencia-5x6-cee32" if breaker >= 32 else "potencia-3x2.5-cee16"
        out.append(_link("potencia", "Acometida", "Distribucion", feed, 20.0,
                         f"{e_.get('voltaje_v', 230)} V / {breaker} A x {e_.get('circuitos', 1)} circuito(s)", key="pwr:feed"))
        for a in p.get("amplificadores", []):
            draw = ac.amp_mains_draw_w(a.get("potencia_total_w", 0)) / e_.get("voltaje_v", 230)
            out.append(_link("potencia", "Distribucion", a["id"], "potencia-3x2.5-schuko", DEFAULT_LEN["potencia"],
                             f"~{draw:.1f} A por unidad", uds=a.get("cantidad", 1), key=f"pwr:amp:{a['id']}"))
        out.append(_link("potencia", "Distribucion", cons, "potencia-3x1.5-schuko", DEFAULT_LEN["potencia"], key="pwr:cons"))
        out.append(_link("potencia", "Distribucion", sb, "potencia-3x1.5-schuko", DEFAULT_LEN["potencia"], key="pwr:sb"))
    iem = p.get("iem") or {}
    if iem.get("tipo") == "cableado" and iem.get("mezclas"):
        indiv = int(iem.get("amplificadores_individuales", 0))
        main_mix = int(iem["mezclas"]) - indiv
        amp = iem.get("amplificador", "Amplificador de auriculares")
        cable_len = float(iem.get("cable_m", DEFAULT_LEN["mic"]))
        out.append(_link("senal", f"{sb} (salidas)", amp, "linea-trs-balanceado", cable_len,
                         f"{main_mix} mezcla(s) de retorno", uds=main_mix, edit=["iem", "cable_m"], key="iem:main"))
        if indiv:
            out.append(_link("senal", f"{sb} (salidas)", f"{indiv} amplificadores individuales", "linea-trs-balanceado", cable_len,
                             "1 mezcla por amplificador", uds=indiv, edit=["iem", "cable_m"], key="iem:ind"))
    for xi, x in enumerate(p.get("enlaces", [])):
        out.append(_link(x.get("vista", "senal"), x["origen"], x["destino"], x["cable"], float(x.get("longitud_m", DEFAULT_LEN["mic"])),
                         x.get("notas", ""), int(x.get("uds", 1)), x.get("fisico", True), edit=["enlaces", xi, "longitud_m"], key=f"lnk:{xi}"))
    _apply_adjustments(p, out)
    return out


def cable_list_md(p: dict[str, Any]) -> str:
    rows = ["_Longitudes no indicadas en el proyecto usan valores por defecto: confirmar en sitio._", "", "| Vista | Origen | Destino | Cable | Conector A | Conector B | Long. m | Uds | Notas |", "|---|---|---|---|---|---|---|---|---|"]
    for c in connections(p):
        if not c["fisico"]:
            continue
        rows.append(f"| {c['vista']} | {c['origen']} | {c['destino']} | {c['cable_modelo']} | {_conn_label(c['conector_a'])} | "
                    f"{_conn_label(c['conector_b'])} | {c['longitud_m']:g} | {c['uds']} | {c['notas']} |")
    return "\n".join(rows)


def grouped_connections(p: dict[str, Any], view: str) -> list[tuple[tuple[str, str], list[dict[str, Any]]]]:
    """Conexiones de una vista agrupadas por (origen, destino), en el mismo orden en que se dibujan las flechas del diagrama."""
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for c in connections(p):
        if c["vista"] == view:
            grouped[(c["origen"], c["destino"])].append(c)
    return list(grouped.items())


def _mermaid(p: dict[str, Any], view: str, direction: str = "LR") -> str:
    lines = [f"flowchart {direction}"]
    seen: dict[str, str] = {}
    for (src, dst), links in grouped_connections(p, view):
        for name in (src, dst):
            seen.setdefault(name, _id(name))
        first = links[0]
        short = first["cable"]
        extra = f" x{len(links)}" if len(links) > 1 else ""
        uds = f" x{first['uds']}" if first["uds"] > 1 else ""
        lines.append(f'    {seen[src]}["{src}"] -->|"{short}{extra}{uds}, {first["longitud_m"]:g} m"| {seen[dst]}["{dst}"]')
    return "```mermaid\n" + "\n".join(lines) + "\n```"


def signal_mermaid(p: dict[str, Any]) -> str:
    return _mermaid(p, "senal")


def power_mermaid(p: dict[str, Any]) -> str:
    return _mermaid(p, "potencia", "TB")


def network_mermaid(p: dict[str, Any]) -> str:
    return _mermaid(p, "red")


def bom_rows(p: dict[str, Any]) -> list[list[Any]]:
    rows: list[list[Any]] = []
    mics: dict[str, int] = defaultdict(int)
    dis: dict[str, int] = defaultdict(int)
    stands: dict[str, int] = defaultdict(int)
    for e in p.get("entradas", []):
        if e.get("tipo") == "di":
            dis[e.get("di") or "DI"] += 1
        elif e.get("microfono"):
            mics[e["microfono"]] += 1
        st = e.get("stand")
        if st and st != "interno":
            item = catalog.get("stands", STAND_ALIAS.get(st, st))
            stands[item["modelo"] if item else st] += 1
    rows += [["Microfono", k, v, "ud", ""] for k, v in sorted(mics.items())]
    rows += [["DI", k, v, "ud", ""] for k, v in sorted(dis.items())]
    rows += [["Soporte", k, v, "ud", ""] for k, v in sorted(stands.items())]
    if p.get("consola"):
        rows.append(["Consola", p["consola"].get("modelo", "Consola"), 1, "ud", ""])
    for x in p.get("consolas_extra", []):
        rows.append(["Consola", x.get("modelo", x.get("ref", "Consola")), x.get("cantidad", 1), "ud", x.get("notas", "")])
    if p.get("stagebox"):
        rows.append(["Stagebox", p["stagebox"].get("nombre") or p["stagebox"].get("modelo", "Stagebox"), 1, "ud", ""])
    for x in p.get("stageboxes_extra", []):
        rows.append(["Stagebox", x.get("modelo", x.get("ref", "Stagebox")), x.get("cantidad", 1), "ud", x.get("notas", "")])
    iem = p.get("iem") or {}
    if iem.get("tipo") == "cableado":
        rows.append(["Amplificador de auriculares", iem.get("amplificador", "?"), iem.get("cantidad_amplificadores", 1), "ud",
                     f"{int(iem.get('mezclas', 0)) - int(iem.get('amplificadores_individuales', 0))} mezclas"])
        if iem.get("amplificadores_individuales"):
            rows.append(["Amplificador de auriculares", iem.get("modelo_individual", "Individual (modelo por confirmar)"),
                         iem["amplificadores_individuales"], "ud", "1 mezcla cada uno"])
    for x in p.get("ups", []):
        rows.append(["UPS", x.get("modelo", x.get("ref", "UPS")), x.get("cantidad", 1), "ud", x.get("notas", "")])
    for x in p.get("accesorios", []):
        rows.append(["Accesorio", x["modelo"], x.get("cantidad", 1), "ud", x.get("notas", "")])
    for a in p.get("amplificadores", []):
        rows.append(["Amplificador", a.get("modelo", a["id"]), a.get("cantidad", 1), "ud", a["id"]])
    for s in p.get("altavoces", []):
        rows.append(["Altavoz", s.get("modelo", s["rol"]), s.get("cantidad", 1), "ud", f"{s['id']} ({s['rol']})"])
    cables: dict[str, list[float]] = defaultdict(lambda: [0, 0.0])
    for c in connections(p):
        if not c["fisico"]:
            continue
        key = c["cable_modelo"]
        cables[key][0] += c["uds"]
        cables[key][1] += c["uds"] * c["longitud_m"]
    for name, (qty, meters) in sorted(cables.items()):
        rows.append(["Cable", name, int(qty), "ud", f"{meters:g} m en total"])
    return rows


def bom_csv(p: dict[str, Any]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["Categoria", "Descripcion", "Cantidad", "Unidad", "Notas"])
    w.writerows(bom_rows(p))
    return buf.getvalue()
