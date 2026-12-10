import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from audiodesign import site, video, video3d
from audiodesign.cli import main
from audiodesign.model import load_project

ROOT = Path(__file__).resolve().parents[1]
PROJ = ROOT / "proyectos" / "amplificacion_rukakura" / "amplificacion_rukakura.json"
HAVE_3D = bool(shutil.which("node")) and (video3d.TOOLS / "node_modules" / "three").exists() and (video3d.TOOLS / "node_modules" / "esbuild").exists()


def _titles(page):
    m = re.search(r'<script type="application/json" id="data">(.*?)</script>', page, flags=re.S)
    return list(json.loads(m.group(1).replace("<\\/", "</"))["titles"])


def test_the_dashboard_is_the_home_page_and_nothing_loads_from_outside(tmp_path):
    files = site.build_site(load_project(PROJ), tmp_path, PROJ.parent, with_mp4=False, tour3d=False)
    assert {"index.html", "dashboard.html", "informe.html", "stage_plot.svg", "bom.csv", ".nojekyll"} <= {p.name for p in files}
    index = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert not re.search(r"<script[^>]+src=|<link[^>]+href=|@import", index)
    assert "informe" in _titles(index) and 'href="informe.html"' in index and 'href="bom.csv"' in index
    assert "index.html" in (tmp_path / "dashboard.html").read_text(encoding="utf-8")
    assert not list(tmp_path.glob("*.mp4"))


def test_existing_videos_are_copied_and_shown_in_the_dashboard(tmp_path):
    src = tmp_path / "origen"
    src.mkdir()
    (src / "video.mp4").write_bytes(b"00")
    (src / "video_3d.mp4").write_bytes(b"11")
    out = tmp_path / "sitio"
    site.build_site(load_project(PROJ), out, src, tour3d=False)
    index = (out / "index.html").read_text(encoding="utf-8")
    assert (out / "video.mp4").read_bytes() == b"00" and 'src="video_3d.mp4"' in index and "archivos" in _titles(index)


def test_site_without_videos_only_offers_downloads(tmp_path):
    site.build_site(load_project(PROJ), tmp_path, tmp_path / "vacio", tour3d=False)
    index = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert "<video" not in index and "archivos" in _titles(index) and 'href="stage_plot.svg"' in index


def test_stale_pages_from_previous_versions_are_removed(tmp_path):
    for name in ("video.html", "video_3d.html"):
        (tmp_path / name).write_text("viejo", encoding="utf-8")
    (tmp_path / "video.mp4").write_bytes(b"x")
    site.build_site(load_project(PROJ), tmp_path, with_mp4=False, tour3d=False)
    assert not (tmp_path / "video.html").exists() and not (tmp_path / "video_3d.html").exists() and not (tmp_path / "video.mp4").exists()


@pytest.mark.skipif(not HAVE_3D, reason="faltan node, three o esbuild en tools/video")
def test_published_dashboard_includes_the_interactive_3d_tour(tmp_path):
    site.build_site(load_project(PROJ), tmp_path, with_mp4=False)
    index = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert "recorrido" in _titles(index) and 'id="data3d"' in index and len(index) > 400_000


def test_cli_publish_creates_the_site(tmp_path, capsys):
    assert main(["publicar", str(PROJ), "-o", str(tmp_path / "web"), "--sin-mp4", "--sin-3d"]) == 0
    assert "Sitio listo" in capsys.readouterr().out and (tmp_path / "web" / "index.html").is_file()


@pytest.mark.skipif(not video.find_ffmpeg(), reason="ffmpeg no disponible")
def test_real_videos_are_recompressed_for_the_web_and_not_redone_when_unchanged(tmp_path):
    src, out = tmp_path / "src", tmp_path / "web"
    src.mkdir()
    big = src / "video.mp4"
    subprocess.run([video.find_ffmpeg(), "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=1280x720:rate=30", "-t", "4", "-c:v", "libx264",
                    "-crf", "10", "-pix_fmt", "yuv420p", str(big)], check=True)
    site.build_site(load_project(PROJ), out, src, tour3d=False)
    small = out / "video.mp4"
    assert small.is_file() and 0 < small.stat().st_size < big.stat().st_size * 0.6 and not list(out.glob("*.tmp.mp4"))
    first = small.stat().st_mtime_ns
    site.build_site(load_project(PROJ), out, src, tour3d=False)
    assert small.stat().st_mtime_ns == first


def test_compression_failure_falls_back_to_copying_the_original(tmp_path):
    bad = tmp_path / "x.mp4"
    bad.write_bytes(b"no es un video")
    assert site.compress_video(bad, tmp_path / "out.mp4") is False and not (tmp_path / "out.mp4").exists() and not list(tmp_path.glob("*.tmp.mp4"))

