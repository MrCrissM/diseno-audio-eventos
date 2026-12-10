import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from audiodesign import diagrams, video
from audiodesign.model import load_project

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "src" / "audiodesign" / "assets" / "video.js"


@pytest.fixture
def event():
    return load_project(ROOT / "proyectos" / "amplificacion_rukakura" / "amplificacion_rukakura.json")


@pytest.fixture
def concert():
    return load_project(ROOT / "templates" / "concierto.json")


def _data(page):
    m = re.search(r'<script type="application/json" id="data">(.*?)</script>', page, flags=re.S)
    return json.loads(m.group(1).replace("<\\/", "</"))


def test_story_scenes_are_contiguous_and_sum_to_duration(event):
    st = video.build_story(event)
    t = 0.0
    for s in st["scenes"]:
        assert s["t0"] == pytest.approx(t)
        t += s["dur"]
    assert st["duration"] == pytest.approx(t)
    assert [s["id"] for s in st["scenes"]] == ["title", "plan", "detail", "flow", "dual", "bars", "summary"]


def test_captions_are_inside_their_scene_and_sorted(event):
    for s in video.build_story(event)["scenes"]:
        times = [c[0] for c in s["captions"]]
        assert times == sorted(times)
        assert all(0 <= x < s["dur"] for x in times), s["id"]


def test_story_uses_project_data(event):
    page = video.video_html(event)
    data = _data(page)
    text = " ".join(c[1] for s in data["scenes"] for c in s["captions"])
    assert "1000 personas" in page and "32 x 18" in text and "techo de 5 a 15 m" in text and "26 canales de entrada" in text
    assert "9 grupos y 24 canales" in text and "10 mezclas (8 por Behringer HA8000 y 2" in text
    assert "a la izquierda vistos desde la consola" in text and "fuera del escenario" in text and "solo lo ocupa el púlpito" in text and "15 m del púlpito" in text and "X32 Compact, a 2 m de ella" in text and "señal" in text and "diseño" in text


def test_title_is_outside_the_card(event):
    page = video.video_html(event)
    before = page[: page.index('<section class="full"')]
    assert before.rstrip().endswith("</div>")
    assert page.index('<div id="card">') < page.index('id="sc-plan"') < page.index('id="sc-title"')


def test_html_is_self_contained_and_ids_unique(event):
    page = video.video_html(event)
    assert not re.search(r"<script[^>]+src=|<link[^>]+href=|@import|https://cdn", page)
    ids = re.findall(r'<(?:marker|clipPath) id="([^"]+)"', page)
    assert len(ids) == len(set(ids)) and len(ids) >= 6
    for ref in set(re.findall(r"url\(#([^)]+)\)", page)):
        assert ref in ids, ref


def test_animation_hooks_exist_in_the_svgs(event):
    page = video.video_html(event)
    for cls in ("room", "aud", "stage", "zone", "pulpit", "sp", "chain", "foh", "fohline", "chip", "zlbl"):
        assert f'class="{cls}' in page or f'class="{cls} ' in page or f"class='{cls}" in page, cls
    assert page.count('class="n"') >= 20 and page.count('class="e"') >= 20 and 'pathLength="1"' in page


def test_text_is_escaped(event):
    event["meta"]["nombre"] = "</title><script>alert(1)</script>"
    event["pendientes"] = ["<img src=x onerror=alert(1)>"]
    page = video.video_html(event)
    assert "<script>alert(1)" not in page and "<img src=x" not in page


def test_template_without_geometry_skips_plan_scenes(concert):
    ids = [s["id"] for s in video.build_story(concert)["scenes"]]
    assert "plan" not in ids and "detail" not in ids and ids[0] == "title" and ids[-1] == "summary"
    assert video.video_html(concert).startswith("<!DOCTYPE html>")


def test_bars_follow_rules(event):
    bars = {b["label"]: (b["used"], b["cap"]) for b in video._bars(event)}
    assert bars["Salidas de S32"] == (14, 16) and bars["Mezclas de retorno (IEM)"] == (10, 10)
    assert bars["Canales AES50 en cascada"] == (40, 48) and bars["Canales de la consola"] == (26, 40)
    event["iem"]["mezclas"] = 14
    assert 'class="fill full"' in video.video_html(event)


def test_stage_groups_exclude_speakers_and_count_channels(event):
    groups = {g["nombre"]: g["canales"] for g in diagrams.stage_groups(event)}
    assert groups["Voces"] == 5 and groups["Bateria"] == 8 and "Oradores" not in groups
    assert sum(groups.values()) == 24


def test_detail_view_shows_off_stage_speakers_as_edge_labels(event):
    svg = diagrams.stage_detail_svg(event, uid="t")
    assert "EXT-L a 0.8 m" in svg and "EXT-R a 31.2 m" in svg
    assert all(f'data-id="{i}"' in svg for i in ("MAIN-L", "SUB-R", "LAT-R"))


def test_flow_edge_labels_do_not_overlap(event):
    from audiodesign import cabling
    svg = diagrams.flow_svg(cabling.network_mermaid(event), "#0369a1", uid="x", wrap=17, max_lines=4, min_gap=56.0)
    boxes = []
    for m in re.finditer(r'<text class="el"[^>]* x="([\d.]+)" y="([\d.]+)"[^>]*>([^<]+)</text>', svg):
        x, y, label = float(m.group(1)), float(m.group(2)), m.group(3)
        w = len(label) * 5.2 + 6
        boxes.append((x - w / 2, y - 10, x + w / 2, y + 3))
    assert len(boxes) >= 2
    assert not any(diagrams._overlap(a, b) for i, a in enumerate(boxes) for b in boxes[i + 1:])


def test_missing_tools_raise_clear_errors(monkeypatch, tmp_path):
    monkeypatch.setattr(video.shutil, "which", lambda name: None)
    with pytest.raises(video.VideoError, match="Node"):
        video.check_tools()


def test_cli_solo_html(tmp_path):
    from audiodesign.cli import main
    assert main(["video", str(ROOT / "proyectos" / "amplificacion_rukakura" / "amplificacion_rukakura.json"), "-o", str(tmp_path), "--solo-html"]) == 0
    assert (tmp_path / "video.html").stat().st_size > 50_000


@pytest.mark.skipif(shutil.which("node") is None, reason="node no disponible")
def test_js_syntax_and_pure_functions():
    assert subprocess.run(["node", "--check", str(JS)], capture_output=True, timeout=30).returncode == 0
    script = f"""
const v=require({json.dumps(str(JS))});
console.log(JSON.stringify([v.seg(5,0,10),v.seg(-1,0,10),v.seg(20,0,10),v.ease(0.5),v.ease(0),v.ease(1),
 v.pickCaption([[0,'a'],[3,'b']],4),v.pickCaption([[2,'x']],1),v.sceneAt([{{t0:0}},{{t0:4}},{{t0:13}}],12.9),v.sceneAt([{{t0:0}},{{t0:4}}],4),
 v.layerTime(2,4,1,8),v.layerTime(0,0,1,8),v.fmtTime(75)]));"""
    res = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, res.stderr
    assert json.loads(res.stdout) == [0.5, 0, 1, 0.5, 0, 1, {"t0": 3, "text": "b"}, None, 1, 1, 5, 1, "1:15"]


def test_every_id_in_the_video_page_is_unique(event):
    page = video.video_html(event)
    ids = re.findall(r'\sid="([^"]+)"', page)
    dup = sorted({i for i in ids if ids.count(i) > 1})
    assert not dup, dup


# ---- narracion -------------------------------------------------------------------------------------------------

import array
import math
import wave

from audiodesign import narration


def _tone(path, seconds, rate=16000, amp=8000, lead=0.2, tail=0.7, freq=440):
    n_lead, n_body, n_tail = int(lead * rate), int(seconds * rate), int(tail * rate)
    data = array.array("h", [0] * n_lead)
    data.extend(int(amp * math.sin(2 * math.pi * freq * i / rate)) for i in range(n_body))
    data.extend([0] * n_tail)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(data.tobytes())
    return path


def test_speakable_units_parentheses_and_acronyms():
    sp = narration.speakable
    assert sp("El local mide unos 70 x 30 m (aproximado) y recibe a 1000 personas.") == "El local mide unos 70 por 30 metros, aproximado, y recibe a 1000 personas."
    assert sp("por el THRU") == "por el tru"
    assert sp("La señal viaja por AES50 hasta X32 (FOH).") == "La señal viaja por a e ese 50 hasta equis 32, efe o hache."
    assert sp("S32 y SD8 (batería)") == "ese 32 y ese de 8, batería"
    assert sp("2 UPS por XLR") == "2 u pe ese por equis ele erre"
    assert sp("a 1 m de A la izquierda") == "a 1 metro de A la izquierda"


def test_every_spoken_line_has_no_raw_acronym_or_unit(event):
    for c in video.build_story(event)["script"]:
        assert not re.search(r"[A-Z]{2,}\d*", c["say"]), c["say"]
        assert not re.search(r"\d\s*m", c["say"]), c["say"]
        assert "(" not in c["say"] and "x " not in c["say"].replace("equis ", ""), c["say"]


def test_screen_text_uses_accents_but_keeps_project_labels(event):
    st = video.build_story(event)
    titles = {s["id"]: s["title"] for s in st["scenes"]}
    assert titles["flow"] == "Conexionado de señal" and titles["dual"] == "Red de audio y alimentación"
    assert video._acc("SD8 (bateria) y la senal de transmision") == "SD8 (batería) y la señal de transmisión"
    assert video._acc("Musicos Senal") == "Músicos Señal"


def test_trim_removes_silence_and_clip_seconds(tmp_path):
    f = _tone(tmp_path / "a.wav", 1.0, lead=0.3, tail=0.9)
    assert narration.wav_seconds(f) == pytest.approx(2.2, abs=0.01)
    assert narration.clip_seconds(f) == pytest.approx(1.0 + 0.05 + 0.15, abs=0.03)


def test_plan_timing_sequences_clips_and_stretches_animation():
    scenes = [{"id": "a", "bdur": 10.0, "captions": [[0.4, "x"], [2.0, "y"], [4.0, "z"]]}, {"id": "b", "bdur": 8.0, "captions": []}]
    plan = narration.plan_timing(scenes, {"a": [3.0, 3.0, 3.0]})
    a, b = plan["a"], plan["b"]
    assert a["k"] > 1.0 and a["k"] <= 1.8 + 1e-9
    gaps = [a["starts"][i + 1] - (a["starts"][i] + 3.0) for i in range(2)]
    assert all(g >= 0.4 - 1e-9 for g in gaps)
    assert a["dur"] >= a["starts"][-1] + 3.0 + 1.2 - 1e-9 and a["dur"] >= 10.0 * a["k"] - 1e-9
    assert b == {"k": 1.0, "dur": 8.0, "starts": []}


def test_plan_timing_never_moves_a_clip_before_its_animation_event():
    scenes = [{"id": "a", "bdur": 10.0, "captions": [[6.0, "x"]]}]
    plan = narration.plan_timing(scenes, {"a": [1.0]})
    assert plan["a"]["starts"][0] >= 6.0 * plan["a"]["k"] - 1e-9


def test_plan_timing_short_speech_keeps_base_timing():
    scenes = [{"id": "a", "bdur": 10.0, "captions": [[1.0, "x"], [5.0, "y"]]}]
    plan = narration.plan_timing(scenes, {"a": [1.0, 1.0]})["a"]
    assert plan["k"] == 1.0 and plan["dur"] == 10.0 and plan["starts"] == [1.0, 5.0]


def test_story_with_clip_durations_retimes_and_stays_contiguous(event):
    base = video.build_story(event)
    durs = {}
    for c in base["script"]:
        durs.setdefault(c["scene"], []).append(4.0)
    st = video.build_story(event, durs)
    assert st["duration"] > base["duration"]
    t = 0.0
    for s in st["scenes"]:
        assert s["t0"] == pytest.approx(t) and s["dur"] >= s["bdur"] - 1e-9 and 1.0 <= s["k"] <= 1.8 + 1e-9
        t += s["dur"]
    assert st["duration"] == pytest.approx(t)
    starts = [c["start"] for c in st["script"]]
    assert starts == sorted(starts) and [c["say"] for c in st["script"]] == [c["say"] for c in base["script"]]
    for s in st["scenes"]:
        for cap in s["captions"]:
            assert 0 <= cap[0] < s["dur"]


def test_narrated_html_carries_k_and_bdur(event):
    base = video.build_story(event)
    durs = {c["scene"]: [4.0] * sum(1 for x in base["script"] if x["scene"] == c["scene"]) for c in base["script"]}
    data = _data(video.video_html(event, video.build_story(event, durs)))
    assert all("k" in s and "bdur" in s for s in data["scenes"]) and max(s["k"] for s in data["scenes"]) > 1.0


def test_build_track_places_trims_and_normalizes(tmp_path):
    quiet = _tone(tmp_path / "q.wav", 1.0, amp=8000)
    loud = _tone(tmp_path / "l.wav", 0.5, amp=20000, freq=880)
    out = narration.build_track([(quiet, 1.0), (loud, 4.0)], 6.0, tmp_path / "t.wav")
    with wave.open(str(out)) as w:
        rate, n = w.getframerate(), w.getnframes()
        data = array.array("h")
        data.frombytes(w.readframes(n))
    assert n == 6 * rate and rate == 16000
    seg = lambda a, b: max(map(abs, data[int(a * rate): int(b * rate)]), default=0)
    assert seg(0.0, 0.9) == 0 and seg(2.4, 3.9) == 0 and seg(5.0, 6.0) == 0
    pk_q, pk_l = seg(1.0, 2.3), seg(4.0, 4.8)
    assert pk_q > 0 and pk_l > 0 and abs(pk_q - pk_l) / max(pk_q, pk_l) < 0.05
    assert max(pk_q, pk_l) <= 0.86 * 32767


def test_build_track_rejects_mixed_rates_and_empty(tmp_path):
    a = _tone(tmp_path / "a.wav", 0.2, rate=16000)
    b = _tone(tmp_path / "b.wav", 0.2, rate=22050)
    with pytest.raises(narration.NarrationError):
        narration.build_track([(a, 0.0), (b, 1.0)], 3.0, tmp_path / "x.wav")
    with pytest.raises(narration.NarrationError):
        narration.build_track([], 3.0, tmp_path / "y.wav")


def test_pick_voice_prefers_laura_and_reports_unknown():
    voices = [{"name": "Microsoft David", "lang": "en-US", "gender": "Male"}, {"name": "Microsoft Pablo", "lang": "es-ES", "gender": "Male"},
              {"name": "Microsoft Laura", "lang": "es-ES", "gender": "Female"}]
    assert narration.pick_voice(voices)["name"] == "Microsoft Laura"
    assert narration.pick_voice(voices, "pablo")["name"] == "Microsoft Pablo"
    with pytest.raises(narration.NarrationError, match="No hay ninguna voz"):
        narration.pick_voice(voices, "zzz")
    with pytest.raises(narration.NarrationError, match="espanol"):
        narration.pick_voice([voices[0]])


def test_clip_ids_depend_on_voice_rate_and_text():
    v1, v2 = {"name": "A"}, {"name": "B"}
    ids = {video._clip_id(v1, "hola", 1.0), video._clip_id(v2, "hola", 1.0), video._clip_id(v1, "hola", 1.2), video._clip_id(v1, "adios", 1.0)}
    assert len(ids) == 4 and video._clip_id(v1, "hola", 1.0) == video._clip_id(v1, "hola", 1.0)


def test_render_without_narration_tools_degrades_with_a_warning(monkeypatch, tmp_path, event):
    monkeypatch.setattr(video, "check_tools", lambda: ("node", "ffmpeg"))
    monkeypatch.setattr(narration, "powershell", lambda: None)
    monkeypatch.setattr(narration, "kokoro_available", lambda: False)
    logs = []

    class Dead:
        stdout = iter(())
        def wait(self):
            return 1

    monkeypatch.setattr(video.subprocess, "Popen", lambda *a, **k: Dead())
    with pytest.raises(video.VideoError, match="render"):
        video.render_video(event, tmp_path, narrate=True, log=logs.append)
    assert any("sin narración" in m for m in logs)
    with pytest.raises(video.VideoError, match="Windows"):
        video.render_video(event, tmp_path, narrate=True, voice="Laura", log=logs.append)


def test_script_text_lists_time_and_spoken_text(event):
    txt = video.script_text(video.build_story(event))
    assert txt.startswith("Guion de la narración") and "[0:04] Planta del local: El local mide unos 32 por 18 metros" in txt


@pytest.mark.skipif(not narration.powershell(), reason="requiere Windows PowerShell")
def test_real_voices_are_listed_and_synthesis_produces_audio(tmp_path):
    voices = narration.list_voices()
    spanish = [v for v in voices if v["lang"].lower().startswith("es")]
    if not spanish:
        pytest.skip("no hay voces en español instaladas")
    voice = narration.pick_voice(voices)
    paths = narration.synthesize([("t1", "Hola, esto es una prueba de la narración."), ("t2", "La señal viaja por la red.")], voice, tmp_path)
    assert set(paths) == {"t1", "t2"}
    assert 1.0 < narration.clip_seconds(paths["t1"]) < 8.0 and narration.clip_seconds(paths["t2"]) > 0.8
    again = narration.synthesize([("t1", "ignorado")], voice, tmp_path)
    assert again["t1"] == paths["t1"]


def test_build_track_limits_the_boost_of_very_quiet_clips(tmp_path):
    quiet = _tone(tmp_path / "q.wav", 1.0, amp=1000)
    out = narration.build_track([(quiet, 0.5)], 3.0, tmp_path / "t.wav")
    with wave.open(str(out)) as w:
        data = array.array("h")
        data.frombytes(w.readframes(w.getnframes()))
    assert 3500 < max(map(abs, data)) <= 4000


def test_speakable_has_no_dangling_commas():
    assert narration.speakable("S32 y SD8 (batería)") == "ese 32 y ese de 8, batería"
    assert narration.speakable("(nota) texto") == "nota, texto"
    assert narration.speakable("Fin (aprox.).") == "Fin, aprox.."


# ---- motor neuronal (Kokoro) -----------------------------------------------------------------------------------

VOICES = [{"name": "ef_dora", "lang": "es", "gender": "Female", "engine": "kokoro"},
          {"name": "em_alex", "lang": "es", "gender": "Male", "engine": "kokoro"},
          {"name": "Microsoft Laura", "lang": "es-ES", "gender": "Female", "engine": "windows"},
          {"name": "Microsoft David", "lang": "en-US", "gender": "Male", "engine": "windows"}]


def test_pick_voice_prefers_the_neural_engine_when_present():
    assert narration.pick_voice(VOICES)["name"] == "ef_dora"
    assert narration.pick_voice(VOICES, engine="windows")["name"] == "Microsoft Laura"
    assert narration.pick_voice(VOICES, "alex")["name"] == "em_alex"
    assert narration.pick_voice(VOICES, "ef_dora", engine="kokoro")["engine"] == "kokoro"
    with pytest.raises(narration.NarrationError, match="No hay ninguna voz"):
        narration.pick_voice(VOICES, "laura", engine="kokoro")
    with pytest.raises(narration.NarrationError, match="espanol"):
        narration.pick_voice([VOICES[3]])


def test_pick_voice_exact_name_beats_substring():
    voices = VOICES + [{"name": "ef_dora_2", "lang": "es", "gender": "Female", "engine": "kokoro"}]
    assert narration.pick_voice(voices, "ef_dora")["name"] == "ef_dora"


def test_default_rate_depends_on_the_engine():
    assert narration.default_rate("kokoro") == 1.0 and narration.default_rate("windows") == 1.15 and narration.default_rate(None) == 1.15


def test_clip_ids_depend_on_the_engine():
    a = video._clip_id({"name": "x", "engine": "kokoro"}, "hola", 1.0)
    b = video._clip_id({"name": "x", "engine": "windows"}, "hola", 1.0)
    assert a != b and a == video._clip_id({"name": "x", "engine": "kokoro"}, "hola", 1.0)


def test_kokoro_reports_a_clear_error_when_not_installed(monkeypatch, tmp_path):
    monkeypatch.setattr(narration, "kokoro_available", lambda: False)
    with pytest.raises(narration.NarrationError, match="instalar.py"):
        narration.synthesize([("a", "hola")], VOICES[0], tmp_path)


def test_list_voices_tolerates_one_missing_engine(monkeypatch):
    monkeypatch.setattr(narration, "kokoro_available", lambda: False)
    monkeypatch.setattr(narration, "powershell", lambda: None)
    with pytest.raises(narration.NarrationError, match="instalar.py"):
        narration.list_voices()


def test_voice_without_engine_field_is_treated_as_windows():
    legacy = [{"name": "Microsoft Laura", "lang": "es-ES", "gender": "Female"}]
    assert narration.pick_voice(legacy)["name"] == "Microsoft Laura"
    assert narration.pick_voice(legacy, engine="windows")["name"] == "Microsoft Laura"


def test_cli_lists_voices_and_marks_the_default(capsys):
    from audiodesign.cli import main
    assert main(["video", "x", "--listar-voces", "--motor", "windows"]) == 0
    out = capsys.readouterr().out
    assert "windows" in out and "<- por defecto" in out and out.count("<- por defecto") == 1


@pytest.mark.skipif(not narration.kokoro_available(), reason="voz neuronal no instalada (python tools/tts/instalar.py)")
def test_real_kokoro_synthesis_and_voice_listing(tmp_path):
    voices = narration.list_voices("kokoro")
    assert {"ef_dora", "em_alex", "em_santa"} <= {v["name"] for v in voices} and all(v["engine"] == "kokoro" for v in voices)
    voice = narration.pick_voice(voices)
    paths = narration.synthesize([("k1", "Hola, esto es una prueba de la narración."), ("k2", "La señal viaja por la red.")], voice, tmp_path)
    assert set(paths) == {"k1", "k2"}
    with wave.open(str(paths["k1"])) as w:
        assert w.getframerate() == 24000 and w.getnchannels() == 1 and w.getsampwidth() == 2
    assert 1.0 < narration.clip_seconds(paths["k1"]) < 8.0
    again = narration.synthesize([("k1", "ignorado")], voice, tmp_path)
    assert again["k1"] == paths["k1"]
    out = narration.build_track([(paths["k1"], 0.5), (paths["k2"], 6.0)], 10.0, tmp_path / "t.wav")
    with wave.open(str(out)) as w:
        assert w.getframerate() == 24000 and w.getnframes() == 10 * 24000


@pytest.mark.skipif(not narration.kokoro_available(), reason="voz neuronal no instalada")
def test_story_is_retimed_with_the_neural_voice(event, tmp_path):
    story, placements, voice = video.narrate_story(event, tmp_path, None, None, log=lambda m: None)
    assert voice["engine"] == "kokoro" and len(placements) == len(story["script"]) == 20
    starts = [c["start"] for c in story["script"]]
    assert starts == sorted(starts) and story["duration"] > 64
    ends = [s + narration.clip_seconds(w) for w, s in placements]
    assert all(ends[i] <= starts[i + 1] + 1e-6 for i in range(len(ends) - 1))
