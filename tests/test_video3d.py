import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from audiodesign import narration, video, video3d, video3d_script
from audiodesign.cli import main
from audiodesign.model import load_project

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "proyectos" / "amplificacion_rukakura" / "amplificacion_rukakura.json"
JS = ROOT / "src" / "audiodesign" / "assets" / "scene3d.js"
ASSETS = ROOT / "src" / "audiodesign" / "assets"
HAVE_3D = bool(shutil.which("node")) and (video3d.TOOLS / "node_modules" / "three").exists() and (video3d.TOOLS / "node_modules" / "esbuild").exists()
needs_3d = pytest.mark.skipif(not HAVE_3D, reason="faltan node, three o esbuild en tools/video")


@pytest.fixture
def event():
    return load_project(PROJECT)


@pytest.fixture
def geo(event):
    return video3d.build_geometry(event)


def _data(page):
    m = re.search(r'<script type="application/json" id="data">(.*?)</script>', page, flags=re.S)
    return json.loads(m.group(1).replace("<\\/", "</"))


# ---- geometria -------------------------------------------------------------------------------------------------

def test_geometry_has_every_positioned_speaker(geo, event):
    assert {s["id"] for s in geo["altavoces"]} == {s["id"] for s in event["altavoces"] if s.get("pos_m")}
    assert geo["sala"]["ancho"] == 32 and geo["sala"]["fondo"] == 18
    assert geo["sala"]["alto"] == 15 and geo["sala"]["alto_extremos"] == 5 and geo["sala"]["alto_estimado"] is False
    assert geo["pulpito"] == [16, 1] and geo["pulpito_tam"] is None and geo["compact"] == [17.4, 17.4]
    assert (geo["escenario"]["ancho"], geo["escenario"]["fondo"]) == (3, 2) and geo["zona_musicos"]["elev"] == 0 and geo["stagebox"]["elev"] == 0


def test_real_manufacturer_dimensions_are_used_and_flagged(geo):
    by = {s["id"]: s for s in geo["altavoces"]}
    assert (by["EXT-L"]["alto"], by["EXT-L"]["ancho"], by["EXT-L"]["fondo"]) == pytest.approx((0.49, 0.313, 0.262)) and by["EXT-L"]["dim_real"]
    assert (by["MAIN-L"]["alto"], by["MAIN-L"]["ancho"], by["MAIN-L"]["fondo"]) == pytest.approx((0.707, 0.439, 0.365)) and by["MAIN-L"]["dim_real"]
    assert (by["PEG-L"]["alto"], by["PEG-L"]["ancho"], by["PEG-L"]["fondo"]) == pytest.approx((0.664, 0.380, 0.316)) and by["PEG-L"]["dim_real"]


def test_unverified_sizes_are_not_presented_as_real(geo):
    sub = next(s for s in geo["altavoces"] if s["id"] == "SUB-L")
    assert sub["dim_real"] is False or sub["estado"] == "a_verificar"


def test_dims_parser_accepts_catalog_text_and_rejects_bad_input():
    assert video3d._dims({"dimensiones_mm": "490 x 313 x 262"}) == ((0.49, 0.313, 0.262), True)
    assert video3d._dims({"dimensiones_mm": "490,5 x 313 x 262"})[0][0] == pytest.approx(0.4905)
    assert video3d._dims({"dimensiones_mm": "490 x 313"}) == (None, False)
    assert video3d._dims({}) == (None, False) and video3d._dims(None) == (None, False)


def test_speakers_on_stage_are_raised_by_the_stage_height(geo):
    st = geo["escenario"]
    on = [s for s in geo["altavoces"] if st["x"] <= s["x"] <= st["x"] + st["ancho"] and s["z"] <= st["fondo"]]
    off = [s for s in geo["altavoces"] if s not in on]
    assert all(s["elev"] >= st["alto"] for s in on)
    assert all(s["elev"] < st["alto"] + 3 for s in off)


def test_geometry_needs_room_dimensions(event):
    event["recinto"].pop("ancho_m")
    with pytest.raises(video3d.Video3DError, match="ancho_m"):
        video3d.build_geometry(event)


def test_chain_links_reference_existing_speakers(geo):
    ids = {s["id"] for s in geo["altavoces"]}
    chained = [s for s in geo["altavoces"] if s["cadena"]]
    assert len(chained) == 6 and all(s["cadena"] in ids for s in chained)


# ---- camara ----------------------------------------------------------------------------------------------------

def test_every_shot_is_well_formed_and_never_inside_the_crowd(geo):
    shots = video3d.shot_plan(geo)
    st = geo["escenario"]
    for name, s in shots.items():
        assert len(s["pos"]) == 3 and len(s["look"]) == 3 and 20 < s["fov"] < 100, name
        assert s["pos"] != s["look"], name
        in_audience = s["pos"][2] > geo["audiencia_z0"] and 0 < s["pos"][0] < geo["sala"]["ancho"] and s["pos"][2] < geo["sala"]["fondo"]
        assert not in_audience or s["pos"][1] >= 4.0, f"{name}: la camara quedaria entre el publico"
        assert 0 < s["pos"][1] < 60, name


def test_highlight_keys_refer_to_real_objects(geo):
    known = {s["id"] for s in geo["altavoces"]} | {"escenario", "musicos", "pulpito", "foh", "compact", "stagebox", "ups"}
    for name, s in video3d.shot_plan(geo).items():
        assert set(s.get("res", [])) <= known, name
        assert set(s.get("etq", [])) <= known, name


def test_overview_shots_label_both_far_speakers(geo):
    assert {"EXT-L", "EXT-R"} <= set(video3d.shot_plan(geo)["aerea"]["etq"])


# ---- guion -----------------------------------------------------------------------------------------------------

def test_story_scenes_are_contiguous_and_the_track_covers_them(event):
    st = video3d.build_story3d(event)
    t = 0.0
    for s in st["scenes"]:
        assert s["t0"] == pytest.approx(t)
        t += s["dur"]
    assert st["duration"] == pytest.approx(t)
    track = st["track"]
    assert track[0]["t"] == 0.0 and [x["t"] for x in track] == sorted(x["t"] for x in track)
    assert {x["shot"] for x in track} <= set(st["shots"])
    assert all(x["dur"] > 0 for x in track)


def test_every_caption_is_inside_its_scene_and_has_a_spoken_line(event):
    st = video3d.build_story3d(event)
    assert sum(len(s["captions"]) for s in st["scenes"]) == len(st["script"])
    for s in st["scenes"]:
        assert all(0 <= c[0] < s["dur"] for c in s["captions"])
    assert all(c["say"] for c in st["script"])


def test_spoken_equipment_figures_come_from_the_data(event):
    """El vídeo no puede atribuir a un equipo los datos de otro: regresión de EON510 dicho como 500 W."""
    say = " ".join(c["say"] for c in video3d.build_story3d(event)["script"])
    assert "eon 510 de 280 vatios" in say and "500 vatios continuos, hasta 127 decibelios" in say and "hasta 126 decibelios" in say
    assert "eon 510 de 500" not in say


def test_extremes_line_uses_the_far_speakers_and_the_computed_distance(event):
    line = next(c["text"] for c in video3d.build_story3d(event)["script"] if "extremos" in c["text"])
    assert "EON510" in line and "280 W" in line and "15 m" in line and "57 ms" in line


def test_changing_the_project_changes_the_script(event):
    for s in event["altavoces"]:
        if s["id"] == "EXT-L":
            s["potencia_rms_w"] = 300
            s["pos_m"] = [3.0, 6.0]
    for s in event["altavoces"]:
        if s["id"] == "EXT-R":
            s["potencia_rms_w"] = 300
    text = " ".join(c["text"] for c in video3d.build_story3d(event)["script"])
    assert "300 W" in text


def test_retime_stretches_scenes_to_the_voice_without_moving_steps_earlier(event):
    base = video3d.build_story3d(event)
    durs = {}
    for c in base["script"]:
        durs.setdefault(c["scene"], []).append(5.0)
    st = video3d.build_story3d(event, durs)
    assert st["duration"] > base["duration"]
    for s in st["scenes"]:
        starts = [c[0] for c in s["captions"]]
        assert starts == sorted(starts) and all(starts[i + 1] - starts[i] >= 5.0 for i in range(len(starts) - 1))


def test_no_scene_is_empty_when_data_is_missing():
    p = load_project(ROOT / "templates" / "concierto.json")
    p["recinto"].update({"ancho_m": 40, "fondo_m": 20})
    st = video3d.build_story3d(p)
    assert st["scenes"][0]["id"] == "portada" and st["duration"] > 20


# ---- pagina ----------------------------------------------------------------------------------------------------

def test_page_is_self_contained_and_escapes_user_text(event):
    event["meta"]["nombre"] = "</title><script>alert(1)</script>"
    event["pendientes"] = ["</script><img src=x onerror=alert(1)>"]
    page = video3d.page3d(event, bundle="/* escena */")
    assert not re.search(r"<script[^>]+src=|<link[^>]+href=|@import|https://", page)
    assert "<script>alert(1)" not in page and "<img src=x" not in page
    data = _data(page)
    assert {"geo", "shots", "scenes", "track", "duration"} <= set(data)


def test_page_ids_are_unique_and_carry_the_cover(event):
    page = video3d.page3d(event, bundle="")
    ids = re.findall(r'\sid="([^"]+)"', page)
    assert len(ids) == len(set(ids))
    assert "Recorrido 3D del sistema de sonido" in page and "1000 personas" in page and "32 x 18" in page


# ---- JavaScript ------------------------------------------------------------------------------------------------

@pytest.mark.skipif(not shutil.which("node"), reason="node no disponible")
def test_scene_js_is_valid_javascript():
    assert subprocess.run(["node", "--check", str(JS)], capture_output=True, timeout=30).returncode == 0


def test_scene_js_uses_the_safe_patterns_found_in_review():
    s = JS.read_text(encoding="utf-8")
    world = (ASSETS / "world3d.js").read_text(encoding="utf-8")
    assert "cam.updateMatrixWorld(true)" in s, "las etiquetas se calcularian con la camara del fotograma anterior"
    assert "TubeGeometry" in world and "LineBasicMaterial({ color: 0xfb923c" not in world
    assert "afterCover" in s, "el fundido a negro solo debe aparecer tras la portada"


def test_video_and_dashboard_viewers_share_the_same_scene_code():
    world = (ASSETS / "world3d.js").read_text(encoding="utf-8")
    video_entry = JS.read_text(encoding="utf-8")
    tour_entry = (ASSETS / "tour3d.js").read_text(encoding="utf-8")
    assert "export function createWorld" in world and "THREE.Scene" not in video_entry + tour_entry
    for entry in (video_entry, tour_entry):
        assert 'from "./world3d.js"' in entry and "createWorld(" in entry
    assert "OrbitControls" in tour_entry and "OrbitControls" not in video_entry
    assert "preserveDrawingBuffer" in video_entry, "el video necesita leer el lienzo para capturar los fotogramas"


@pytest.mark.skipif(not shutil.which("node"), reason="node no disponible")
def test_tour_js_is_valid_javascript():
    assert subprocess.run(["node", "--check", str(ASSETS / "world3d.js")], capture_output=True, timeout=30).returncode == 0
    assert subprocess.run(["node", "--check", str(ASSETS / "tour3d.js")], capture_output=True, timeout=30).returncode == 0


@needs_3d
def test_bundle_is_rebuilt_when_a_shared_module_changes(tmp_path, monkeypatch):
    world = ASSETS / "world3d.js"
    video3d.build_bundle(log=lambda m: None)
    out = video3d.TOOLS / "dist" / "scene3d.bundle.js"
    before = out.stat().st_mtime
    os.utime(world, None)
    video3d.build_bundle(log=lambda m: None)
    assert out.stat().st_mtime > before


# ---- CLI y render ----------------------------------------------------------------------------------------------

@needs_3d
def test_cli_solo_html_creates_the_3d_page(tmp_path):
    assert main(["video", str(PROJECT), "-o", str(tmp_path), "--3d", "--solo-html"]) == 0
    page = (tmp_path / "video_3d.html").read_text(encoding="utf-8")
    assert len(page) > 400_000 and "THREE" not in page.split("<script")[0] and 'id="gl"' in page


def test_cli_reports_a_clear_error_for_projects_without_dimensions(tmp_path, event, monkeypatch):
    event["recinto"].pop("fondo_m")
    f = tmp_path / "p.json"
    f.write_text(json.dumps(event), encoding="utf-8")
    monkeypatch.setattr(video, "check_tools", lambda: ("node", "ffmpeg"))
    assert main(["video", str(f), "-o", str(tmp_path / "o"), "--3d", "--sin-voz"]) == 2


def test_missing_three_is_reported_before_rendering(monkeypatch):
    monkeypatch.setattr(video3d.shutil, "which", lambda name: "node" if name == "node" else None)
    monkeypatch.setattr(video3d, "TOOLS", Path("Z:/no-existe"))
    with pytest.raises(video3d.Video3DError, match="npm install"):
        video3d.build_bundle()


@needs_3d
def test_a_real_frame_is_rendered_with_webgl(tmp_path):
    out = video3d.render_video3d(load_project(PROJECT), tmp_path, scale=1, stills=[27.0], narrate=False, log=lambda m: None)
    png = tmp_path / "fotograma_27s.png"
    assert out == tmp_path and png.exists() and png.stat().st_size > 30_000
    data = png.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"


def test_speakable_units_used_by_the_tour():
    sp = narration.speakable
    assert sp("500 W continuos, hasta 127 dB") == "500 vatios continuos, hasta 127 decibelios"
    assert sp("pesa 17,7 kg") == "pesa 17,7 kilos" and sp("unos 112 ms") == "unos 112 milisegundos"
    assert sp("JBL EON615") == "jota be ele eon 615" and sp("EON510") == "eon 510"
    assert sp("La X32 y la S32") == "La equis 32 y la ese 32"


@needs_3d
def test_render_mode_hides_the_player_controls(tmp_path):
    """Regresion: la barra de reproduccion quedo grabada en el MP4 porque la escena 3D no activaba el modo render."""
    page = tmp_path / "p.html"
    page.write_text(video3d.page3d(load_project(PROJECT)), encoding="utf-8")
    probe = tmp_path / "probe.mjs"
    base = (video3d.TOOLS / "node_modules" / "playwright-core" / "index.mjs").as_uri()
    probe.write_text(
        f"import {{ chromium }} from {json.dumps(base)};\n"
        "const b = await chromium.launch({ headless: true, args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });\n"
        "const out = {};\n"
        f"for (const mode of ['', '#render']) {{ const p = await b.newPage({{ viewport: {{ width: 1280, height: 720 }} }});\n"
        f"  await p.goto({json.dumps(page.as_uri())} + mode);\n"
        "  await p.waitForFunction(() => window.__ready === true, null, { timeout: 30000 });\n"
        "  out[mode || 'preview'] = await p.evaluate(() => getComputedStyle(document.getElementById('ui')).display); await p.close(); }\n"
        "console.log(JSON.stringify(out)); await b.close();\n", encoding="utf-8")
    res = subprocess.run(["node", str(probe)], capture_output=True, text=True, timeout=90, cwd=str(tmp_path))
    assert res.returncode == 0, res.stderr
    shown = json.loads(res.stdout.strip().splitlines()[-1])
    assert shown["preview"] != "none" and shown["#render"] == "none"
