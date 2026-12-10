import csv
import io
import json
from pathlib import Path

import pytest

from audiodesign import cabling, reports
from audiodesign.model import load_project

TEMPLATES = Path(__file__).resolve().parents[1] / "templates"


@pytest.fixture
def project():
    return load_project(TEMPLATES / "concierto.json")


def test_every_input_has_a_cable(project):
    senal = [c for c in cabling.connections(project) if c["vista"] == "senal"]
    inputs = [c for c in senal if c["destino"].startswith("Stagebox") or "IN" in c["destino"]]
    assert len(inputs) >= len(project["entradas"])


def test_di_channel_adds_instrument_cable(project):
    di = [c for c in cabling.connections(project) if c["cable"] == "instrumento-ts"]
    assert len(di) == 1


def test_dante_goes_through_switch_and_is_counted_once(project):
    conns = cabling.connections(project)
    assert any(c["destino"] == "Switch de red" for c in conns)
    logical = [c for c in conns if c["vista"] == "senal" and c["origen"].startswith("Stagebox") and not c["fisico"]]
    assert len(logical) == 1
    rows = {r[1]: r for r in cabling.bom_rows(project) if r[0] == "Cable"}
    assert rows["CAT6 etherCON apantallado"][2] == 2


def test_speaker_cable_matches_channels_and_section(project):
    cable_id, runs = cabling._speaker_cable({"canales_usados": 4, "cable_mm2": 4})
    assert cable_id == "altavoz-8x4-nl8" and runs == 1
    cable_id, runs = cabling._speaker_cable({"canales_usados": 2, "cable_mm2": 6})
    assert cable_id == "altavoz-4x6-nl4" and runs == 1
    cable_id, _ = cabling._speaker_cable({"canales_usados": 1, "cable_mm2": 2.5})
    assert cable_id == "altavoz-2x2.5-nl2"


def test_long_run_flagged(project):
    project["altavoces"][0]["cable_m"] = 500
    assert any("supera" in c["notas"] for c in cabling.connections(project))


def test_bom_totals(project):
    rows = cabling.bom_rows(project)
    amps = sum(r[2] for r in rows if r[0] == "Amplificador")
    assert amps == sum(a.get("cantidad", 1) for a in project["amplificadores"])
    mics = sum(r[2] for r in rows if r[0] == "Microfono")
    di = sum(r[2] for r in rows if r[0] == "DI")
    assert mics + di == len(project["entradas"])
    parsed = list(csv.reader(io.StringIO(cabling.bom_csv(project))))
    assert parsed[0] == ["Categoria", "Descripcion", "Cantidad", "Unidad", "Notas"]
    assert len(parsed) == len(rows) + 1


def test_stands_resolved_with_alias(project):
    stands = {r[1] for r in cabling.bom_rows(project) if r[0] == "Soporte"}
    assert "Pie de microfono jirafa" in stands and "Pie de microfono corto/pequeno" in stands


def test_mermaid_views_are_valid_blocks(project):
    for fn in (cabling.signal_mermaid, cabling.network_mermaid, cabling.power_mermaid):
        text = fn(project)
        assert text.startswith("```mermaid\nflowchart") and text.rstrip().endswith("```")


def test_no_power_view_without_energy(project):
    project.pop("energia")
    assert not [c for c in cabling.connections(project) if c["vista"] == "potencia"]


def test_report_includes_cabling_files(tmp_path, project):
    files = {f.name for f in reports.write_all(project, tmp_path)}
    assert {"cableado_senal.md", "cableado_red.md", "cableado_potencia.md", "lista_cables.md", "bom.csv"} <= files
    assert "Lista de cables" in (tmp_path / "informe.md").read_text(encoding="utf-8")


def test_analog_snake_when_no_network():
    p = json.loads((TEMPLATES / "concierto.json").read_text(encoding="utf-8"))
    p["red_audio"] = {"protocolo": "analogico"}
    conns = cabling.connections(p)
    assert not any(c["destino"] == "Switch de red" for c in conns)
    assert any(c["cable"] == "snake-multipar-socapex" for c in conns)


def _event():
    return load_project(Path(__file__).resolve().parents[1] / "proyectos" / "amplificacion_rukakura" / "amplificacion_rukakura.json")


def test_event_project_loads_and_has_no_errors():
    from audiodesign import rules
    p = _event()
    assert not [f for f in rules.analyze(p) if f.level == rules.ERROR]


def test_no_dsp_feeds_speakers_from_stagebox():
    conns = cabling.connections(_event())
    assert not any("DSP" in c["origen"] or "DSP" in c["destino"] for c in conns)
    assert any(c["origen"] == "S32 (salidas)" and c["destino"].startswith("MAIN-L") for c in conns)


def test_speakers_chained_through_thru():
    conns = cabling.connections(_event())
    thru = [c for c in conns if "THRU" in c["notas"]]
    assert len(thru) == 6
    assert any(c["origen"].startswith("MAIN-L") and c["destino"].startswith("PEG-L") for c in thru)


def test_second_stagebox_inputs_are_patched_to_sd8():
    from audiodesign import reports
    patch = reports.patch_md(_event())
    assert "SD8 IN 1" in patch and "S32 IN 18" in patch


def test_manual_links_and_physical_flag():
    rows = {r[1]: r for r in cabling.bom_rows(_event()) if r[0] == "Cable"}
    assert rows["CAT5e RJ45"][2] == 3
    conns = cabling.connections(_event())
    assert any(c["destino"].startswith("X32 Compact") and c["vista"] == "red" and c["fisico"] for c in conns)


def test_iem_capacity_counts_individual_amplifiers():
    from audiodesign import rules
    findings = [f for f in rules.analyze(_event()) if f.area == "IEM cableado"]
    assert findings and findings[0].level == rules.OK
    p = _event()
    p["iem"]["amplificadores_individuales"] = 0
    assert [f for f in rules.analyze(p) if f.area == "IEM cableado"][0].level == rules.WARN
    p["iem"]["cantidad_amplificadores"] = 2
    assert [f for f in rules.analyze(p) if f.area == "IEM cableado"][0].level == rules.OK


def test_aes50_channel_budget():
    from audiodesign import rules
    p = _event()
    assert [f for f in rules.analyze(p) if f.area == "AES50"][0].level == rules.OK
    p["stageboxes_extra"][0]["entradas"] = 30
    assert [f for f in rules.analyze(p) if f.area == "AES50"][0].level == rules.WARN


def test_each_di_has_its_own_node():
    text = cabling.signal_mermaid(_event())
    assert "Generico DI pasiva (CH10)" in text and "Generico DI pasiva (CH11)" in text


def test_block_diagram_follows_project_topology():
    from audiodesign import reports
    text = reports.block_diagram_mermaid(_event())
    assert "DSP" not in text
    assert "THRU XLR" in text
    assert "X32 Compact" in text and "SD8" in text
    assert "8 mezclas" in text and "2 mezclas" in text and "IEM RF" not in text


def test_block_diagram_keeps_dsp_for_default_templates():
    from audiodesign import reports
    text = reports.block_diagram_mermaid(load_project(TEMPLATES / "concierto.json"))
    assert "Procesador de sistema / DSP" in text and "IEM RF x4" in text


def test_power_rule_counts_self_powered_speakers():
    from audiodesign import rules
    p = _event()
    p["energia"] = {"voltaje_v": 230, "breaker_a": 16, "circuitos": 1, "otros_w": 0, "tierra_ohm": 3}
    msg = [f for f in rules.analyze(p) if f.area == "energia"][0].message
    assert "autoamplificado" in msg
    p2 = _event()
    p2["altavoces"] = [s for s in p2["altavoces"] if not s.get("autoamplificado")]
    p2["energia"] = p["energia"]
    msg2 = [f for f in rules.analyze(p2) if f.area == "energia"][0].message
    demand = lambda m: int(m.split("demanda estimada ")[1].split(" W")[0])
    assert demand(msg) > demand(msg2)


def test_power_overload_detected_with_active_speakers():
    from audiodesign import rules
    p = _event()
    p["energia"] = {"voltaje_v": 230, "breaker_a": 6, "circuitos": 1, "otros_w": 0, "tierra_ohm": 3}
    assert [f for f in rules.analyze(p) if f.area == "energia"][0].level == rules.ERROR


def test_event_voice_and_keyboard_channels():
    p = _event()
    names = {e["ch"]: e["fuente"] for e in p["entradas"]}
    assert [names[i] for i in range(1, 6)] == ["Voz principal 1", "Voz principal 2", "Coro 1", "Coro 2", "Coro 3"]
    assert {e["microfono_ref"] for e in p["entradas"] if e["ch"] <= 5} == {"shure-sm58"}
    keys = [e for e in p["entradas"] if e["fuente"].startswith("Teclado")]
    assert len(keys) == 2 and all(e["tipo"] == "di" for e in keys)
    assert any(e["fuente"].startswith("Charango") and e["tipo"] == "di" for e in p["entradas"])
    assert len(p["entradas"]) == 26


def test_individual_iem_amplifiers_in_bom_and_cables():
    rows = cabling.bom_rows(_event())
    amps = [r for r in rows if r[0] == "Amplificador de auriculares"]
    assert sum(r[2] for r in amps) == 3
    links = [c for c in cabling.connections(_event()) if c["origen"] == "S32 (salidas)" and "mezcla" in c["notas"]]
    assert sorted(c["uds"] for c in links) == [2, 8]


def test_near_field_audience_uses_manufacturer_max_spl():
    from audiodesign import rules
    f = [x for x in rules.analyze(_event()) if x.area == "audiencia cercana"][0]
    assert f.level == rules.WARN and "121" in f.message
    p = _event()
    p["recinto"].pop("distancia_min_audiencia_m")
    assert not [x for x in rules.analyze(p) if x.area == "audiencia cercana"]


def test_catalog_fields_flow_into_project():
    p = _event()
    assert p["stagebox"]["salidas"] == 16
    assert p["altavoces"][0]["spl_max_db"] == 127 and p["altavoces"][0]["potencia_pico_w"] == 1000


def test_coverage_sums_all_main_cabinets_with_manufacturer_spl():
    from audiodesign import rules
    f = [x for x in rules.analyze(_event()) if x.area == "cobertura main"][0]
    assert f.level == rules.OK and "103.0" in f.message and "4 cajas" in f.message
    p = _event()
    p["recinto"]["distancia_max_audiencia_m"] = 45
    assert [x for x in rules.analyze(p) if x.area == "cobertura main"][0].level == rules.WARN


def test_geometry_rule_reports_far_corner():
    from audiodesign import rules
    f = [x for x in rules.analyze(_event()) if x.area == "geometria"][0]
    assert f.level == rules.OK and "46 m" in f.message and "EXT-L" in f.message
    p = _event()
    p["altavoces"] = [s for s in p["altavoces"] if s["rol"] not in ("out_fill", "side_fill", "delay")]
    assert [x for x in rules.analyze(p) if x.area == "geometria"][0].level == rules.WARN


def test_chained_fill_needs_own_output_and_delay():
    from audiodesign import rules
    findings = [f for f in rules.analyze(_event()) if f.area == "retardo en cadena"]
    assert len(findings) == 2 and all("112 ms" in f.message for f in findings)
    delays = {r["id"]: r["delay_ms"] for r in rules.compute_delays(_event())}
    assert delays["EXT-L"] == pytest.approx(111.9, abs=0.1)
    p = _event()
    for s in p["altavoces"]:
        if s["id"].startswith("EXT-"):
            s.pop("alimentado_desde")
    assert not [f for f in rules.analyze(p) if f.area == "retardo en cadena"]


def test_stagebox_output_budget():
    from audiodesign import rules
    f = [x for x in rules.analyze(_event()) if x.area == "salidas stagebox"][0]
    assert f.level == rules.OK and "14 de 16" in f.message and "dejaria 0 libres" in f.message
    p = _event()
    p["iem"]["mezclas"] = 12
    f = [x for x in rules.analyze(p) if x.area == "salidas stagebox"][0]
    assert f.level == rules.WARN and "requiere 2 salida(s) mas" in f.message
    p["iem"]["mezclas"] = 15
    assert [x for x in rules.analyze(p) if x.area == "salidas stagebox"][0].level == rules.ERROR


def test_output_budget_skipped_when_a_dsp_sits_between():
    from audiodesign import rules
    p = load_project(TEMPLATES / "concierto.json")
    assert not [f for f in rules.analyze(p) if f.area == "salidas stagebox"]


def test_accessories_in_bom():
    rows = [r for r in cabling.bom_rows(_event()) if r[0] == "Accesorio"]
    assert rows and "18 V" in rows[0][1]


def test_aes50_link_uses_estimated_length():
    link = [c for c in cabling.connections(_event()) if c["origen"] == "S32" and c["destino"].startswith("X32 (FOH)") and c["vista"] == "senal"][0]
    assert link["longitud_m"] == 25
