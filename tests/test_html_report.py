import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from audiodesign import cabling, diagrams, html_report, reports
from audiodesign.model import load_project

ROOT = Path(__file__).resolve().parents[1]
NS = "{http://www.w3.org/2000/svg}"


@pytest.fixture
def event():
    return load_project(ROOT / "proyectos" / "amplificacion_rukakura" / "amplificacion_rukakura.json")


@pytest.fixture
def concert():
    return load_project(ROOT / "templates" / "concierto.json")


def _boxes(svg):
    root = ET.fromstring(svg)
    return [(float(r.get("x")), float(r.get("y")), float(r.get("width")), float(r.get("height"))) for r in root.iter(NS + "rect") if r.get("rx") == "6"]


def _overlaps(boxes):
    return sum(1 for i, a in enumerate(boxes) for b in boxes[i + 1:]
               if a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3])


def test_parse_flowchart_handles_chains_and_labels():
    nodes, edges = diagrams.parse_flowchart('```mermaid\nflowchart LR\n    A["Uno"] -->|"x, 5 m"| B["Dos"] --> C["Tres"]\n    A -->|XLR| C\n```')
    assert nodes == {"A": "Uno", "B": "Dos", "C": "Tres"}
    assert edges == [("A", "B", "x, 5 m"), ("B", "C", ""), ("A", "C", "XLR")]


def test_collapse_ports_groups_stagebox_inputs():
    nodes = {"S1": "S32 IN 1", "S2": "S32 IN 2", "BOX": "S32", "SRC": "Fuente"}
    edges = [("SRC", "S1", "xlr"), ("SRC", "S2", "xlr"), ("BOX", "X", "AES50")]
    n, e = diagrams.collapse_ports(nodes, edges)
    assert "S1" not in n and "S2" not in n and ("SRC", "BOX", "xlr > IN 1") in e and ("SRC", "BOX", "xlr > IN 2") in e


@pytest.mark.parametrize("view", ["block", "signal", "network", "power"])
def test_every_view_renders_without_overlaps(event, view):
    text = {"block": reports.block_diagram_mermaid, "signal": cabling.signal_mermaid,
            "network": cabling.network_mermaid, "power": cabling.power_mermaid}[view](event)
    svg = diagrams.flow_svg(text)
    boxes = _boxes(svg)
    assert boxes and _overlaps(boxes) == 0
    assert min(b[1] for b in boxes) == pytest.approx(20)


def test_signal_view_collapses_stagebox_ports(event):
    svg = diagrams.flow_svg(cabling.signal_mermaid(event))
    assert "&gt; IN 18" in svg and "&gt; IN 8" in svg and "S32 IN 1<" not in svg


def test_floor_plan_needs_dimensions_and_marks_estimates(event, concert):
    assert diagrams.floor_plan_svg(concert) == ""
    svg = diagrams.floor_plan_svg(event)
    ET.fromstring(svg)
    assert "ESTIMADAS" in svg and "EXT-L" in svg and "FOH" in svg and "Audiencia (1000 personas)" in svg


def test_stage_plot_groups_by_stagebox_when_no_positions(event, concert):
    svg = reports.stage_plot_svg(event)
    assert "no representa la ubicacion real" in svg and "S32 (18 CH)" in svg and "SD8 (8 CH)" in svg
    assert len(list(ET.fromstring(svg).iter(NS + "circle"))) == 26
    assert "Sin posiciones definidas" not in reports.stage_plot_svg(concert)


def test_html_report_is_self_contained(event):
    page = html_report.html_report(event)
    assert page.startswith("<!DOCTYPE html>")
    assert "<script" not in page and "src=" not in page and "https://cdn" not in page
    for section in ("hallazgos", "planta", "bloques", "senal", "bom", "catalogo", "pendientes"):
        assert f'id="{section}"' in page
    assert page.count("<svg") == 6
    assert "retardo en cadena" in page and "a_verificar" in page and "verificado" in page


def test_html_report_escapes_user_text(event):
    event["meta"]["nombre"] = "<img src=x onerror=alert(1)>"
    event["pendientes"] = ["<script>alert(1)</script>"]
    page = html_report.html_report(event)
    assert "<img src=x" not in page and "<script>alert" not in page
    assert "&lt;img src=x" in page and "&lt;script&gt;alert(1)" in page


def test_html_report_works_for_default_templates(concert):
    page = html_report.html_report(concert)
    assert 'id="planta"' in page and "recinto.ancho_m" in page


def test_catalog_status_table_flags_unknown_refs(event):
    event["altavoces"][0]["ref"] = "no-existe"
    rows = html_report._catalog_rows(event)
    assert any(r[1] == "no-existe" and r[2] == "NO EXISTE" for r in rows)


def test_write_all_includes_html(tmp_path, event):
    names = {f.name for f in reports.write_all(event, tmp_path)}
    assert "informe.html" in names
    assert "Amplificacion Rukakura" in (tmp_path / "informe.html").read_text(encoding="utf-8")
