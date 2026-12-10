"""Guion del recorrido 3D: que se dice, en que plano de camara, y como se reparte el tiempo segun la voz."""

from __future__ import annotations

from typing import Any

from . import diagrams, narration, rules
from .video import _acc, _base, _cut

# Cada escena tiene una duracion base (la que tendria sin voz) y una lista de pasos: (instante, plano, subtitulo, texto hablado).
BASE = {"portada": 4.0, "sala": 10.0, "escenario": 11.0, "cajas": 14.0, "foh": 11.0, "retornos": 10.0, "energia": 9.0, "cierre": 9.0}


def _fmt(n: float) -> str:
    return f"{n:g}".replace(".", ",")


def _speaker_line(s: dict[str, Any], cant: int = 1) -> str:
    bits = []
    if s.get("rms"):
        bits.append(f"{_fmt(s['rms'])} W continuos")
    if s.get("spl"):
        bits.append(f"hasta {_fmt(s['spl'])} dB")
    return ", ".join(bits)


def build_script(g: dict[str, Any], p: dict[str, Any]) -> list[dict[str, Any]]:
    """Lista de escenas: {id, title, bdur, steps:[{t, shot, text, say}]}. Los datos salen del proyecto y del catalogo."""
    sp = g["altavoces"]
    W, D = g["sala"]["ancho"], g["sala"]["fondo"]
    mains = [s for s in sp if s["rol"] == "main"]
    ext = sorted([s for s in sp if s["rol"] == "out_fill"], key=lambda s: -abs(s["x"] - W / 2))
    far = [s for s in ext if abs(s["x"] - W / 2) >= W * 0.4]
    ext = far or ext[:1]
    subs = [s for s in sp if s["rol"] == "sub"]
    cons = _base(p.get("consola", {}).get("modelo", "consola"))
    box = p.get("stagebox", {}).get("nombre") or "stagebox"
    extra_boxes = [b.get("modelo", "") for b in p.get("stageboxes_extra", [])]
    extra_cons = [c.get("modelo", "") for c in p.get("consolas_extra", [])]
    proto = p.get("red_audio", {}).get("protocolo")
    iem = p.get("iem") or {}
    groups = g["grupos"]
    music_ch = sum(x["canales"] for x in groups)
    aud = g.get("audiencia")
    sala = g["sala"]
    roof = "" if sala["alto_estimado"] or sala["alto"] == sala["alto_extremos"] else f", con un techo que sube de {_fmt(sala['alto_extremos'])} m en los bordes a {_fmt(sala['alto'])} m en el centro"
    roof_say = roof.replace(" m ", " metros ").replace(" m", " metros")
    pul, foh, cmp_ = g["pulpito"], g["foh"], g.get("compact")
    foh_dist = ((foh[0] - pul[0]) ** 2 + (foh[1] - pul[1]) ** 2) ** 0.5 if foh and pul else None
    cmp_dist = ((foh[0] - cmp_[0]) ** 2 + (foh[1] - cmp_[1]) ** 2) ** 0.5 if foh and cmp_ else None
    S: list[dict[str, Any]] = []

    S.append({"id": "portada", "title": "", "bdur": BASE["portada"], "steps": []})

    steps = [{"t": 0.4, "shot": "aerea", "text": f"El local mide unos {_fmt(W)} x {_fmt(D)} m (aproximado){roof}" + (f" y recibe a {aud} personas." if aud else "."),
              "say": f"El local mide unos {_fmt(W)} por {_fmt(D)} metros, aproximado{roof_say}" + (f", y recibe a {aud} personas." if aud else ".")}]
    if g["escenario"]:
        e = g["escenario"]
        steps.append({"t": 4.2, "shot": "escenario",
                      "text": f"El escenario, de {_fmt(e['ancho'])} x {_fmt(e['fondo'])} m, está al centro y solo lo ocupa el púlpito. La audiencia queda a 2 o 3 metros de los equipos.",
                      "say": f"El escenario, de {_fmt(e['ancho'])} por {_fmt(e['fondo'])} metros, está al centro y solo lo ocupa el púlpito. La audiencia queda a dos o tres metros de los equipos."})
    S.append({"id": "sala", "title": "La sala", "bdur": BASE["sala"], "steps": steps})

    steps = []
    if groups:
        names = ", ".join(x["nombre"].lower() for x in groups[:5])
        steps.append({"t": 0.4, "shot": "musicos", "text": f"Los músicos están en el piso, a la izquierda del escenario y separados de él: {len(groups)} grupos y {music_ch} canales ({names}...).",
                      "say": f"Los músicos están en el piso, a la izquierda del escenario y separados de él: {len(groups)} grupos y {music_ch} canales."})
    orad = [e for e in p.get("entradas", []) if str(e.get("grupo", "")).lower().startswith("orador")]
    ps = f" ({_fmt(g['pulpito_tam'][0])} x {_fmt(g['pulpito_tam'][1])} m)" if g.get("pulpito_tam") else ""
    ps_say = f", de {_fmt(g['pulpito_tam'][0])} por {_fmt(g['pulpito_tam'][1])} metros," if g.get("pulpito_tam") else ""
    if g["pulpito"] and orad:
        steps.append({"t": 5.0, "shot": "pulpito", "text": f"En el escenario, el púlpito{ps} tiene {len(orad)} micrófonos inalámbricos: uno para quien coordina y otro de diadema para quien predica.",
                      "say": f"En el escenario, el púlpito{ps_say} tiene {len(orad)} micrófonos inalámbricos: uno para quien coordina y otro de diadema para quien predica."})
    S.append({"id": "escenario", "title": "Escenario, púlpito y músicos", "bdur": BASE["escenario"], "steps": steps})

    steps = []
    near = [s for s in sp if g["escenario"] and abs(s["x"] - (g["escenario"]["x"] + g["escenario"]["ancho"] / 2)) <= diagrams.near_stage_m({"ancho_m": W})]
    if mains:
        m = next((s for s in mains if "615" in s["modelo"]), mains[0])
        steps.append({"t": 0.4, "shot": "cajas_escenario",
                      "text": f"Junto al escenario hay {len(near)} cajas. Las principales son JBL EON615: {_speaker_line(m)}.",
                      "say": f"Junto al escenario hay {len(near)} cajas. Las principales son J B L EON615: {_speaker_line(m)}."})
        pegs = [s for s in sp if s["id"].startswith("PEG")]
        if pegs:
            q = pegs[0]
            steps.append({"t": 4.6, "shot": "cajas_escenario", "text": f"Pegadas a ellas van JBL EON612: {_speaker_line(q)}.", "say": f"Pegadas a ellas van J B L EON612: {_speaker_line(q)}."})
    if subs:
        st = subs[0]
        steps.append({"t": 8.0, "shot": "cajas_escenario",
                      "text": f"{len(subs)} subgraves Wharfedale Impact X18B, de {_fmt(st['rms'])} W, a cada lado del púlpito, por un amplificador Crest.",
                      "say": f"{len(subs)} altavoces de graves Wharfedale, de {_fmt(st['rms'])} vatios, a cada lado del púlpito, alimentados por un amplificador Crest."})
    chain = any(s.get("cadena") for s in sp)
    if chain:
        steps.append({"t": 11.4, "shot": "cadena", "text": "Cada caja pasa la señal a la siguiente por su salida de paso (THRU), de dentro hacia afuera.",
                      "say": "Cada caja pasa la señal a la siguiente por su salida de paso, de dentro hacia afuera."})
    if ext:
        e = ext[0]
        d = [x for x in rules.compute_delays(p) if x["id"] == e["id"]]
        dl = f" Necesitan unos {d[0]['delay_ms']:.0f} ms de retardo." if d else ""
        dist = abs(e["x"] - W / 2)
        steps.append({"t": 15.0, "shot": "extremos",
                      "text": f"En los extremos, a {_fmt(round(dist))} m del centro, van JBL EON510 de {_fmt(e['rms'])} W." + dl,
                      "say": f"En los extremos, a {_fmt(round(dist))} metros del centro, van J B L EON510 de {_fmt(e['rms'])} vatios." + (f" Necesitan unos {d[0]['delay_ms']:.0f} milisegundos de retardo." if d else "")})
    S.append({"id": "cajas", "title": "Altavoces", "bdur": BASE["cajas"] + 6, "steps": steps})

    steps = []
    if g["foh"]:
        steps.append({"t": 0.4, "shot": "foh", "text": (f"La consola de sonido {cons} está en el centro, a {_fmt(round(foh_dist))} m del púlpito, hacia el fondo." if foh_dist else f"La consola de sonido {cons} está en el centro, hacia el fondo."),
                      "say": (f"La consola de sonido {cons} está en el centro, a {_fmt(round(foh_dist))} metros del púlpito, hacia el fondo." if foh_dist else f"La consola de sonido {cons} está en el centro, hacia el fondo.")})
        if extra_cons:
            steps.append({"t": 4.6, "shot": "foh", "text": (f"A {_fmt(round(cmp_dist))} m de ella, en diagonal por detrás y a la derecha, junto a la entrada central, {_acc(extra_cons[0])} recibe una copia para la transmisión en vivo." if cmp_dist else f"Junto a ella, {_acc(extra_cons[0])} recibe una copia para la transmisión en vivo."),
                          "say": (f"A {_fmt(round(cmp_dist))} metros de ella, en diagonal por detrás y a la derecha, junto a la entrada central, la {_base(extra_cons[0])} recibe una copia para la transmisión en vivo." if cmp_dist else f"Junto a ella, la {_base(extra_cons[0])} recibe una copia para la transmisión en vivo.")})
        steps.append({"t": 8.4, "shot": "foh_vista", "text": "Desde aquí se ve el escenario de frente, como lo oye el público.", "say": "Desde aquí se ve el escenario de frente, como lo oye el público."})
    S.append({"id": "foh", "title": "Consola y transmisión", "bdur": BASE["foh"], "steps": steps})

    steps = []
    if proto:
        steps.append({"t": 0.4, "shot": "red", "text": f"La señal viaja por {proto}: la {box} y la {_acc(_base(extra_boxes[0])) if extra_boxes else 'segunda caja'} (batería) llegan a la consola.",
                      "say": f"La señal viaja por {proto}: la {box} y la {_base(extra_boxes[0]) if extra_boxes else 'segunda caja'}, de la batería, llegan a la consola."})
    if iem.get("tipo") == "cableado" and iem.get("mezclas"):
        indiv = int(iem.get("amplificadores_individuales", 0))
        steps.append({"t": 5.2, "shot": "escenario", "text": f"Los retornos son {iem['mezclas']} mezclas por cable: {int(iem['mezclas']) - indiv} por {_acc(iem.get('amplificador', ''))} y {indiv} individuales.",
                      "say": f"Los retornos son {iem['mezclas']} mezclas por cable: {int(iem['mezclas']) - indiv} por un amplificador de auriculares y {indiv} individuales."})
    S.append({"id": "retornos", "title": "Red y retornos", "bdur": BASE["retornos"], "steps": steps})

    steps = []
    if g["ups"]:
        steps.append({"t": 0.4, "shot": "energia", "text": f"{g['ups']} UPS protegen la consola y la caja de escenario. Las cajas activas necesitan alimentación en todo el local.",
                      "say": f"{g['ups']} sistemas de alimentación ininterrumpida protegen la consola y la caja de escenario. Las cajas activas necesitan alimentación en todo el local."})
    S.append({"id": "energia", "title": "Alimentación", "bdur": BASE["energia"], "steps": steps})

    u = rules.stagebox_output_usage(p)
    steps = []
    if u:
        steps.append({"t": 0.4, "shot": "capacidad", "text": f"Quedan {u['cap'] - u['used']} salidas libres en {_acc(u['name'])}. Faltan medidas reales y varios modelos por confirmar.",
                      "say": f"Quedan {u['cap'] - u['used']} salidas libres en la {u['name']}. Faltan medidas reales y varios modelos por confirmar."})
    steps.append({"t": 5.0, "shot": "final", "text": "Las posiciones y los tamaños son estimados: se confirman en el sitio.", "say": "Las posiciones y los tamaños son estimados: se confirman en el sitio."})
    S.append({"id": "cierre", "title": "Resumen", "bdur": BASE["cierre"], "steps": steps})
    return [s for s in S]


def retime(script: list[dict[str, Any]], durations: dict[str, list[float]] | None) -> dict[str, dict[str, Any]]:
    """Reparte la voz en cada escena. Devuelve {id: {dur, starts:[...]}} con los instantes (locales) de cada paso."""
    scenes = [{"id": s["id"], "bdur": s["bdur"], "captions": [[st["t"], st["text"]] for st in s["steps"]]} for s in script]
    if not durations:
        return {s["id"]: {"k": 1.0, "dur": s["bdur"], "starts": [st["t"] for st in s["steps"]]} for s in script}
    return narration.plan_timing(scenes, durations, kmax=1.0)
