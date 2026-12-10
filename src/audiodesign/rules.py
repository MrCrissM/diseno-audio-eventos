"""Reglas de diseno: analiza un proyecto y devuelve hallazgos (OK / AVISO / ERROR)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from . import acoustics as ac
from . import catalog, model

OK, WARN, ERROR = "OK", "AVISO", "ERROR"

SPL_TARGETS = {
    "conferencia": 75.0,
    "pop_rock": 100.0,
    "edm": 105.0,
    "jazz": 90.0,
    "voz": 90.0,
}

HEADROOM_DEFAULT = {"conferencia": 12.0, "pop_rock": 8.0, "edm": 4.0, "jazz": 14.0, "voz": 12.0}


@dataclass
class Finding:
    level: str
    area: str
    message: str

    def __str__(self) -> str:
        return f"[{self.level}] {self.area}: {self.message}"


def analyze(project: dict[str, Any]) -> list[Finding]:
    findings: list[Finding] = []
    findings += _check_speakers(project)
    findings += _check_amps(project)
    findings += _check_power(project)
    findings += _check_inputs(project)
    findings += _check_aes50(project)
    findings += _check_fill_delays(project)
    findings += _check_outputs(project)
    findings += _check_room(project)
    if project["meta"]["tipo"] == "concierto":
        findings += _check_concert(project)
    else:
        findings += _check_conference(project)
    return findings


def _check_room(p: dict[str, Any]) -> list[Finding]:
    """Geometria del local: techo y volumen, que todo quede dentro, musicos fuera del escenario, X32 Compact junto a la FOH y densidad del publico."""
    out: list[Finding] = []
    r = p.get("recinto", {})
    w, d = r.get("ancho_m"), r.get("fondo_m")
    if not (w and d):
        return out
    ce, vol, aud = model.ceiling(r), model.room_volume(r), r.get("audiencia")
    if ce and vol:
        shape = f"{ce[0]:g} m" if ce[0] == ce[1] else f"{ce[0]:g} m en el centro y {ce[1]:g} m en los extremos (frente y fondo)"
        per = f"; {vol / aud:.1f} m3 por persona" if aud else ""
        out.append(Finding(OK, "techo", f"altura del techo {shape}; volumen aproximado {vol:.0f} m3{per}"))
    pul, foh, cmp_, zone = r.get("pulpito_m"), r.get("foh_m"), r.get("compact_m"), r.get("zona_musicos")
    st = r.get("escenario")
    spots = {"pulpito": pul, "consola FOH": foh, "X32 Compact": cmp_, "stagebox": r.get("stagebox_m")}
    spots.update({s["id"]: s.get("pos_m") for s in p.get("altavoces", [])})
    outside = [name for name, pt in spots.items() if pt and not (0 <= pt[0] <= w and 0 <= pt[1] <= d)]
    if zone and not (0 <= zone["x_m"] and zone["x_m"] + zone["ancho_m"] <= w and 0 <= zone["y_m"] and zone["y_m"] + zone["fondo_m"] <= d):
        outside.append("zona de musicos")
    if outside:
        out.append(Finding(WARN, "posiciones", f"fuera del local ({w:g} x {d:g} m): {', '.join(outside)}; revisar sus posiciones"))
    if st and zone:
        gx = max(zone["x_m"] - (st["x_m"] + st["ancho_m"]), st["x_m"] - (zone["x_m"] + zone["ancho_m"]))
        gy = max(zone["y_m"] - st["fondo_m"], -(zone["y_m"] + zone["fondo_m"]))
        if gx < 0 and gy < 0:
            out.append(Finding(WARN, "posiciones", "la zona de musicos se solapa con el escenario: los musicos van en el piso, fuera de la tarima; separarlos o reducir la zona"))
        else:
            gap = (max(gx, 0) ** 2 + max(gy, 0) ** 2) ** 0.5
            side = "a la izquierda" if zone["x_m"] + zone["ancho_m"] / 2 < st["x_m"] + st["ancho_m"] / 2 else "a la derecha"
            out.append(Finding(OK, "posiciones", f"musicos en el piso, fuera del escenario ({side}, vistos desde la FOH), separados de el por {gap:.1f} m"))
    if st and pul and not model.on_stage(r, pul[0], pul[1]):
        out.append(Finding(WARN, "posiciones", "el pulpito esta fuera del escenario: debe quedar sobre la tarima"))
    if foh and cmp_:
        dist = ((foh[0] - cmp_[0]) ** 2 + (foh[1] - cmp_[1]) ** 2) ** 0.5
        out.append(Finding(OK, "X32 Compact", f"a {dist:.1f} m de la X32 FOH (por detras y a la derecha, junto a la entrada); el cable AES50 de la copia debe cubrir esa distancia con holgura"))
    if aud:
        top = model.audience_front_m(r)
        area = w * (d - top)
        if area > 0:
            dens = aud / area
            tail = "; confirmar el aforo permitido y las vias de evacuacion" if dens > 2 else ""
            out.append(Finding(WARN if dens > 2 else OK, "audiencia", f"{aud} personas en ~{area:.0f} m2 de zona de publico: {dens:.1f} personas por m2{tail}"))
    return out


def compute_delays(project: dict[str, Any]) -> list[dict[str, Any]]:
    temp = project["recinto"].get("temperatura_c", 20.0)
    rows = []
    for sp in project.get("altavoces", []):
        dist = sp.get("distancia_a_principal_m")
        if dist is None or sp["rol"] not in ("delay", "front_fill", "out_fill", "side_fill"):
            continue
        haas = 0.0 if sp["rol"] == "front_fill" else 10.0
        rows.append({
            "id": sp["id"],
            "rol": sp["rol"],
            "distancia_m": dist,
            "delay_ms": round(ac.tower_delay_ms(dist, temp, haas), 1),
            "nota": "incluye +10 ms Haas" if haas else "sin offset Haas; ajustar a oido/medicion",
        })
    sub_h = project["recinto"].get("sub_a_main_horizontal_m")
    sub_v = project["recinto"].get("sub_a_main_vertical_m")
    if sub_h is not None and sub_v is not None:
        rows.append({
            "id": "subs",
            "rol": "sub",
            "distancia_m": round((sub_h ** 2 + sub_v ** 2) ** 0.5, 2),
            "delay_ms": round(ac.sub_to_main_delay_ms(sub_h, sub_v, temp), 1),
            "nota": "alineacion sub-main (verificar con medicion de fase)",
        })
    return rows


def _check_speakers(p: dict[str, Any]) -> list[Finding]:
    out: list[Finding] = []
    amps = {a["id"]: a for a in p.get("amplificadores", [])}
    for sp in p.get("altavoces", []):
        if sp["rol"] == "linea_70v":
            continue
        if sp.get("autoamplificado"):
            out.append(Finding(OK, f"altavoz {sp['id']}", "autoamplificado: no requiere amplificador externo"))
            continue
        amp = amps.get(sp.get("amplificador"))
        if not amp:
            if sp["rol"] != "linea_70v":
                out.append(Finding(WARN, f"altavoz {sp['id']}", "sin amplificador asignado"))
            continue
        z = sp.get("impedancia_ohm", 8)
        n_per_ch = sp.get("cantidad_por_canal", 1)
        load = z / n_per_ch
        min_z = amp.get("impedancia_min_ohm", 4)
        if load < min_z:
            out.append(Finding(ERROR, f"altavoz {sp['id']}", f"carga {load:.1f} ohm < minimo del ampli {amp['id']} ({min_z} ohm)"))
        amp_w = amp["potencia_por_canal_w"].get(str(int(load)))
        if amp_w is None:
            out.append(Finding(WARN, f"altavoz {sp['id']}", f"sin dato de potencia del ampli a {load:.0f} ohm"))
            continue
        per_speaker_w = amp_w / n_per_ch
        lo, hi = ac.amp_power_range_w(sp["potencia_rms_w"])
        if per_speaker_w < lo:
            out.append(Finding(WARN, f"altavoz {sp['id']}", f"ampli entrega {per_speaker_w:.0f} W por altavoz, por debajo de 1x RMS ({lo:.0f} W): sin headroom"))
        elif per_speaker_w > hi * 1.25:
            out.append(Finding(ERROR, f"altavoz {sp['id']}", f"ampli entrega {per_speaker_w:.0f} W, supera 2x RMS ({hi:.0f} W): riesgo de dano, usar limitador"))
        else:
            out.append(Finding(OK, f"altavoz {sp['id']}", f"{per_speaker_w:.0f} W por altavoz vs RMS {sp['potencia_rms_w']:.0f} W"))
        length, section = sp.get("cable_m"), sp.get("cable_mm2")
        if length and section:
            loss = ac.cable_loss_db(length, section, load)
            lvl = OK if loss <= 0.5 else (WARN if loss <= 1.0 else ERROR)
            out.append(Finding(lvl, f"cable {sp['id']}", f"perdida {loss:.2f} dB ({length} m, {section} mm2, {load:.1f} ohm); objetivo <= 0.5 dB"))
    return out


def _check_amps(p: dict[str, Any]) -> list[Finding]:
    out: list[Finding] = []
    used: dict[str, int] = {}
    for sp in p.get("altavoces", []):
        if sp.get("amplificador"):
            used[sp["amplificador"]] = used.get(sp["amplificador"], 0) + sp.get("canales_usados", 1)
    for amp in p.get("amplificadores", []):
        n = used.get(amp["id"], 0)
        if n > amp.get("canales", 2):
            out.append(Finding(ERROR, f"ampli {amp['id']}", f"usa {n} canales, dispone de {amp.get('canales', 2)}"))
        elif n == 0:
            out.append(Finding(WARN, f"ampli {amp['id']}", "no tiene altavoces asignados"))
    return out


def _check_power(p: dict[str, Any]) -> list[Finding]:
    out: list[Finding] = []
    pw = p.get("energia")
    if not pw:
        return [Finding(WARN, "energia", "sin datos de distribucion electrica")]
    capacity = ac.circuit_capacity_w(pw["breaker_a"], pw["voltaje_v"]) * pw.get("circuitos", 1)
    amp_total = sum(a.get("potencia_total_w", 0) * a.get("cantidad", 1) for a in p.get("amplificadores", []))
    active = [s for s in p.get("altavoces", []) if s.get("autoamplificado")]
    active_total = sum(s["potencia_rms_w"] * s.get("cantidad", 1) for s in active)
    draw = ac.amp_mains_draw_w(amp_total) + ac.amp_mains_draw_w(active_total)
    other = pw.get("otros_w", 0)
    total = draw + other
    lvl = OK if total <= capacity else ERROR
    detail = f" (ampli externos {amp_total:.0f} W, {len(active)} altavoz(es) autoamplificado(s) {active_total:.0f} W)" if active else ""
    out.append(Finding(lvl, "energia", f"demanda estimada {total:.0f} W vs capacidad (80 %) {capacity:.0f} W en {pw.get('circuitos', 1)} circuito(s){detail}"))
    out.append(Finding(OK if pw.get("tierra_ohm", 0) and pw["tierra_ohm"] <= 5 else WARN, "tierra",
                       f"resistencia de tierra {pw.get('tierra_ohm', 'sin medir')} ohm (objetivo <= 5)"))
    return out


def _check_inputs(p: dict[str, Any]) -> list[Finding]:
    out: list[Finding] = []
    entradas = p.get("entradas", [])
    if not entradas:
        return [Finding(WARN, "entradas", "input list vacia")]
    cap = p.get("consola", {}).get("entradas")
    if cap and len(entradas) > cap:
        out.append(Finding(ERROR, "consola", f"{len(entradas)} entradas > {cap} disponibles"))
    elif cap:
        out.append(Finding(OK, "consola", f"{len(entradas)}/{cap} entradas usadas"))
    stage = p.get("stagebox", {}).get("entradas")
    if stage and len(entradas) > stage:
        out.append(Finding(WARN, "stagebox", f"{len(entradas)} entradas > {stage} del stagebox"))
    for e in entradas:
        if e.get("tipo") == "mic" and not e.get("microfono"):
            out.append(Finding(WARN, f"CH{e['ch']}", f"{e.get('fuente')}: falta modelo de microfono"))
        if e.get("tipo") == "mic_condensador" and not e.get("phantom"):
            out.append(Finding(ERROR, f"CH{e['ch']}", f"{e.get('fuente')}: condensador sin +48 V"))
    return out


def _near_peak_factory(distance_m: float):
    def peak(s: dict[str, Any]) -> float:
        if s.get("spl_max_db"):
            return s["spl_max_db"] - ac.db_voltage(distance_m)
        return ac.spl_at_distance(s["sensibilidad_db"], s["potencia_rms_w"], distance_m, s.get("cantidad", 1))
    return peak


def _check_concert(p: dict[str, Any]) -> list[Finding]:
    out: list[Finding] = []
    r = p["recinto"]
    genre = r.get("genero", "pop_rock")
    target = r.get("spl_objetivo_db", SPL_TARGETS.get(genre, 100.0))
    headroom = r.get("headroom_db", HEADROOM_DEFAULT.get(genre, 8.0))
    far = r.get("distancia_max_audiencia_m")
    mains = [s for s in p.get("altavoces", []) if s["rol"] == "main"]
    if mains and far:
        if all(s.get("spl_max_db") for s in mains):
            n = sum(s.get("cantidad", 1) for s in mains)
            total = sum(10 ** (s["spl_max_db"] / 10) * s.get("cantidad", 1) for s in mains)
            achievable = ac.db_power(total) - ac.db_voltage(far)
            detail = f"suma incoherente de {n} cajas con el SPL maximo del fabricante, campo libre"
        else:
            sp = mains[0]
            amp = next((a for a in p.get("amplificadores", []) if a["id"] == sp.get("amplificador")), None)
            n = sp.get("cantidad", 1)
            power = sp["potencia_rms_w"]
            if amp:
                power = min(power * 2, amp["potencia_por_canal_w"].get(str(int(sp.get("impedancia_ohm", 8))), power))
            achievable = ac.spl_at_distance(sp["sensibilidad_db"], power, far, n)
            need = ac.required_power_w(target, sp["sensibilidad_db"], far, headroom, n)
            detail = f"potencia necesaria {need:.0f} W por caja, {n} cajas"
        lvl = OK if achievable >= target + headroom else WARN
        out.append(Finding(lvl, "cobertura main",
                           f"a {far} m: SPL pico alcanzable {achievable:.1f} dB vs objetivo {target:.0f}+{headroom:.0f} dB headroom "
                           f"({detail})"))
        if achievable < target + headroom and far > 40:
            out.append(Finding(WARN, "cobertura main", "distancia > 40 m con main solo: considerar torres de delay o line array"))
    elif mains:
        out.append(Finding(WARN, "recinto", "falta distancia_max_audiencia_m"))
    ancho, fondo = r.get("ancho_m"), r.get("fondo_m")
    if ancho and fondo and far:
        corner = ((ancho / 2) ** 2 + fondo ** 2) ** 0.5
        if corner > far * 1.2:
            fills = [s["id"] for s in p.get("altavoces", []) if s["rol"] in ("out_fill", "side_fill", "delay")]
            base = (f"local {ancho:g} x {fondo:g} m: la esquina mas lejana esta a {corner:.0f} m del centro del escenario "
                    f"(distancia_max_audiencia_m = {far:g} m)")
            if fills:
                out.append(Finding(OK, "geometria", f"{base}; la cobertura lateral queda a cargo de {', '.join(fills)}"))
            else:
                out.append(Finding(WARN, "geometria", f"{base}; sin out fills: revisar la cobertura lateral"))
    near = r.get("distancia_min_audiencia_m")
    fields = [s for s in p.get("altavoces", []) if s["rol"] not in ("sub", "monitor")]
    if near and fields:
        worst = max(fields, key=_near_peak_factory(near))
        peak = _near_peak_factory(near)(worst)
        lvl = OK if peak <= 100 else WARN
        out.append(Finding(lvl, "audiencia cercana",
                           f"a {near} m de {worst['id']}: hasta {peak:.0f} dB SPL pico (maximo del equipo, campo libre); "
                           "limitar el nivel en el bus de salida y revisar la normativa local de niveles"))
    subs = [s for s in p.get("altavoces", []) if s["rol"] == "sub"]
    if mains and not subs and genre in ("pop_rock", "edm"):
        out.append(Finding(WARN, "subs", "genero con contenido grave sin subwoofers"))
    if subs and p["recinto"].get("sub_cardioide") is None:
        out.append(Finding(WARN, "subs", "definir si arreglo es cardioide (recomendado si hay escenario con musicos cerca)"))
    if subs and r.get("sub_a_main_horizontal_m") is None:
        out.append(Finding(WARN, "subs", "faltan sub_a_main_horizontal_m / vertical_m para calcular alineacion"))
    if r.get("audiencia", 0) > 2000 and not any(s["rol"] in ("delay", "front_fill") for s in p.get("altavoces", [])):
        out.append(Finding(WARN, "cobertura", "audiencia > 2000: revisar front fills y delays"))
    if not [s for s in p.get("altavoces", []) if s["rol"] == "monitor"] and not p.get("iem"):
        out.append(Finding(WARN, "monitoreo", "sin wedges ni IEM definidos"))
    iem = p.get("iem", {})
    if iem and iem.get("canales_rf", 0) > 0:
        out.append(Finding(WARN, "RF", f"{iem['canales_rf']} canales RF: realizar coordinacion de frecuencias in situ"))
    cap_info = iem_capacity(p)
    if cap_info:
        cap, unit_n = cap_info["cap"], cap_info["unit_channels"]
        if cap and iem["mezclas"] > cap:
            out.append(Finding(WARN, "IEM cableado", f"{iem['mezclas']} mezclas pero capacidad {cap} canales "
                               f"({iem.get('cantidad_amplificadores', 1)} x {unit_n}): faltan {iem['mezclas'] - cap}; "
                               "anadir otro amplificador de auriculares o compartir mezclas"))
        elif cap:
            out.append(Finding(OK, "IEM cableado", f"{iem['mezclas']} mezclas con capacidad {cap} canales"))
    return out


DELAY_ROLES = ("delay", "out_fill", "side_fill", "front_fill")


def _chained_fills(p: dict[str, Any]) -> list[tuple[dict[str, Any], dict[str, Any], float]]:
    """Cajas que necesitan retardo pero reciben la senal en cadena THRU desde una caja mas cercana a los main."""
    by_id = {s["id"]: s for s in p.get("altavoces", [])}
    temp = p["recinto"].get("temperatura_c", 20.0)
    found = []
    for s in p.get("altavoces", []):
        dist = s.get("distancia_a_principal_m")
        if s["rol"] not in DELAY_ROLES or not dist or not s.get("alimentado_desde"):
            continue
        root, seen = s, set()
        while root.get("alimentado_desde") in by_id and root["id"] not in seen:
            seen.add(root["id"])
            root = by_id[root["alimentado_desde"]]
        if dist - (root.get("distancia_a_principal_m") or 0) >= 3:
            found.append((s, root, ac.tower_delay_ms(dist, temp, 0.0 if s["rol"] == "front_fill" else 10.0)))
    return found


def _check_fill_delays(p: dict[str, Any]) -> list[Finding]:
    return [Finding(WARN, "retardo en cadena",
                    f"{s['id']} necesita ~{ms:.0f} ms de retardo ({s['distancia_a_principal_m']:g} m de los main) pero recibe la "
                    f"senal sin retardo de {root['id']} por la cadena THRU; alimentarla desde una salida propia del stagebox con retardo")
            for s, root, ms in _chained_fills(p)]


def stagebox_output_usage(p: dict[str, Any]) -> dict[str, Any] | None:
    """Salidas del stagebox principal usadas cuando no hay DSP entre la consola y las cajas."""
    if p.get("dsp", True):
        return None
    box = p.get("stagebox", {})
    cap = box.get("salidas")
    if not cap:
        return None
    spk = p.get("altavoces", [])
    heads = [s for s in spk if (s.get("autoamplificado") or s["rol"] == "linea_70v") and not s.get("alimentado_desde")]
    passive = sum(s.get("canales_usados", 1) for s in spk if not s.get("autoamplificado") and s["rol"] != "linea_70v")
    iem = p.get("iem") or {}
    mixes = int(iem.get("mezclas", 0)) if iem.get("tipo") == "cableado" else 0
    return {"used": len(heads) + passive + mixes, "cap": cap, "heads": len(heads), "passive": passive, "mixes": mixes,
            "name": box.get("nombre") or box.get("modelo", "stagebox")}


def iem_capacity(p: dict[str, Any]) -> dict[str, Any] | None:
    iem = p.get("iem") or {}
    if iem.get("tipo") != "cableado" or not iem.get("mezclas"):
        return None
    unit = catalog.get("iem", iem.get("amplificador_ref", "")) or {}
    cap = unit.get("canales", 0) * iem.get("cantidad_amplificadores", 1) + iem.get("amplificadores_individuales", 0)
    return {"mixes": int(iem["mezclas"]), "cap": cap, "unit_channels": unit.get("canales"), "units": iem.get("cantidad_amplificadores", 1)}


def _check_outputs(p: dict[str, Any]) -> list[Finding]:
    u = stagebox_output_usage(p)
    if not u:
        return []
    used, cap, name = u["used"], u["cap"], u["name"]
    free = cap - used
    detail = f"{u['heads']} cadena(s) de cajas activas + {u['passive']} entrada(s) de ampli + {u['mixes']} mezclas IEM"
    if used > cap:
        return [Finding(ERROR, "salidas stagebox", f"{used} salidas necesarias y {name} tiene {cap} ({detail})")]
    msg = f"{used} de {cap} salidas de {name} usadas, {free} libres ({detail})"
    move = len(_chained_fills(p))
    if move:
        left = free - move
        msg += f"; dar salida propia a {move} caja(s) con retardo " + (f"dejaria {left} libres" if left >= 0 else f"requiere {-left} salida(s) mas")
        return [Finding(OK if left >= 0 else WARN, "salidas stagebox", msg)]
    return [Finding(OK, "salidas stagebox", msg)]


def _check_aes50(p: dict[str, Any]) -> list[Finding]:
    if (p.get("red_audio", {}).get("protocolo") or "").lower() != "aes50":
        return []
    boxes = [p.get("stagebox", {})] + list(p.get("stageboxes_extra", []))
    total = sum(b.get("entradas", 0) for b in boxes)
    out = [Finding(OK if total <= 48 else WARN, "AES50",
                   f"{total} entradas de stagebox sobre un enlace AES50 en cascada (limite 48 canales por enlace a 48 kHz)")]
    declared = len(p.get("entradas", []))
    if total and declared > total:
        out.append(Finding(ERROR, "AES50", f"{declared} entradas definidas pero solo {total} disponibles en las stageboxes"))
    return out


def _check_conference(p: dict[str, Any]) -> list[Finding]:
    out: list[Finding] = []
    r = p["recinto"]
    c = p.get("conferencia")
    if not c:
        return [Finding(WARN, "conferencia", "falta la seccion 'conferencia' (PAG/NAG)")]
    nom = c.get("nom", 1)
    pag = ac.pag_db(c["d0_m"], c["d1_m"], c["d2_m"], c["d4_m"], nom)
    nag = ac.nag_db(c["d0_m"], c["d3_m"])
    margin = pag - nag
    lvl = OK if margin >= 0 else ERROR
    out.append(Finding(lvl, "PAG/NAG", f"PAG {pag:.1f} dB, NAG {nag:.1f} dB, margen {margin:+.1f} dB (NOM={nom}, FSM 6 dB)"))
    if margin < 0:
        out.append(Finding(WARN, "PAG/NAG", "acercar microfono al orador (reducir D4), alejar mic de altavoz (subir D1) o reducir NOM"))
    if r.get("volumen_m3") and r.get("absorcion_m2"):
        rt = ac.rt60_sabine(r["volumen_m3"], r["absorcion_m2"])
        lvl = OK if 0.4 <= rt <= 0.8 else WARN
        out.append(Finding(lvl, "RT60", f"{rt:.2f} s (objetivo 0.5-0.8 s)"))
        dc = ac.critical_distance_m(r["volumen_m3"], rt, c.get("q_altavoz", 5.0))
        out.append(Finding(OK, "distancia critica", f"Dc {dc:.1f} m (oyentes mas lejanos deberian estar cerca de Dc)"))
        if c["d2_m"] > 1.5 * dc:
            out.append(Finding(WARN, "cobertura", f"oyente mas lejano a {c['d2_m']} m de su altavoz, > 1.5 x Dc: anadir altavoces distribuidos"))
    micro_count = len(p.get("microfonos", []))
    if micro_count and nom > max(1, round(micro_count * 0.2)) and not c.get("automezclador"):
        out.append(Finding(WARN, "NOM", f"NOM {nom} > 20 % de {micro_count} micros sin automezclador"))
    if c.get("audioconferencia") and not (c.get("mix_minus") and c.get("aec")):
        out.append(Finding(ERROR, "audioconferencia", "requiere mix-minus y AEC activados"))
    if c.get("linea_70v"):
        l = c["linea_70v"]
        load = ac.line_total_load_w(l["taps"])
        need = ac.line_amp_size_w(load)
        have = l["ampli_w"]
        out.append(Finding(OK if have >= need else ERROR, "linea 70V",
                           f"carga {load:.0f} W, ampli minimo {need:.0f} W (+25 %), disponible {have} W; corriente {ac.line_current_a(load, l['voltaje_v']):.1f} A"))
    if c.get("sti_objetivo", 0.6) < 0.6:
        out.append(Finding(WARN, "STI", "objetivo STI < 0.60; recomendado >= 0.60 (>= 0.75 premium)"))
    return out
