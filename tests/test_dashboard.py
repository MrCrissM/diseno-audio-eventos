import json
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from audiodesign import dashboard, diagrams, reports
from audiodesign.model import load_project

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "src" / "audiodesign" / "assets" / "dashboard.js"


@pytest.fixture
def event():
    return load_project(ROOT / "proyectos" / "amplificacion_rukakura" / "amplificacion_rukakura.json")


@pytest.fixture
def concert():
    return load_project(ROOT / "templates" / "concierto.json")


def _data(page):
    m = re.search(r'<script type="application/json" id="data">(.*?)</script>', page, flags=re.S)
    return json.loads(m.group(1).replace("<\\/", "</").replace("<\\!--", "<!--"))


def test_dashboard_is_self_contained(event):
    page = dashboard.dashboard_html(event)
    assert page.startswith("<!DOCTYPE html>")
    assert not re.search(r"<script[^>]+src=|<link[^>]+href=|@import|https://cdn", page)
    assert page.count("<script") == 2 and "</script>" in page


def test_dashboard_has_all_views_and_data(event):
    page = dashboard.dashboard_html(event)
    data = _data(page)
    assert list(data["titles"]) == ["resumen", "hallazgos", "planta", "detalle", "bloques", "senal", "red", "potencia", "escenario", "tablas", "equipos", "pendientes"]
    for key in ("v-planta", "v-detalle", "v-bloques", "v-senal", "v-red", "v-potencia", "v-escenario"):
        assert f'id="{key}"' in page
    assert len(data["tables"]["inputs"]["rows"]) == 26
    assert data["speakers"]["EXT-L"]["estado"] == "verificado"
    assert len(data["findings"]) == len(set((f["area"], f["message"]) for f in data["findings"]))


def test_svg_marker_ids_are_unique_across_views(event):
    page = dashboard.dashboard_html(event)
    ids = re.findall(r'<(?:marker|clipPath) id="([^"]+)"', page)
    assert len(ids) == len(set(ids)) and len(ids) >= 5
    for ref in set(re.findall(r"url\(#([^)]+)\)", page)):
        assert ref in ids, ref


def test_flow_svg_without_uid_is_unchanged(event):
    assert "url(#arr)" in diagrams.flow_svg(reports.block_diagram_mermaid(event))
    ET.fromstring(diagrams.flow_svg(reports.block_diagram_mermaid(event), uid="zz"))


def test_embedded_json_cannot_break_out_of_the_script_tag(event):
    event["pendientes"] = ["</script><img src=x onerror=alert(1)>", "<!-- x"]
    event["meta"]["nombre"] = "</title><script>alert(1)</script>"
    page = dashboard.dashboard_html(event)
    assert "<img src=x" not in page and "<script>alert(1)" not in page
    assert _data(page)["tables"]["bom"]["rows"]
    assert "&lt;/title&gt;" in page


def test_capacity_panel_reflects_overflow(event):
    panel = dashboard._capacity_panel(event)
    assert "14 de 16 (88 %)" in panel and "10 de 10 (100 %)" in panel
    event["iem"]["mezclas"] = 14
    assert 'class="full"' in dashboard._capacity_panel(event)


def test_dashboard_for_template_without_geometry(concert):
    page = dashboard.dashboard_html(concert)
    assert "recinto.ancho_m" in page and 'id="v-planta"' not in page
    assert "pendientes" not in _data(page)["titles"]


def test_write_all_and_cli_generate_dashboard(tmp_path, event):
    assert "dashboard.html" in {f.name for f in reports.write_all(event, tmp_path)}
    from audiodesign.cli import main
    out = tmp_path / "solo"
    assert main(["dashboard", str(ROOT / "proyectos" / "amplificacion_rukakura" / "amplificacion_rukakura.json"), "-o", str(out)]) == 0
    assert (out / "dashboard.html").stat().st_size > 50_000


@pytest.mark.skipif(shutil.which("node") is None, reason="node no disponible")
def test_js_pure_functions_in_node():
    script = f"""
const d=require({json.dumps(str(JS))});
const rows=[['b','10'],['a','9'],['c','100']];
const out={{num:d.sortRows(rows,1,'asc').map(r=>r[1]),txt:d.sortRows(rows,0,'desc').map(r=>r[0]),
f1:d.filterRows([['Shure SM58','voz']],'sm58 voz').length,f2:d.filterRows([['Shure SM58','voz']],'zzz').length,
z:d.zoomAt({{s:1,x:0,y:0}},2,100,50),c:d.clampScale(99),e:d.esc('<a href="x">&</a>')}};
console.log(JSON.stringify(out));"""
    res = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, encoding="utf-8")
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout)
    assert out["num"] == ["9", "10", "100"] and out["txt"] == ["c", "b", "a"]
    assert (out["f1"], out["f2"]) == (1, 0) and out["z"] == {"s": 2, "x": -100, "y": -50} and out["c"] == 8
    assert out["e"] == "&lt;a href=&quot;x&quot;&gt;&amp;&lt;/a&gt;"


@pytest.mark.skipif(shutil.which("node") is None, reason="node no disponible")
def test_js_syntax_is_valid():
    res = subprocess.run(["node", "--check", str(JS)], capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, res.stderr


def test_every_id_in_the_dashboard_is_unique(event):
    page = dashboard.dashboard_html(event)
    ids = re.findall(r'\sid="([^"]+)"', page)
    dup = sorted({i for i in ids if ids.count(i) > 1})
    assert not dup, dup
