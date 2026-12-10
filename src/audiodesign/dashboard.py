"""Dashboard HTML interactivo y autocontenido (sin internet): resumen, planos, recorrido 3D, tablas, informe completo y descargas."""

from __future__ import annotations

import hashlib
import html
import json
import threading
from pathlib import Path
from typing import Any

from . import cabling, catalog, diagrams, editcfg, html_report, model, reports, rules, video3d

ASSETS = Path(__file__).resolve().parent / "assets"
_TX = threading.local()

TITLES = {"resumen": "Resumen", "recorrido": "Recorrido 3D", "hallazgos": "Hallazgos", "pendientes": "Pendientes",
          "planta": "Planta del local", "detalle": "Escenario (detalle)", "escenario": "Stage plot",
          "bloques": "Diagrama de bloques", "senal": "Conexionado de señal", "red": "Red de audio", "potencia": "Distribución eléctrica",
          "tablas": "Tablas", "equipos": "Equipos y estado de datos", "informe": "Informe completo", "archivos": "Videos y descargas",
          "proyecto": "Datos del proyecto"}
TITLES["equipamiento"] = "Equipamiento"
GROUPS: list[tuple[str | None, list[str]]] = [
    (None, ["resumen", "recorrido"]),
    ("Revisión", ["hallazgos", "pendientes"]),
    ("Planos", ["planta", "detalle", "escenario"]),
    ("Conexionado", ["bloques", "senal", "red", "potencia"]),
    ("Datos", ["proyecto", "equipamiento", "tablas", "equipos"]),
    ("Documentos", ["informe", "archivos"]),
]
EDIT_ONLY_VIEWS = ("proyecto", "equipamiento")
EDIT_FRAGMENTS = ("edit_auth.js", "edit_text.js", "edit_equip.js", "edit_diag.js")
TABLE_TABS = [("t-inputs", "Input list", "input_list"), ("t-patch", "Patch list", "patch_list"), ("t-spk", "Altavoces", "altavoces"),
              ("t-delays", "Retardos", "retardos"), ("t-cables", "Cables", "lista_cables"), ("t-bom", "BOM", "bom")]
# Columnas editables de cada tabla (modo editor). f: campo del JSON; t: tipo; cat: cifra del catalogo (solo si el altavoz no tiene ref);
# from: valor inicial leido de src; special: escritura con logica propia; pt: indice dentro de un punto (x, y).
EDIT_TABLES: dict[str, dict[str, Any]] = {
    "inputs": {"array": "entradas", "add": "canal", "del": True, "cols": {
        1: {"f": "fuente", "t": "text"}, 2: {"special": "equipo", "t": "text", "list": "equipos", "from": "eq"},
        3: {"f": "tipo", "t": "select", "opts": "tiposEntrada"}, 4: {"f": "phantom", "t": "bool"}, 5: {"f": "stagebox", "t": "text", "list": "stageboxes"},
        6: {"f": "stagebox_in", "t": "int"}, 7: {"f": "notas", "t": "text"}}},
    "patch": {"array": "entradas", "cols": {1: {"f": "stagebox", "t": "text", "list": "stageboxes"}, 2: {"f": "stagebox_in", "t": "int"},
                                          3: {"f": "fuente", "t": "text"}}},
    "speakers": {"array": "altavoces", "add": "altavoz", "del": True, "cols": {
        0: {"f": "id", "t": "text"}, 1: {"f": "rol", "t": "select", "opts": "roles"}, 2: {"f": "modelo", "t": "text"}, 3: {"f": "cantidad", "t": "int"},
        4: {"f": "spl_max_db", "t": "num", "cat": True}, 5: {"f": "potencia_rms_w", "t": "num", "cat": True},
        6: {"f": "alimentado_desde", "t": "select", "opts": "altIds", "from": "al"}, 8: {"f": "pos_m", "t": "point", "pt": 0},
        9: {"f": "pos_m", "t": "point", "pt": 1}}},
    "delays": {"array": "altavoces", "cols": {2: {"f": "distancia_a_principal_m", "t": "num"}}},
    "cables": {"cols": {6: {"t": "num", "via": "edit"}}},
}
DERIVED_NOTES = {
    "patch": "El patch se calcula del input list: se puede corregir aqui o en el input list.",
    "delays": "Los retardos se calculan con la distancia de cada caja; cambia la distancia y se recalcula todo.",
    "cables": "Solo se pueden cambiar las longitudes; el tipo de cable lo decide el diseno. Cada cambio de longitud actualiza BOM, diagramas e informe.",
    "bom": "El BOM se calcula del resto del proyecto: cambia los canales, altavoces o cables y se actualiza solo.",
}
PROJECT_FIELDS: list[tuple[str, str, list[tuple[str, list[Any], str, Any]]]] = [
    ("Proyecto", "Nombre y version que aparecen en todos los documentos.", [
        ("Nombre", ["meta", "nombre"], "text", None), ("Tipo de evento", ["meta", "tipo"], "select", ["concierto", "conferencia"]),
        ("Version", ["meta", "version"], "text", None), ("Fecha", ["meta", "fecha"], "text", None)]),
    ("Local y audiencia", "Medidas del local y de la audiencia. Alimentan la planta, el 3D y las comprobaciones.", [
        ("Audiencia (personas)", ["recinto", "audiencia"], "int", None), ("Ancho del local (m)", ["recinto", "ancho_m"], "num", None),
        ("Fondo del local (m)", ["recinto", "fondo_m"], "num", None), ("Distancia minima del publico a los equipos (m)", ["recinto", "distancia_min_audiencia_m"], "num", None),
        ("Distancia maxima del publico (m)", ["recinto", "distancia_max_audiencia_m"], "num", None),
        ("Distancia de la consola al pulpito (m)", ["recinto", "foh_a_pulpito_m"], "num", None),
        ("Altura del techo en el centro (m)", ["recinto", "altura_centro_m"], "num", None),
        ("Altura del techo en los extremos, frente y fondo (m)", ["recinto", "altura_extremos_m"], "num", None)]),
    ("Posiciones en la planta", "Origen: la esquina de la pared del escenario; x de izquierda a derecha vista desde la consola, y hacia el fondo.", [
        ("Escenario: x (m)", ["recinto", "escenario", "x_m"], "num", None), ("Escenario: ancho (m)", ["recinto", "escenario", "ancho_m"], "num", None),
        ("Escenario: fondo (m)", ["recinto", "escenario", "fondo_m"], "num", None), ("Escenario: medidas estimadas", ["recinto", "escenario", "estimado"], "bool", None),
        ("Zona de musicos: x (m)", ["recinto", "zona_musicos", "x_m"], "num", None), ("Zona de musicos: y (m)", ["recinto", "zona_musicos", "y_m"], "num", None),
        ("Zona de musicos: ancho (m)", ["recinto", "zona_musicos", "ancho_m"], "num", None), ("Zona de musicos: fondo (m)", ["recinto", "zona_musicos", "fondo_m"], "num", None),
        ("Zona de musicos: medidas estimadas", ["recinto", "zona_musicos", "estimado"], "bool", None),
        ("Pulpito (x, y en m)", ["recinto", "pulpito_m"], "point", None), ("Pulpito: ancho (m, opcional)", ["recinto", "pulpito_ancho_m"], "num", None),
        ("Pulpito: fondo (m, opcional)", ["recinto", "pulpito_fondo_m"], "num", None),
        ("Stagebox (x, y en m)", ["recinto", "stagebox_m"], "point", None),
        ("Consola FOH (x, y en m)", ["recinto", "foh_m"], "point", None), ("X32 Compact de transmision (x, y en m)", ["recinto", "compact_m"], "point", None)]),
    ("Equipos y red", "Nombres que se ven en los diagramas y modelo del catalogo de cada equipo.", [
        ("Consola (nombre)", ["consola", "modelo"], "text", None), ("Consola: modelo del catalogo", ["consola", "ref"], "select", "cat:consolas"),
        ("Stagebox (nombre)", ["stagebox", "nombre"], "text", None), ("Stagebox: modelo del catalogo", ["stagebox", "ref"], "select", "cat:stageboxes"),
        ("Protocolo de la red de audio", ["red_audio", "protocolo"], "select", "protocolos"),
        ("Longitud del enlace de red de audio (m)", ["red_audio", "longitud_m"], "num", None),
        ("Mezclas de retorno (IEM)", ["iem", "mezclas"], "int", None), ("Cable de retornos (m)", ["iem", "cable_m"], "num", None),
        ("Amplificador de retornos (nombre)", ["iem", "amplificador"], "text", None)]),
    ("Acustica y objetivos", "Condiciones de la sala y objetivos de nivel que usan las comprobaciones.", [
        ("Genero musical", ["recinto", "genero"], "text", None), ("Temperatura (C)", ["recinto", "temperatura_c"], "num", None),
        ("Nivel objetivo (dB SPL)", ["recinto", "spl_objetivo_db"], "num", None), ("Margen de nivel (dB)", ["recinto", "headroom_db"], "num", None),
        ("Volumen de la sala (m3)", ["recinto", "volumen_m3"], "num", None), ("Absorcion de la sala (m2)", ["recinto", "absorcion_m2"], "num", None),
        ("Subs en cardioide", ["recinto", "sub_cardioide"], "bool", None), ("Distancia sub a caja principal, horizontal (m)", ["recinto", "sub_a_main_horizontal_m"], "num", None),
        ("Distancia sub a caja principal, vertical (m)", ["recinto", "sub_a_main_vertical_m"], "num", None)]),
    ("Electricidad", "Acometida disponible: alimenta el calculo de la distribucion electrica.", [
        ("Tension (V)", ["energia", "voltaje_v"], "num", None), ("Interruptor (A)", ["energia", "breaker_a"], "num", None),
        ("Circuitos", ["energia", "circuitos"], "int", None), ("Otras cargas (W)", ["energia", "otros_w"], "num", None),
        ("Resistencia de tierra (ohm)", ["energia", "tierra_ohm"], "num", None)]),
    ("Conferencia", "Distancias y opciones del sistema de voz.", [
        ("Distancia d0 (m)", ["conferencia", "d0_m"], "num", None), ("Distancia d1 (m)", ["conferencia", "d1_m"], "num", None),
        ("Distancia d2 (m)", ["conferencia", "d2_m"], "num", None), ("Distancia d3 (m)", ["conferencia", "d3_m"], "num", None),
        ("Distancia d4 (m)", ["conferencia", "d4_m"], "num", None), ("Microfonos abiertos a la vez (NOM)", ["conferencia", "nom"], "int", None),
        ("Directividad del altavoz (Q)", ["conferencia", "q_altavoz"], "num", None), ("STI objetivo", ["conferencia", "sti_objetivo"], "num", None),
        ("Automezclador", ["conferencia", "automezclador"], "bool", None), ("Audioconferencia", ["conferencia", "audioconferencia"], "bool", None),
        ("Mix-minus", ["conferencia", "mix_minus"], "bool", None), ("Cancelacion de eco", ["conferencia", "aec"], "bool", None)]),
    ("Descripcion", "Texto libre que aparece en el resumen y en el informe.", [("Descripcion del local y el evento", ["recinto", "notas"], "textarea", None)]),
]
OPTIONAL_PANELS = {"Electricidad", "Conferencia"}

KNOWN_MEDIA = [("video_3d.mp4", "Recorrido 3D con narración", "video"), ("video.mp4", "Video explicativo con narración", "video"),
               ("informe.html", "Informe como documento independiente (HTML)", "archivo"), ("stage_plot.svg", "Stage plot (SVG)", "archivo"),
               ("bom.csv", "Lista de material (CSV)", "archivo")]

_I = {
    "resumen": '<rect x="3" y="3" width="7" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/><rect x="14" y="12" width="7" height="9" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/>',
    "recorrido": '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9L12 3z"/><path d="M4 7.5l8 4.5 8-4.5M12 12v9"/>',
    "hallazgos": '<path d="M12 3.5l9.5 16.5h-19L12 3.5z"/><path d="M12 10v4.5M12 17.4v.1"/>',
    "pendientes": '<path d="M9.5 6.5H20M9.5 12H20M9.5 17.5H20"/><path d="M3.8 6.4l1.2 1.2 2.2-2.4M3.8 11.9l1.2 1.2 2.2-2.4M3.8 17.4l1.2 1.2 2.2-2.4"/>',
    "planta": '<path d="M3 6.5l6-2.5 6 2.5 6-2.5v13.5l-6 2.5-6-2.5-6 2.5V6.5z"/><path d="M9 4v13.5M15 6.5V20"/>',
    "detalle": '<rect x="3" y="12" width="18" height="7" rx="1"/><path d="M7 12V8h10v4M12 8V5"/>',
    "escenario": '<rect x="3" y="4" width="18" height="12" rx="1.5"/><path d="M8 20h8M12 16v4"/><circle cx="12" cy="10" r="2"/>',
    "bloques": '<rect x="3" y="4" width="6" height="5" rx="1"/><rect x="15" y="4" width="6" height="5" rx="1"/><rect x="9" y="15" width="6" height="5" rx="1"/><path d="M6 9v3h12V9M12 12v3"/>',
    "senal": '<path d="M2.5 12H6l2.5-7 4 14 2.5-7h6.5"/>',
    "red": '<circle cx="12" cy="5" r="2"/><circle cx="5" cy="19" r="2"/><circle cx="19" cy="19" r="2"/><path d="M12 7v5M12 12l-6 5.2M12 12l6 5.2"/>',
    "potencia": '<path d="M13 2.5L4.5 13.5H11L10 21.5l8.5-11H12l1-8z"/>',
    "tablas": '<rect x="3" y="4.5" width="18" height="15" rx="1.5"/><path d="M3 9.5h18M3 14.5h18M9 4.5v15"/>',
    "equipos": '<rect x="6" y="3" width="12" height="18" rx="1.5"/><circle cx="12" cy="8" r="1.3"/><circle cx="12" cy="15" r="3"/>',
    "informe": '<path d="M6 3h8.5L19 7.5V21H6V3z"/><path d="M14 3v5h5M9 12.5h7M9 16.5h7"/>',
    "archivos": '<rect x="3" y="5" width="18" height="14" rx="1.5"/><path d="M10 9.5l5 2.5-5 2.5v-5z"/>',
    "menu": '<path d="M4 7h16M4 12h16M4 17h16"/>',
    "search": '<circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/>',
    "tema": '<path d="M20 14.5A8 8 0 019.5 4a8.5 8.5 0 1010.5 10.5z"/>',
    "print": '<path d="M7 8V3.5h10V8M7 17H4.5v-7h15v7H17"/><rect x="7" y="14" width="10" height="6.5"/>',
    "edit": '<path d="M4 20l1-4.5L16.5 4a2 2 0 013 3L8 18.5 4 20z"/><path d="M14.5 6l3.5 3.5"/>',
    "undo": '<path d="M9 7L4.5 11.5 9 16"/><path d="M5 11.5h9a5 5 0 010 10h-3"/>',
    "publish": '<path d="M12 15V4M7.5 8.5L12 4l4.5 4.5"/><path d="M4.5 15v4.5h15V15"/>',
    "proyecto": '<path d="M4 6h16M4 12h16M4 18h16"/><circle cx="9" cy="6" r="1.8"/><circle cx="15" cy="12" r="1.8"/><circle cx="8" cy="18" r="1.8"/>',
    "equipamiento": '<rect x="3" y="3.5" width="18" height="6" rx="1.5"/><rect x="3" y="14.5" width="18" height="6" rx="1.5"/><path d="M7 6.5h.1M7 17.5h.1M12 6.5h5M12 17.5h5"/>',
    "lock": '<rect x="4.5" y="10.5" width="15" height="10" rx="2"/><path d="M8 10.5V7.5a4 4 0 018 0v3"/>',
}


def _icon(name: str) -> str:
    return f'<svg class="ic" viewBox="0 0 24 24" aria-hidden="true" focusable="false">{_I[name]}</svg>'


def _e(x: Any) -> str:
    return html.escape("" if x is None else str(x))


def _tx(key: str, default: str) -> str:
    """Texto de la interfaz: el que el administrador haya puesto en `textos` o el original. Registra el original para poder restaurarlo."""
    st = getattr(_TX, "state", None)
    if st is None:
        return default
    st["defaults"][key] = default
    return st["over"].get(key) or default


def _dx(key: str) -> str:
    st = getattr(_TX, "state", None)
    return f' data-tx="{key}"' if st and st.get("edit") else ""


def _t(key: str, default: str, tag: str = "span", attrs: str = "") -> str:
    """Elemento con texto editable (el modo editor lo reconoce por data-tx)."""
    return f'<{tag}{attrs}{_dx(key)}>{_e(_tx(key, default))}</{tag}>'


def _json_for_html(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False).replace("</", "<\\/").replace("<!--", "<\\!--")


def _code_for_html(code: str) -> str:
    return code.replace("</script", "<\\/script").replace("<!--", "<\\!--")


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


def _tables(p: dict[str, Any], edit: bool = False) -> dict[str, dict[str, Any]]:
    sb = p.get("stagebox", {}).get("nombre", "Stagebox")
    entradas = p.get("entradas", [])
    order = sorted(range(len(entradas)), key=lambda i: entradas[i]["ch"])
    ent = [entradas[i] for i in order]
    cons = p.get("consola", {}).get("modelo", "Consola")
    delays = rules.compute_delays(p)
    spk = p.get("altavoces", [])
    sp_index = {s["id"]: i for i, s in enumerate(spk)}
    cables = [c for c in cabling.connections(p) if c["fisico"]]
    xy = lambda s, k: (f"{s['pos_m'][k]:g}" if s.get("pos_m") else "")
    tables = {
        "inputs": {"head": ["CH", "Fuente", "Mic / DI", "Tipo", "48 V", "Stagebox", "Entrada", "Notas"],
                   "rows": [[e["ch"], e.get("fuente", ""), e.get("microfono") or e.get("di") or "-", e.get("tipo", ""),
                             "+48" if e.get("phantom") else "", e.get("stagebox") or sb, e.get("stagebox_in", e["ch"]), e.get("notas", "")]
                            for e in ent]},
        "patch": {"head": ["CH", "Stagebox", "Entrada", "Fuente", "Consola"],
                  "rows": [[e["ch"], e.get("stagebox") or sb, e.get("stagebox_in", e["ch"]), e.get("fuente", ""), f"{cons} CH{e['ch']}"] for e in ent]},
        "speakers": {"head": ["ID", "Rol", "Modelo", "Cant.", "SPL max dB", "RMS W", "Alimentado desde", "Estado datos", "X m", "Y m"],
                     "rows": [[s["id"], s["rol"], s.get("modelo", ""), s.get("cantidad", 1), s.get("spl_max_db", ""), s.get("potencia_rms_w", ""),
                               s.get("alimentado_desde") or s.get("amplificador") or "-",
                               catalog.status(catalog.get("altavoces", s["ref"])) if s.get("ref") and catalog.get("altavoces", s["ref"]) else "",
                               xy(s, 0), xy(s, 1)]
                              for s in spk]},
        "delays": {"head": ["ID", "Rol", "Dist. m", "Delay ms", "Nota"],
                   "rows": [[d["id"], d["rol"], d["distancia_m"], d["delay_ms"], d["nota"]] for d in delays]},
        "cables": {"head": ["Vista", "Origen", "Destino", "Cable", "Conector A", "Conector B", "Long. m", "Uds", "Notas"],
                   "rows": [[c["vista"], c["origen"], c["destino"], c["cable_modelo"], cabling._conn_label(c["conector_a"]),
                             cabling._conn_label(c["conector_b"]), c["longitud_m"], c["uds"], c["notas"]]
                            for c in cables]},
        "bom": {"head": ["Categoria", "Descripcion", "Cantidad", "Unidad", "Notas"], "rows": cabling.bom_rows(p)},
        "catalog": {"head": ["Categoria", "Id", "Equipo", "Estado", "Fuente", "Fecha", "Campos verificados"], "rows": _catalog_rows(p)},
    }
    if edit:
        tables["inputs"]["src"] = [{"i": i, "eq": e.get("microfono") or e.get("di") or ""} for i, e in zip(order, ent)]
        tables["patch"]["src"] = [{"i": i} for i in order]
        keep = ("id", "ref", "rol", "modelo", "cantidad", "pos_m", "alimentado_desde", "distancia_a_principal_m", "cable_m", "notas", "sensibilidad_db",
                "potencia_rms_w", "spl_max_db")
        tables["speakers"]["src"] = [{"i": i, "ref": bool(s.get("ref")), "al": s.get("alimentado_desde") or "", "pos": s.get("pos_m") or [0, 0],
                                      "s": {k: s[k] for k in keep if s.get(k) is not None}} for i, s in enumerate(spk)]
        tables["delays"]["src"] = [{"i": sp_index.get(d["id"])} for d in delays]
        tables["cables"]["src"] = [{"edit": c.get("edit")} for c in cables]
    return tables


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
    return (f'<div class="cap"><b>{_e(label)}</b>: {used} de {cap} ({pct} %){_e(extra)}'
            f'<div class="bar" role="img" aria-label="{_e(label)}: {pct} %"><i class="{cls}" style="width:{pct}%"></i></div></div>')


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
    return f'<section class="panel">{_t("panel.capacidad", "Capacidad", "h3")}' + ("".join(parts) or "<p>Sin datos de capacidad.</p>") + "</section>"


def _viewer(vid: str, body: str, extra: str = "") -> str:
    tools = ('<div class="tools"><button class="b" type="button" data-z="out" aria-label="Alejar">&minus;</button><button class="b" type="button" data-z="in" aria-label="Acercar">+</button>'
             '<button class="b" type="button" data-z="fit">Ajustar</button><button class="b" type="button" data-z="1">100 %</button></div>')
    return (f'<div class="viewer" id="{vid}">{tools}{extra}<div class="inner">{body}</div>'
            '<div class="hint">rueda o pellizco: zoom &middot; arrastrar: mover</div></div>')


def _states(p: dict[str, Any]) -> dict[str, int]:
    st = {"verificado": 0, "a_verificar": 0, "orientativo": 0}
    for cat, iid in html_report._used_refs(p):
        item = catalog.get(cat, iid)
        if item:
            st[catalog.status(item)] += 1
    return st


TABLE_KEYS = {"t-inputs": "inputs", "t-patch": "patch", "t-spk": "speakers", "t-delays": "delays", "t-cables": "cables", "t-bom": "bom", "t-cat": "catalog"}
ADD_LABELS = {"canal": "Agregar canal", "altavoz": "Agregar altavoz"}


def _table_block(tid: str, title: str, name: str, edit: bool = False) -> str:
    key = TABLE_KEYS.get(tid, "")
    title = _tx(f"tabla.{key}", title)
    cfg = EDIT_TABLES.get(key, {})
    add = (f'<button class="b pri ed-only" type="button" data-add="{cfg["add"]}">{ADD_LABELS[cfg["add"]]}</button>' if edit and cfg.get("add") else "")
    if edit and key in DERIVED_NOTES:
        note = f'<p class="hint-ed ed-only">{_e(DERIVED_NOTES[key])}</p>'
    elif edit and key == "catalog":
        note = '<p class="hint-ed ed-only">Estos datos vienen del catalogo y no se editan aqui: cambia el modelo de cada equipo en su tabla.</p>'
    else:
        note = ""
    return (f'<section class="panel"><div class="tbar"><h3><span{_dx(f"tabla.{key}")}>{_e(title)}</span> <small id="{tid}-n" class="cnt2"></small></h3>'
            f'<input class="q" data-t="{tid}" type="search" placeholder="Buscar en {_e(title.lower())}" aria-label="Buscar en {_e(title.lower())}">'
            f'{add}<button class="b" type="button" data-csv="{tid}" data-name="{_e(name)}">Descargar CSV</button></div>{note}'
            f'<div id="{tid}" class="tscroll"></div></section>')


def _tabs_view(edit: bool = False) -> str:
    tabs = "".join(f'<button type="button" role="tab" data-tab="{t}" aria-selected="false">{_t(f"tabla.{TABLE_KEYS[t]}", n)}</button>' for t, n, _ in TABLE_TABS)
    panels = "".join(f'<div class="tabpanel" data-panel="{t}" hidden>{_table_block(t, n, f, edit)}</div>' for t, n, f in TABLE_TABS)
    return f'<div class="tabs" role="tablist" aria-label="Tablas del proyecto">{tabs}</div>{panels}'


def _stat(label: str, value: Any) -> str:
    return f"<div><dt>{_e(label)}</dt><dd>{_e(value)}</dd></div>"


def _system_panel(p: dict[str, Any]) -> str:
    r = p.get("recinto", {})
    iem = p.get("iem") or {}
    rows = []
    if r.get("ancho_m") and r.get("fondo_m"):
        rows.append(_stat("Local", f"{r['ancho_m']:g} x {r['fondo_m']:g} m"))
    ce = model.ceiling(r)
    if ce:
        rows.append(_stat("Altura del techo", f"{ce[0]:g} m" if ce[0] == ce[1] else f"{ce[0]:g} m al centro, {ce[1]:g} m en los extremos"))
    if r.get("audiencia"):
        rows.append(_stat("Audiencia", f"{r['audiencia']} personas"))
    rows.append(_stat("Canales de entrada", len(p.get("entradas", []))))
    rows.append(_stat("Altavoces", sum(s.get("cantidad", 1) for s in p.get("altavoces", []))))
    if iem.get("mezclas"):
        rows.append(_stat("Mezclas de retorno", iem["mezclas"]))
    if p.get("consola", {}).get("modelo"):
        rows.append(_stat("Consola", p["consola"]["modelo"]))
    if p.get("stagebox", {}).get("nombre"):
        rows.append(_stat("Stagebox", p["stagebox"]["nombre"]))
    if p.get("red_audio", {}).get("protocolo"):
        rows.append(_stat("Red de audio", p["red_audio"]["protocolo"]))
    return f'<section class="panel">{_t("panel.sistema", "El sistema", "h3")}<dl class="facts">' + "".join(rows) + "</dl></section>"


def _health_panel(counts: dict[str, int], states: dict[str, int]) -> str:
    ok, warn, err = counts[rules.OK], counts[rules.WARN], counts[rules.ERROR]
    total = max(1, ok + warn + err)
    if err:
        verdict = f"{err} {'error' if err == 1 else 'errores'} por corregir y {warn} {'aviso' if warn == 1 else 'avisos'}."
    elif warn:
        verdict = f"Sin errores. {warn} {'aviso' if warn == 1 else 'avisos'} por revisar."
    else:
        verdict = "Sin errores ni avisos."
    seg = "".join(f'<i class="{c}" style="flex:{n}" title="{n} {lbl}"></i>' for c, n, lbl in (("ok", ok, "correctas"), ("warn", warn, "avisos"), ("err", err, "errores")) if n)
    pending = states["a_verificar"] + states["orientativo"]
    st_total = max(1, states["verificado"] + pending)
    ver_pct = round(100 * states["verificado"] / st_total)
    return (f'<section class="panel">{_t("panel.estado", "Estado del diseño", "h3")}<p class="verdict">{_e(verdict)}</p>'
            f'<div class="bar split" role="img" aria-label="{ok} correctas, {warn} avisos, {err} errores">{seg}</div>'
            f'<ul class="legend"><li><span class="led ok"></span>{ok} comprobaciones correctas</li><li><span class="led warn"></span>{warn} avisos</li>'
            f'<li><span class="led err"></span>{err} errores</li></ul>'
            f'<div class="cap"><b>{_e(_tx("panel.datos_equipos", "Datos de los equipos"))}</b>: {states["verificado"]} verificados, {pending} sin verificar'
            f'<div class="bar" role="img" aria-label="{ver_pct} % verificado"><i style="width:{ver_pct}%"></i></div></div></section>')


def _tour_info(p: dict[str, Any], geo: dict[str, Any]) -> dict[str, dict[str, Any]]:
    role = {"main": "Principal", "sub": "Subgrave", "out_fill": "Relleno exterior", "side_fill": "Relleno lateral", "front_fill": "Relleno frontal",
            "delay": "Torre de retardo", "monitor": "Monitor de escenario", "linea_70v": "Línea de 70 V"}
    num = lambda v: f"{v:g}".replace(".", ",")
    info: dict[str, dict[str, Any]] = {}
    for s in p.get("altavoces", []):
        item = catalog.get("altavoces", s["ref"]) if s.get("ref") else None
        g = next((x for x in geo["altavoces"] if x["id"] == s["id"]), None)
        rows = [["Rol", role.get(s["rol"], s["rol"])]]
        if s.get("cantidad", 1) > 1:
            rows.append(["Cantidad", str(s["cantidad"])])
        if s.get("potencia_rms_w"):
            rows.append(["Potencia continua", f"{num(s['potencia_rms_w'])} W"])
        if s.get("spl_max_db"):
            rows.append(["Nivel máximo", f"{num(s['spl_max_db'])} dB SPL"])
        if s.get("peso_kg"):
            rows.append(["Peso", f"{num(s['peso_kg'])} kg"])
        if s.get("pos_m"):
            rows.append(["Posición", f"{num(s['pos_m'][0])} m desde la izquierda y {num(s['pos_m'][1])} m desde la pared del escenario"])
        rows.append(["Recibe la señal de", s.get("alimentado_desde") or ("el amplificador" if s.get("amplificador") else "la consola")])
        if g:
            rows.append(["Tamaño en la escena", "medidas del fabricante" if g["dim_real"] else "estimado"])
        info[s["id"]] = {"titulo": s["id"], "corto": s["id"], "subtitulo": s.get("modelo", ""), "filas": rows, "estado": catalog.status(item) if item else ""}
    cons = p.get("consola") or {}
    if geo.get("foh"):
        item = catalog.get("consolas", cons["ref"]) if cons.get("ref") else None
        rows = [["Canales de la consola", str(cons.get("entradas", "-"))], ["Canales en uso", str(len(p.get("entradas", [])))]]
        if p.get("recinto", {}).get("foh_a_pulpito_m"):
            rows.append(["Distancia al púlpito", f"{num(p['recinto']['foh_a_pulpito_m'])} m"])
        info["foh"] = {"titulo": "Consola FOH", "corto": "Consola FOH", "subtitulo": cons.get("modelo", ""), "filas": rows, "estado": catalog.status(item) if item else ""}
    extra = (p.get("consolas_extra") or [{}])[0]
    if geo.get("compact"):
        item = catalog.get("consolas", extra["ref"]) if extra.get("ref") else None
        rows = [["Función", "copia de la mezcla para la transmisión en vivo"]]
        if geo.get("foh"):
            d = ((geo["foh"][0] - geo["compact"][0]) ** 2 + (geo["foh"][1] - geo["compact"][1]) ** 2) ** 0.5
            rows.append(["Distancia a la X32 FOH", f"{num(round(d, 1))} m, por detrás y a la derecha"])
        rows.append(["Posición", f"{num(geo['compact'][0])} m desde la izquierda y {num(geo['compact'][1])} m desde la pared del escenario (junto a la entrada central)"])
        info["compact"] = {"titulo": "X32 Compact", "corto": "X32 Compact", "subtitulo": extra.get("modelo", ""), "filas": rows, "estado": catalog.status(item) if item else ""}
    sb = p.get("stagebox") or {}
    if geo.get("stagebox") or geo.get("escenario"):
        item = catalog.get("stageboxes", sb["ref"]) if sb.get("ref") else None
        rows = [["Principal", f"{sb.get('nombre', 'Stagebox')}: {sb.get('entradas', '-')} entradas, {sb.get('salidas', '-')} salidas"]]
        for b in p.get("stageboxes_extra", []):
            rows.append(["Adicional", f"{b.get('modelo') or b.get('nombre', '')}: {b.get('entradas', '-')} entradas"])
        net = p.get("red_audio") or {}
        if net.get("protocolo"):
            rows.append(["Red de audio", f"{net['protocolo']}" + (f", {num(net['longitud_m'])} m" if net.get("longitud_m") else "")])
        if geo.get("stagebox"):
            rows.append(["Ubicación", f"{num(geo['stagebox']['x'])} m desde la izquierda y {num(geo['stagebox']['z'])} m desde la pared del escenario, junto a los músicos"])
        info["stagebox"] = {"titulo": "Cajas de escenario", "corto": "Stagebox", "subtitulo": " + ".join(b["nombre"] for b in geo["stageboxes"]), "filas": rows,
                            "estado": catalog.status(item) if item else ""}
        ups = p.get("ups") or []
        if ups:
            info["ups"] = {"titulo": "UPS", "corto": "UPS", "subtitulo": f"{geo['ups']} equipos de alimentación ininterrumpida",
                           "filas": [[u.get("modelo", "UPS"), u.get("notas", "") or f"{u.get('cantidad', 1)} ud."] for u in ups], "estado": ""}
    if geo.get("escenario"):
        st = geo["escenario"]
        info["escenario"] = {"titulo": "Escenario", "corto": "Escenario", "subtitulo": "Solo lo ocupa el púlpito",
                             "filas": [["Medidas", f"{num(st['ancho'])} x {num(st['fondo'])} m"], ["Altura", f"{num(st['alto'])} m (estimada)"],
                                       ["Ubicación", "al centro del local, en la pared del escenario"]], "estado": ""}
    if geo.get("pulpito"):
        mics = [e for e in p.get("entradas", []) if e.get("grupo") == "Oradores"]
        tam = geo.get("pulpito_tam")
        info["pulpito"] = {"titulo": "Púlpito", "corto": "Púlpito", "subtitulo": f"{len(mics)} micrófonos" if mics else "", "estado": "",
                           "filas": ([["Medidas", f"{num(tam[0])} x {num(tam[1])} m (ancho x fondo)"]] if tam else []) + [[e.get("fuente", ""), e.get("microfono") or e.get("di") or "-"] for e in mics]}
    if geo.get("zona_musicos"):
        total = sum(g["canales"] for g in geo["grupos"])
        info["musicos"] = {"titulo": "Zona de músicos", "corto": "Músicos", "subtitulo": f"{total} canales de entrada", "estado": "",
                           "filas": [["Ubicación", "en el piso, a la izquierda del escenario (vista desde la consola) y fuera de él"]]
                           + [[g["nombre"], f"{g['canales']} {'canal' if g['canales'] == 1 else 'canales'}"] for g in geo["grupos"]]}
    if geo.get("audiencia"):
        info["audiencia"] = {"titulo": "Audiencia", "corto": "Audiencia", "subtitulo": f"{geo['audiencia']} personas", "estado": "",
                             "filas": [["Distancia mínima a los equipos", f"{num(geo['distancia_min_audiencia'])} m"]]
                             + ([["Altura del techo", f"{num(geo['sala']['alto'])} m en el centro, {num(geo['sala']['alto_extremos'])} m en los extremos"]] if not geo["sala"]["alto_estimado"] and geo["sala"]["alto"] != geo["sala"]["alto_extremos"] else [])}
    return info


VIEW_LABELS = {"aerea": "Vista aérea", "escenario": "Escenario", "musicos": "Músicos", "pulpito": "Púlpito", "cajas_escenario": "Cajas junto al escenario",
               "extremos": "Altavoces de los extremos", "foh": "Consola FOH", "foh_vista": "Escenario desde la consola", "red": "Red y stagebox", "energia": "Alimentación"}


def _tour_payload(p: dict[str, Any]) -> dict[str, Any]:
    story = video3d.build_story3d(p)
    data = {k: story[k] for k in ("geo", "shots", "scenes", "track", "duration", "chainStart", "linkStart")}
    data["script"] = [{"start": c["start"], "text": c["text"], "say": c["say"]} for c in story["script"]]
    data["views"] = [{"key": k, "label": v} for k, v in VIEW_LABELS.items() if k in story["shots"]]
    data["info"] = _tour_info(p, story["geo"])
    return data


def tour3d_assets(p: dict[str, Any]) -> tuple[dict[str, Any], str] | None:
    """Datos y codigo del visor 3D, o None si el proyecto no tiene medidas del local o falta Node/three en tools/video."""
    try:
        payload = _tour_payload(p)
        bundle = video3d.build_bundle(log=lambda m: None, entry="tour3d.js", name="tour3d.bundle.js")
        return payload, bundle.read_text(encoding="utf-8")
    except video3d.Video3DError:
        return None


def detect_media(folder: str | Path) -> list[dict[str, str]]:
    """Videos y archivos conocidos que ya existen junto al dashboard."""
    base = Path(folder)
    return [{"file": f, "title": t, "kind": k} for f, t, k in KNOWN_MEDIA if (base / f).is_file()]


def _media_view(media: list[dict[str, str]]) -> str:
    vids = [m for m in media if m.get("kind") == "video"]
    files = [m for m in media if m.get("kind") != "video"]
    out = ""
    for m in vids:
        out += (f'<figure class="vid"><video controls preload="metadata" playsinline src="{_e(m["file"])}"></video>'
                f'<figcaption>{_e(m["title"])} &middot; <a href="{_e(m["file"])}" download>descargar</a></figcaption></figure>')
    if files:
        out += '<section class="panel"><h3>Descargas</h3><ul class="dl">' + "".join(f'<li><a href="{_e(m["file"])}" download>{_e(m["title"])}</a></li>' for m in files) + "</ul></section>"
    return out


def _doc_view(p: dict[str, Any]) -> str:
    sections = html_report.report_sections(p, idp="doc-", uid="rp")
    short = dict(html_report.SECTIONS)
    textos = p.get("textos") or {}
    for i, _, _ in sections:
        _tx("informe." + i[4:], html_report.FULL_TITLES.get(i[4:], ""))
    toc = "".join(f'<button type="button" class="tocb" data-doc="{_e(i)}">{_e(textos.get("informe." + i[4:]) or short.get(i[4:], t))}</button>' for i, t, _ in sections)
    body = "".join(f'<h2 id="{_e(i)}"{_dx("informe." + i[4:])}>{_e(t)}</h2>{b}' for i, t, b in sections)
    return (f'<div class="docwrap"><nav class="toc" aria-label="Contenido del informe"><p>En este informe</p>{toc}</nav>'
            f'<article class="doc">{html_report.report_head(p)}{body}</article></div>')


def _get(p: dict[str, Any], path: list[Any]) -> Any:
    cur: Any = p
    for k in path:
        cur = cur.get(k) if isinstance(cur, dict) else None
    return cur


def _attr(path: list[Any]) -> str:
    return html.escape(json.dumps(path, separators=(",", ":")), quote=True)


def _field(label: str, path: list[Any], kind: str, extra: Any, p: dict[str, Any]) -> str:
    val = _get(p, path)
    shown = "" if val is None else val
    head = f'<label class="fld"><span>{_e(label)}</span>'
    if kind == "select":
        if isinstance(extra, str) and extra.startswith("cat:"):
            choices = [("", "(ninguno)")] + sorted(((i, catalog.label(it) or i) for i, it in catalog.load(extra[4:]).items()), key=lambda c: c[1].lower())
        elif extra == "protocolos":
            choices = [(o, o) for o in editcfg.PROTOCOLOS]
            match = next((o for o in editcfg.PROTOCOLOS if o.lower() == str(shown).lower()), None)
            shown = match or shown
        else:
            choices = [(o, o) for o in extra]
        if shown not in [c[0] for c in choices]:
            choices.append((shown, str(shown)))
        opts = "".join(f'<option value="{_e(v)}"{" selected" if v == shown else ""}>{_e(lab)}</option>' for v, lab in choices)
        return f'{head}<select data-path="{_attr(path)}" data-t="text">{opts}</select></label>'
    if kind == "bool":
        return f'<label class="fld chk"><input type="checkbox" data-path="{_attr(path)}" data-t="bool"{" checked" if val else ""}><span>{_e(label)}</span></label>'
    if kind == "textarea":
        return f'{head}<textarea rows="4" data-path="{_attr(path)}" data-t="text">{_e(shown)}</textarea></label>'
    if kind == "point":
        x, y = (val if isinstance(val, list) and len(val) == 2 else ["", ""])
        return (f'{head}<span class="pair"><input inputmode="decimal" aria-label="{_e(label)}: x" data-pt="{_attr(path)}" data-i="0" data-t="num" value="{_e(x)}">'
                f'<input inputmode="decimal" aria-label="{_e(label)}: y" data-pt="{_attr(path)}" data-i="1" data-t="num" value="{_e(y)}"></span></label>')
    mode = "decimal" if kind in ("num", "int") else "text"
    return f'{head}<input inputmode="{mode}" data-path="{_attr(path)}" data-t="{kind}" value="{_e(shown)}"></label>'


def _project_view(p: dict[str, Any]) -> str:
    out = ['<p class="note">Aqui se editan los datos generales. Al guardar se actualizan la planta, el 3D, los diagramas, el informe y las tablas.</p>']
    for title, hint, fields in PROJECT_FIELDS:
        if title in OPTIONAL_PANELS and _get(p, fields[0][1][:1]) is None:
            continue
        out.append(f'<section class="panel" id="pj-{_e(title.lower().split()[0])}"><h3>{_e(title)}</h3><p class="hint-ed">{_e(hint)}</p>'
                   f'<div class="fgrid">{"".join(_field(l, path, k, e, p) for l, path, k, e in fields)}</div></section>')
    return "".join(out)


COLL_COLS: dict[str, list[tuple[str, str]]] = {
    "amplificadores": [("Id", "id"), ("Modelo", "modelo"), ("Cant.", "cantidad"), ("Notas", "notas")],
    "consolas_extra": [("Nombre", "modelo"), ("Cant.", "cantidad"), ("Notas", "notas")],
    "stageboxes_extra": [("Nombre", "modelo"), ("Cant.", "cantidad"), ("Notas", "notas")],
    "ups": [("Nombre", "modelo"), ("Cant.", "cantidad"), ("Notas", "notas")],
    "accesorios": [("Accesorio", "modelo"), ("Cant.", "cantidad"), ("Notas", "notas")],
    "enlaces": [("Origen", "origen"), ("Destino", "destino"), ("Cable", "cable"), ("Long. m", "longitud_m"), ("Vista", "vista"), ("Notas", "notas")],
}
GROUP_SLUG = {"Revisión": "revision", "Planos": "planos", "Conexionado": "conexionado", "Datos": "datos", "Documentos": "documentos"}


def _pending_view(p: dict[str, Any], edit: bool) -> str:
    items = p.get("pendientes", [])
    ro = f'<section class="panel{" ro-only" if edit else ""}"><ul class="pend">' + "".join(f"<li>{_e(x)}</li>" for x in items) + "</ul></section>"
    if not edit:
        return ro
    rows = "".join(f'<li class="pitem"><textarea rows="2" aria-label="Pendiente {i + 1}" data-path="{_attr(["pendientes", i])}" data-t="text">{_e(x)}</textarea>'
                   f'<button class="b" type="button" data-del="{_attr(["pendientes", i])}" data-what="este pendiente">Resuelto</button></li>' for i, x in enumerate(items))
    return ro + ('<section class="panel ed-only"><p class="hint-ed">Cuando confirmes un dato, edita el texto o pulsa Resuelto para quitarlo de la lista.</p>'
                 f'<ul class="plist">{rows}</ul>'
                 '<div class="padd"><textarea rows="2" id="newpend" aria-label="Nuevo pendiente" placeholder="Nuevo dato por confirmar"></textarea>'
                 '<button class="b pri" type="button" data-add="pendiente">Agregar pendiente</button></div></section>')


def _coll_cell(sect: str, key: str, item: dict[str, Any]) -> str:
    val = item.get(key)
    if key == "vista":
        return _e(editcfg.VISTAS.get(val or "senal", val))
    if key == "modelo" and not val:
        val = item.get("ref", "")
    return _e("" if val is None else val)


def _equip_view(p: dict[str, Any]) -> str:
    out = ['<p class="note">Agrega, cambia o quita equipos y conexiones. Cada cambio actualiza las tablas, los diagramas, el BOM, el informe y el 3D.</p>']
    for sect, cfg in editcfg.COLECCIONES.items():
        rows = p.get(sect, [])
        cols = COLL_COLS[sect]
        head = "".join(f"<th>{_e(h)}</th>" for h, _ in cols) + '<th class="noclick">Acciones</th>'
        body = "".join("<tr>" + "".join(f"<td>{_coll_cell(sect, k, item)}</td>" for _, k in cols)
                       + f'<td class="rowact"><button class="b sm" type="button" data-editc="{sect}" data-i="{i}">Editar</button> '
                         f'<button class="b sm" type="button" data-rmc="{sect}" data-i="{i}">Quitar</button></td></tr>' for i, item in enumerate(rows))
        if not rows:
            body = f'<tr><td colspan="{len(cols) + 1}" class="empty">Todavia no hay {_e(cfg["titulo"].lower())} en el proyecto.</td></tr>'
        out.append(f'<section class="panel" id="eq-{sect}"><div class="tbar"><h3>{_t(f"coleccion.{sect}", cfg["titulo"])} <small class="cnt2">{len(rows)}</small></h3>'
                   f'<button class="b pri" type="button" data-addc="{sect}">Agregar {_e(cfg["uno"])}</button></div>'
                   f'<div class="tscroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div></section>')
    return "".join(out)


def _coll_data(p: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    out = {}
    for sect, cfg in editcfg.COLECCIONES.items():
        names = {c["f"] for c in cfg["campos"]}
        out[sect] = [{k: v for k, v in item.items() if k in names} for item in p.get(sect, [])]
    return out


def _conn_info(c: dict[str, Any]) -> dict[str, Any]:
    ov = c.get("ov") or {}
    return {"k": c["key"], "c": c["cable"], "m": c["cable_modelo"], "l": c["longitud_m"], "u": c["uds"], "n": ov.get("notas", ""), "o": bool(ov.get("omitir")),
            "e": c.get("edit"), "t": f"{c['origen']} → {c['destino']}"}


def _diag_data(p: dict[str, Any]) -> dict[str, list[list[dict[str, Any]]]]:
    """Por cada diagrama de conexionado y flecha (mismo indice que data-i del SVG): las conexiones que agrupa."""
    return {view: [[_conn_info(c) for c in links] for _, links in cabling.grouped_connections(p, view)] for view in ("senal", "red", "potencia")}


def _node_targets(p: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Etiqueta de cada bloque de los diagramas -> el dato que la origina, para que un clic abra su edicion."""
    t: dict[str, dict[str, Any]] = {}
    for i, s in enumerate(p.get("altavoces", [])):
        tgt = {"k": "altavoz", "i": i}
        t[f"{s['id']} ({s.get('modelo', s['rol'])})"] = tgt
        t[f'{s["id"]}: {s.get("modelo", s["rol"])} x{s.get("cantidad", 1)}'] = tgt
    for i, a in enumerate(p.get("amplificadores", [])):
        tgt = {"k": "lista", "s": "amplificadores", "i": i}
        t[a["id"]] = tgt
        t[a.get("modelo", a["id"])] = tgt
    for sect, key in (("consolas_extra", "modelo"), ("stageboxes_extra", "modelo"), ("ups", "modelo")):
        for i, x in enumerate(p.get(sect, [])):
            if x.get(key) or x.get("ref"):
                t[x.get(key) or x["ref"]] = {"k": "lista", "s": sect, "i": i}
    cons = p.get("consola", {}).get("modelo", "Consola FOH")
    t[cons] = {"k": "campo", "path": ["consola", "modelo"], "l": "Nombre de la consola", "v": p.get("consola", {}).get("modelo", "")}
    sb = p.get("stagebox", {}).get("nombre") or p.get("stagebox", {}).get("modelo")
    if sb:
        t[sb] = {"k": "campo", "path": ["stagebox", "nombre"], "l": "Nombre del stagebox", "v": p.get("stagebox", {}).get("nombre", "")}
    iem = p.get("iem") or {}
    if iem.get("amplificador"):
        t[iem["amplificador"]] = {"k": "campo", "path": ["iem", "amplificador"], "l": "Nombre del amplificador de retornos", "v": iem["amplificador"]}
    for i, e in enumerate(p.get("entradas", [])):
        t[f"CH{e['ch']} {e.get('fuente', '')}".strip()] = {"k": "campo", "path": ["entradas", i, "fuente"], "l": f"Nombre de la fuente del canal {e['ch']}", "v": e.get("fuente", "")}
    return t


def dashboard_html(p: dict[str, Any], tour3d: bool = False, media: list[dict[str, str]] | None = None, edit: dict[str, Any] | bool | None = None) -> str:
    """Dashboard autocontenido. `edit`: None/False = solo lectura; dict (de `editcfg.config`) = con herramientas de edicion,
    en modo `local` (editor de este equipo) o `github` (web publicada: solo el propietario del repositorio puede activarlas)."""
    _TX.state = {"over": dict(p.get("textos") or {}), "defaults": {}, "edit": bool(edit)}
    try:
        return _dashboard_html(p, tour3d, media or [], edit or None)
    finally:
        _TX.state = None


def _dashboard_html(p: dict[str, Any], tour3d: bool, media: list[dict[str, str]], edit: dict[str, Any] | None) -> str:
    meta = p["meta"]
    findings = rules.analyze(p)
    counts = {lvl: sum(1 for f in findings if f.level == lvl) for lvl in (rules.OK, rules.WARN, rules.ERROR)}
    order = {rules.ERROR: 0, rules.WARN: 1, rules.OK: 2}
    findings = sorted(findings, key=lambda f: order[f.level])
    states = _states(p)
    top = [f for f in findings if f.level != rules.OK][:6]
    top_html = (f'<section class="panel">{_t("panel.importante", "Lo más importante", "h3")}' + ("<ul class='pend'>" + "".join(f"<li><span class='badge b-{f.level}'>{f.level}</span> {_e(f.area)}: {_e(f.message)}</li>" for f in top) + "</ul>"
                '<p class="more"><button class="b" type="button" data-go="hallazgos">Ver todos los hallazgos</button></p>' if top else "<p>Sin avisos.</p>") + "</section>")
    titles = {k: _tx(f"vista.{k}", v) for k, v in TITLES.items()}

    tour = None
    if tour3d:
        tour = tour3d_assets(p)

    views: dict[str, str] = {}
    plan = diagrams.floor_plan_svg(p, uid="pl")
    views["planta"] = _viewer("v-planta", plan, '<div class="info" id="plan-info" hidden></div>') if plan else \
        f'<p class="note">{_e(_tx("nota.planta", "Define recinto.ancho_m y recinto.fondo_m para ver la planta."))}</p>'
    detail = diagrams.stage_detail_svg(p, uid="dt")
    if detail:
        views["detalle"] = _viewer("v-detalle", detail)
    views["bloques"] = _viewer("v-bloques", diagrams.flow_svg(reports.block_diagram_mermaid(p), uid="bl"))
    views["senal"] = _viewer("v-senal", diagrams.flow_svg(cabling.signal_mermaid(p), uid="sn"))
    views["red"] = _viewer("v-red", diagrams.flow_svg(cabling.network_mermaid(p), "#0369a1", uid="rd"))
    if any(c["vista"] == "potencia" for c in cabling.connections(p)):
        views["potencia"] = _viewer("v-potencia", diagrams.flow_svg(cabling.power_mermaid(p), "#b45309", uid="pw"))
    views["escenario"] = _viewer("v-escenario", reports.stage_plot_svg(p))

    pend = p.get("pendientes", [])
    quick = '<p class="quick">' + "".join(f'<button class="b{" pri" if k == "recorrido" else ""}" type="button" data-go="{k}">{_icon(k)}{_t(f"quick.{k}", lbl)}</button>'
                                         for k, lbl in (("recorrido", "Abrir el recorrido 3D"), ("informe", "Leer el informe completo"), ("planta", "Ver la planta"))
                                         if k != "recorrido" or tour) + "</p>"
    notes = (f'<section class="panel">{_t("panel.descripcion", "Descripción", "h3")}<p class="prose">{_e(p["recinto"].get("notas", ""))}</p></section>' if p.get("recinto", {}).get("notas") else "")
    sections = {
        "resumen": quick + '<div class="sum"><div>' + _health_panel(counts, states) + _capacity_panel(p) + "</div><div>" + top_html + _system_panel(p) + "</div></div>" + notes,
        "hallazgos": '<div class="chips fbar">' + "".join(
            f'<button type="button" class="chip{" on" if l == "TODOS" else ""}" data-l="{l}" aria-pressed="{"true" if l == "TODOS" else "false"}">{l.capitalize() if l == "TODOS" else l}</button>' for l in ("TODOS", "ERROR", "AVISO", "OK"))
            + '<small id="find-n" class="cnt2"></small>'
            + '<input class="q" data-t="t-find" type="search" placeholder="Buscar en hallazgos" aria-label="Buscar en hallazgos"></div><section class="panel"><div id="t-find" class="tscroll"></div></section>',
        "tablas": _tabs_view(bool(edit)),
        "equipos": '<p class="note">Solo <b>verificado</b> indica cifras contrastadas con la pagina oficial del fabricante (fuente y fecha). '
                   '<b>a_verificar</b> y <b>orientativo</b> son cifras de referencia: confirmar con la hoja de datos.</p>' + _table_block("t-cat", "Equipos del proyecto", "equipos", bool(edit)),
        "pendientes": _pending_view(p, bool(edit)),
        "informe": ('<p class="note ed-only">El informe se genera con los datos del proyecto: edita en Datos del proyecto o en las tablas y se actualiza solo. '
                    'Los titulos de cada apartado se cambian con un clic.</p>' if edit else "") + _doc_view(p),
    }
    if edit:
        sections["proyecto"] = _project_view(p)
        sections["equipamiento"] = _equip_view(p)
    if tour:
        payload, code = tour
        sections["recorrido"] = (
            '<div id="tour3d" aria-label="Recorrido 3D del sistema de sonido"></div>'
            f'<p class="note">{_e(_tx("nota.recorrido", "Recorrido 3D con formas simples: las posiciones y los tamaños son estimados salvo los que indica el fabricante. Confirmar en sitio."))}</p>'
            f'<script type="application/json" id="data3d">{_json_for_html(payload)}</script><script type="text/plain" id="code3d">{_code_for_html(code)}</script>')
    if media:
        sections["archivos"] = _media_view(media)
    sections.update(views)

    present = [k for _, keys in GROUPS for k in keys if k in sections and (k != "pendientes" or pend or edit)]
    badges = {"hallazgos": counts[rules.WARN] + counts[rules.ERROR], "pendientes": len(pend)}
    edit_only = [k for k in EDIT_ONLY_VIEWS if k in present] + (["pendientes"] if edit and not pend else [])
    nav_html = ""
    for title, keys in GROUPS:
        items = [k for k in keys if k in present]
        if not items:
            continue
        nav_html += '<div class="grp">' + (f'<p class="grp-t">{_t(f"grupo.{GROUP_SLUG[title]}", title)}</p>' if title else "")
        for k in items:
            nav_html += (f'<button class="nav{" ed-only" if k in edit_only else ""}" type="button" data-v="{k}">{_icon(k)}<span{_dx(f"vista.{k}")}>{_e(titles[k])}</span>'
                         + (f'<span class="cnt">{badges[k]}</span>' if badges.get(k) else "") + "</button>")
        nav_html += "</div>"
    body = "".join(f'<section class="view" id="s-{k}">{sections[k]}</section>' for k in present)
    build = hashlib.sha1(json.dumps(p, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()[:12]
    data = {"titles": {k: titles[k] for k in present}, "findings": [{"level": f.level, "area": f.area, "message": f.message} for f in findings],
            "tables": _tables(p, bool(edit)), "speakers": _speaker_info(p), "has3d": bool(tour), "build": build}
    if edit:
        data["edit"] = {**edit, "tablas": EDIT_TABLES, "altIds": [s["id"] for s in p.get("altavoces", [])], "textos": dict(_TX.state["defaults"]),
                        "col": _coll_data(p)}
        r = p.get("recinto", {})
        geo = {"pulpito": r.get("pulpito_m"), "foh": r.get("foh_m"), "compact": r.get("compact_m"), "stagebox": model.stagebox_pos(r), "escenario": r.get("escenario"), "zona_musicos": r.get("zona_musicos")}
        data["edit"]["geo"] = {k: v for k, v in geo.items() if v}
        data["edOnly"] = edit_only
        data["diag"] = _diag_data(p)
        data["nodes"] = _node_targets(p)
    css = (ASSETS / "dashboard.css").read_text(encoding="utf-8")
    js = (ASSETS / "dashboard.js").read_text(encoding="utf-8")
    frag = "".join((ASSETS / f).read_text(encoding="utf-8") for f in EDIT_FRAGMENTS) if edit else ""
    js = js.replace("/*EDIT_MODULES*/", frag).replace("</script", "<\\/script")
    local = bool(edit and edit.get("modo") == "local")
    tools = ""
    if edit:
        tools = (f'<button class="b" type="button" id="edt" aria-pressed="false"{"" if local else " hidden"}>{_icon("edit")}<span class="lbl">Editar</span></button>'
                 + (f'<button class="b ed-only" type="button" id="undo">{_icon("undo")}<span class="lbl">Deshacer</span></button>' if local else "")
                 + (f'<button class="b pri ed-only" type="button" id="pub">{_icon("publish")}<span class="lbl">Publicar</span></button>' if local else
                    f'<button class="b ed-only" type="button" id="logout" title="Cerrar la sesion de administrador">{_icon("lock")}<span class="lbl">Salir</span></button>'))
    foot = ("Editor local: " + _e(edit["archivo"])) if local else _t("pie", "Generado automáticamente")
    return (f'<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<meta name="color-scheme" content="light dark"><meta name="build" content="{build}"><title>{_e(meta["nombre"])} - Dashboard</title><style>{css}</style></head><body>'
            f'<aside id="side" aria-label="Secciones"><div class="brand"><b>{_e(meta["nombre"])}</b><span>{_e(meta["tipo"])} &middot; v{_e(meta.get("version", "1.0"))}</span></div>'
            f'<nav>{nav_html}</nav><div class="foot">{foot}</div></aside><div id="scrim"></div>'
            f'<main><header class="top"><button class="ib" type="button" id="menu" aria-label="Abrir el menú">{_icon("menu")}</button>'
            f'<h1 id="title"></h1>'
            f'<div class="gsbox"><label class="sr" for="gs">Buscar en el proyecto</label>{_icon("search")}'
            f'<input id="gs" type="search" placeholder="Buscar en el proyecto" autocomplete="off" role="combobox" aria-expanded="false" aria-controls="gs-res"><kbd>Ctrl K</kbd>'
            f'<div id="gs-res" role="listbox" hidden></div></div>'
            + tools +
            f'<button class="b" type="button" id="dark" aria-pressed="false">{_icon("tema")}<span class="lbl">Modo oscuro</span></button>'
            f'<button class="b" type="button" id="print" aria-label="Imprimir" title="Imprimir">{_icon("print")}<span class="lbl">Imprimir</span></button></header>'
            f'<div class="views">{body}</div></main>'
            + ('<div id="edbar" role="region" aria-label="Cambios sin guardar" hidden></div><dialog id="dlg"></dialog><div id="toast" role="status" aria-live="polite"></div>' if edit else "") +
            f'<script type="application/json" id="data">{_json_for_html(data)}</script><script>{js}</script></body></html>')
