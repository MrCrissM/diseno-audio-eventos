import json
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from audiodesign import dashboard, diagrams, reports
from audiodesign.model import load_project

from audiodesign import video3d

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "src" / "audiodesign" / "assets" / "dashboard.js"
HAVE_3D = bool(shutil.which("node")) and (video3d.TOOLS / "node_modules" / "three").exists() and (video3d.TOOLS / "node_modules" / "esbuild").exists()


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
    assert list(data["titles"]) == ["resumen", "hallazgos", "pendientes", "planta", "detalle", "escenario", "bloques", "senal", "red", "potencia", "tablas", "equipos", "informe"]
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
    assert "pendientes" not in _data(page)["titles"] and "recorrido" not in _data(page)["titles"]


def test_write_all_and_cli_generate_dashboard(tmp_path, event):
    assert "dashboard.html" in {f.name for f in reports.write_all(event, tmp_path)}
    from audiodesign.cli import main
    out = tmp_path / "solo"
    assert main(["dashboard", str(ROOT / "proyectos" / "amplificacion_rukakura" / "amplificacion_rukakura.json"), "-o", str(out)]) == 0
    assert (out / "dashboard.html").stat().st_size > 50_000
    assert main(["dashboard", str(ROOT / "proyectos" / "amplificacion_rukakura" / "amplificacion_rukakura.json"), "-o", str(out), "--sin-3d"]) == 0
    assert 'id="data3d"' not in (out / "dashboard.html").read_text(encoding="utf-8")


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


# ---- informe integrado, recorrido 3D, videos y funciones puras --------------------------------------------------------------------

def test_the_full_report_is_inside_the_dashboard(event):
    page = dashboard.dashboard_html(event)
    for sid in ("resumen", "hallazgos", "planta", "senal", "red", "escenario", "retardos", "inputs", "patch", "cables", "bom", "catalogo", "pendientes"):
        assert f'<h2 id="doc-{sid}">' in page, sid
    assert page.count('class="docwrap"') == 1 and 'data-doc="doc-bom"' in page


def test_report_sections_are_reusable_and_prefix_their_ids(event):
    from audiodesign import html_report
    plain = html_report.report_sections(event)
    prefixed = html_report.report_sections(event, idp="x-", uid="u")
    assert [i for i, _, _ in plain][0] == "resumen" and [i for i, _, _ in prefixed][0] == "x-resumen"
    assert 'id="arr' in "".join(b for _, _, b in plain) and 'id="arr"' not in "".join(b for _, _, b in prefixed)


def test_media_and_downloads_view(event, tmp_path):
    (tmp_path / "video.mp4").write_bytes(b"x")
    (tmp_path / "bom.csv").write_text("a", encoding="utf-8")
    media = dashboard.detect_media(tmp_path)
    assert [m["file"] for m in media] == ["video.mp4", "bom.csv"]
    page = dashboard.dashboard_html(event, media=media)
    assert 'src="video.mp4"' in page and 'href="bom.csv"' in page and "archivos" in _data(page)["titles"]
    assert "archivos" not in _data(dashboard.dashboard_html(event))["titles"]


def test_tour_payload_describes_every_object_in_the_scene(event):
    payload = dashboard._tour_payload(event)
    info = payload["info"]
    assert {s["id"] for s in event["altavoces"]} <= set(info)
    assert {"foh", "stagebox", "escenario", "pulpito", "musicos", "audiencia", "ups"} <= set(info)
    assert info["EXT-L"]["estado"] == "verificado" and ["Potencia continua", "280 W"] in info["EXT-L"]["filas"]
    assert all(v["key"] in payload["shots"] for v in payload["views"]) and payload["script"][0]["say"]
    assert sum(len(s["captions"]) for s in payload["scenes"]) == len(payload["script"])


def test_tour_assets_are_skipped_when_the_room_has_no_dimensions(concert):
    assert dashboard.tour3d_assets(concert) is None


@pytest.mark.skipif(not HAVE_3D, reason="faltan node, three o esbuild en tools/video")
def test_dashboard_embeds_the_3d_viewer_without_external_resources(event):
    page = dashboard.dashboard_html(event, tour3d=True)
    assert "recorrido" in _data(page)["titles"] and _data(page)["has3d"] is True
    assert not re.search(r"<script[^>]+src=|<link[^>]+href=|@import|https://cdn", page)
    assert page.count("<script") == 4 and 'id="tour3d"' in page and "AudioTour" in page
    ids = re.findall(r'\sid="([^"]+)"', page)
    assert len(ids) == len(set(ids))
    assert len(page) > 400_000


@pytest.mark.skipif(shutil.which("node") is None, reason="node no disponible")
def test_js_csv_and_global_search_in_node():
    script = f"""
const d=require({json.dumps(str(JS))});
const D={{titles:{{resumen:'Resumen',tablas:'Tablas'}},findings:[{{level:'AVISO',area:'retardo',message:'EXT-L necesita 112 ms'}},{{level:'OK',area:'x',message:'EXT-L bien'}}],
 tables:{{inputs:{{head:['CH','Fuente'],rows:[[1,'Voz SM58'],[2,'Bajo']]}},patch:{{head:[],rows:[]}}}}}};
console.log(JSON.stringify({{csv:d.toCsv(['a','b'],[[1,'x,y'],[2,'di "z"']]),
  r:d.searchAll(D,'sm58').map(x=>[x.kind,x.view,x.tab]),f:d.searchAll(D,'ext-l').map(x=>x.kind),v:d.searchAll(D,'tabl').map(x=>x.kind),none:d.searchAll(D,'')}}));"""
    res = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, encoding="utf-8")
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout)
    assert out["csv"] == 'a,b\r\n1,"x,y"\r\n2,"di ""z"""'
    assert out["r"] == [["Input list", "tablas", "t-inputs"]] and out["f"] == ["Hallazgo"] and out["v"] == ["Vista"] and out["none"] == []


def test_dashboard_tables_have_a_download_and_search_for_each_tab(event):
    page = dashboard.dashboard_html(event)
    for tid, _, name in dashboard.TABLE_TABS:
        assert f'data-csv="{tid}" data-name="{name}"' in page and f'data-tab="{tid}"' in page
